"""Four local independent full trajectories using the installed native solver."""
import argparse,json,pathlib,sys,time,traceback,types,shutil
from runtime_local import *
sys.path.insert(0,str(ROOT))
from pilot_utils import plan,verify_lock
import numpy as np
import torch
from motion_control import Evidence
from motion_adapter import install,MAIN
class Printer:
    def print(self,message,*args,**kwargs):print(str(message),flush=True)
    def update_pbar(self,*args,**kwargs):pass
    def pbar_ready(self,*args,**kwargs):pass
class Pipe:
    def send(self,value):pass

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--arm',required=True);a=ap.parse_args();p=plan()
    if a.arm not in p['arms']:raise RuntimeError('Unapproved arm')
    verify_lock();out=TASK/'outputs'/a.arm;out.mkdir(exist_ok=False)
    write(out/'ATTEMPT.json',dict(status='STARTED',arm=a.arm,seed=43,frames=64,remote_connections=0))
    if torch.cuda.mem_get_info()[0]<5.7*1024**3:raise RuntimeError('Insufficient free VRAM; other processes unchanged')
    if shutil.disk_usage(ROOT).free<10*1024**3:raise RuntimeError('Disk floor')
    torch.cuda.set_per_process_memory_fraction(.8);torch.set_num_threads(4)
    import droid_backends
    extsha=sha(droid_backends.__file__)
    if extsha!='de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc':raise RuntimeError('Original extension changed')
    write(out/'NATIVE_EXTENSION.json',dict(path=droid_backends.__file__,sha256=extsha))
    from src.utils.common import setup_seed
    from src.modules.droid_net import DroidNet
    from src.depth_video import DepthVideo
    from src.tracker import Tracker
    from src.frontend import Frontend
    from src.backend import Backend
    from src.trajectory_filler import PoseTrajectoryFiller
    from torch.utils.tensorboard import SummaryWriter
    from collections import OrderedDict
    import src.motion_filter as motion
    import src.trajectory_filler as filler
    import yaml
    cfg=config(out);setup_seed(43)
    (out/'native_config.yaml').write_text(yaml.safe_dump(cfg))
    stream=stream_class()(cfg)
    def depth(model,index,image,cfg,device,**kwargs):
        with np.load(CACHE/'depth'/f'{int(index):05d}.npz',allow_pickle=False) as z:return torch.from_numpy(z['native_depth'].copy()).to(device)
    def feature(model,index,image,cfg,device,**kwargs):
        with np.load(CACHE/'features'/f'{int(index):05d}.npz',allow_pickle=False) as z:return torch.from_numpy(z['feature'].copy()).to(device)
    motion.get_metric_depth_estimator=lambda cfg:None;motion.get_feature_extractor=lambda cfg:None
    motion.predict_metric_depth=depth;motion.predict_img_features=feature
    filler.get_feature_extractor=lambda cfg:None;filler.predict_img_features=feature
    net=DroidNet();state=OrderedDict((k.replace('module.',''),v) for k,v in torch.load(cfg['tracking']['pretrained'],map_location='cpu',weights_only=True).items())
    for k in ['update.weight.2.weight','update.weight.2.bias','update.delta.2.weight','update.delta.2.bias']:state[k]=state[k][:2]
    net.load_state_dict(state,strict=True);del state;net=net.cuda().eval()
    video=DepthVideo(cfg,Printer());video._motion_stage='INITIALIZATION'
    evidence=Evidence(ROOT,p) if a.arm!='BASE_U' else None
    install(video,a.arm,evidence,out,p)
    original_call=Frontend.__call__;original_second=Frontend.initialize_second_stage
    def call(front,*args,**kwargs):
        front.video._motion_stage=MAIN if front.is_initialized else 'INITIALIZATION'
        return original_call(front,*args,**kwargs)
    def second(front,*args,**kwargs):
        old=front.video._motion_stage;front.video._motion_stage='INITIALIZATION_SECOND_STAGE'
        try:return original_second(front,*args,**kwargs)
        finally:front.video._motion_stage=old
    Frontend.__call__=call;Frontend.initialize_second_stage=second
    old_track=motion.MotionFilter.track
    def track(filt,index,*args,**kwargs):
        video._motion_input_index=int(index)
        if video.counter.value>=cfg['tracking']['buffer']-17:raise RuntimeError('Buffer capacity')
        r=old_track(filt,index,*args,**kwargs)
        write(out/'PROGRESS.json',dict(index=int(index),rgb_id=stream.ids[int(index)],keyframes=int(video.counter.value)))
        print('FRAME',index,'KF',video.counter.value,flush=True);return r
    motion.MotionFilter.track=track
    native=out/'native';native.mkdir()
    fake=types.SimpleNamespace(cfg=cfg,device='cuda:0',droid_net=net,video=video,verbose=cfg['verbose'],save_dir=str(native),printer=Printer())
    if cfg['mapping']['enable'] or cfg['tracking']['frontend']['enable_online_ba']:raise RuntimeError('Unexpected mapper/global BA')
    writer=SummaryWriter(str(out/'events'));tracker=Tracker(fake,Pipe(),writer)
    torch.cuda.reset_peak_memory_stats();started=time.perf_counter();tracker.run(stream)
    if not tracker.frontend.is_initialized:raise RuntimeError('Native initialization did not complete')
    def save(name):
        n=int(video.counter.value)
        np.savez_compressed(out/name,timestamps=video.timestamp[:n].cpu().numpy(),poses_w2c=video.poses[:n].cpu().numpy(),
            disps=video.disps[:n].cpu().numpy(),U=video.uncertainties[:n].cpu().numpy())
    save('frontend_state.npz');video._motion_stage='FINAL_GLOBAL_BA'
    metric=video.metric_depth_reg;video.metric_depth_reg=False;backend=Backend(net,video,cfg)
    torch.cuda.empty_cache();backend.dense_ba(7,enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'])
    torch.cuda.empty_cache();backend.dense_ba(12,enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'],save_edges_weights=False)
    video.metric_depth_reg=metric;save('keyframe_state.npz');video._motion_stage='TRAJECTORY_FILLER'
    fill=PoseTrajectoryFiller(cfg,net,video,Printer(),device='cuda:0');fill.setup_feature_extractor()
    with torch.no_grad():full,_=fill(stream)
    c2w=full.inv().matrix().cpu().numpy()
    if c2w.shape!=(64,4,4) or not np.isfinite(c2w).all():raise RuntimeError('Incomplete output')
    np.savez_compressed(out/'trajectory.npz',rgb_ids=stream.ids,c2w=c2w)
    torch.cuda.synchronize();writer.close()
    write(out/'COMPLETE.json',dict(status='COMPLETE',arm=a.arm,frames=64,keyframes=int(video.counter.value),seconds=time.perf_counter()-started,
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),extension_sha256=extsha,trajectory_sha256=sha(out/'trajectory.npz')))
    print('ARM_COMPLETE',a.arm,flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        text=traceback.format_exc();print(text,flush=True)
        if '--arm' in sys.argv:
            folder=TASK/'outputs'/sys.argv[sys.argv.index('--arm')+1]
            if folder.exists():write(folder/'FAILURE.json',dict(status='FAILED',traceback=text))
        raise
