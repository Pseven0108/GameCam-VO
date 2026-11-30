"""One authorized full 64-frame local native trajectory; no retries or GT."""
import argparse
import json
import pathlib
import shutil
import sys
import time
import traceback
import types
from runtime_local import *
from dinov3_utils import plan, verify_lock, read, run_id, EXT_SHA
import numpy as np
import torch
from feature_observer import install as install_feature_observer
from ba_observer import install as install_observer


class Printer:
    def print(self,message,*args,**kwargs):print(str(message),flush=True)
    def update_pbar(self,*args,**kwargs):pass
    def pbar_ready(self,*args,**kwargs):pass


class Pipe:
    def send(self,value):pass


def main(a):
    p=plan()
    assert a.arm in p['arms'] and a.seed in p['seeds']
    verify_lock(execution=True)
    w=window(a.window)
    out=TASK/'outputs'/run_id(a.window,a.seed,a.arm)
    out.mkdir(exist_ok=False)
    write(out/'ATTEMPT.json',dict(status='STARTED',window=a.window,arm=a.arm,seed=a.seed,frames=64,remote_connections=0))
    assert torch.cuda.mem_get_info()[0]>5.7*1024**3,'Insufficient free VRAM; other processes unchanged'
    torch.cuda.set_per_process_memory_fraction(.8)
    torch.set_num_threads(4)
    import droid_backends
    extsha=sha(droid_backends.__file__)
    assert extsha==EXT_SHA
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
    import inspect
    assert pathlib.Path(inspect.getfile(DepthVideo))==SOURCE/'src/depth_video.py'
    cfg=config(a.window,a.seed,out,a.arm)
    setup_seed(a.seed)
    (out/'native_config.yaml').write_text(yaml.safe_dump(cfg))
    stream=stream_class(a.window)(cfg)
    prior=path(w['cache'])
    candidate_receipt=read(ROOT/'feature_cache'/a.window/'COMPLETE.json') if a.arm=='DINOV3_U' else None
    if candidate_receipt:
        assert candidate_receipt['frames']==64 and candidate_receipt['protocol_sha256']==sha(ROOT/'PROTOCOL.json')
    def depth(model,index,image,cfg,device,**kwargs):
        with np.load(prior/'depth'/f'{int(index):05d}.npz',allow_pickle=False) as z:
            return torch.from_numpy(z['native_depth'].copy()).to(device)
    def feature(model,index,image,cfg,device,**kwargs):
        folder=ROOT/'feature_cache'/a.window if a.arm=='DINOV3_U' else prior/'features'
        file=folder/f'{int(index):05d}.npz'
        if candidate_receipt:assert sha(file)==candidate_receipt['records'][int(index)]['sha256'],'Candidate feature cache identity drift'
        with np.load(file,allow_pickle=False) as z:
            value=z['feature'].copy()
            assert value.shape==((22,40,384) if a.arm=='DINOV3_U' else (25,45,384)) and value.dtype==np.float32 and np.isfinite(value).all()
            return torch.from_numpy(value).to(device)
    motion.get_metric_depth_estimator=lambda cfg:None
    motion.get_feature_extractor=lambda cfg:None
    motion.predict_metric_depth=depth;motion.predict_img_features=feature
    filler.get_feature_extractor=lambda cfg:None;filler.predict_img_features=feature
    net=DroidNet()
    state=OrderedDict((k.replace('module.',''),v) for k,v in torch.load(cfg['tracking']['pretrained'],map_location='cpu',weights_only=True).items())
    for k in ['update.weight.2.weight','update.weight.2.bias','update.delta.2.weight','update.delta.2.bias']:
        state[k]=state[k][:2]
    net.load_state_dict(state,strict=True)
    del state
    net=net.cuda().eval()
    video=DepthVideo(cfg,Printer())
    initial_affine=video.affine_weights.detach().cpu().numpy().copy()
    np.save(out/'initial_affine.npy',initial_affine)
    video._dinov3_stage='INITIALIZATION'
    install_feature_observer(video,out,a.arm)
    install_observer(video,out)
    original_call=Frontend.__call__;original_second=Frontend.initialize_second_stage
    def call(front,*args,**kwargs):
        front.video._dinov3_stage='FRONTEND_MAIN_LOOP_LOCAL_BA' if front.is_initialized else 'INITIALIZATION'
        return original_call(front,*args,**kwargs)
    def second(front,*args,**kwargs):
        old=front.video._dinov3_stage;front.video._dinov3_stage='INITIALIZATION_SECOND_STAGE'
        try:return original_second(front,*args,**kwargs)
        finally:front.video._dinov3_stage=old
    Frontend.__call__=call;Frontend.initialize_second_stage=second
    old_track=motion.MotionFilter.track
    def track(filt,index,*args,**kwargs):
        video._dinov3_input_index=int(index)
        if video.counter.value>=cfg['tracking']['buffer']-17:raise RuntimeError('Buffer capacity')
        result=old_track(filt,index,*args,**kwargs)
        write(out/'PROGRESS.json',dict(index=int(index),rgb_id=stream.ids[int(index)],keyframes=int(video.counter.value)))
        print('FRAME',index,'KF',video.counter.value,flush=True)
        return result
    motion.MotionFilter.track=track
    native=out/'native';native.mkdir()
    fake=types.SimpleNamespace(cfg=cfg,device='cuda:0',droid_net=net,video=video,verbose=cfg['verbose'],save_dir=str(native),printer=Printer())
    assert not cfg['mapping']['enable'] and not cfg['tracking']['frontend']['enable_online_ba']
    writer=SummaryWriter(str(out/'events'));tracker=Tracker(fake,Pipe(),writer)
    torch.cuda.reset_peak_memory_stats();started=time.perf_counter()
    tracker.run(stream)
    assert tracker.frontend.is_initialized,'Native initialization did not complete'
    def save(name):
        n=int(video.counter.value)
        np.savez_compressed(out/name,timestamps=video.timestamp[:n].cpu().numpy(),poses_w2c=video.poses[:n].cpu().numpy(),
                            disps=video.disps[:n].cpu().numpy(),U=video.uncertainties[:n].cpu().numpy(),affine=video.affine_weights.cpu().numpy())
    save('frontend_state.npz')
    video._dinov3_stage='FINAL_GLOBAL_BA'
    metric=video.metric_depth_reg;video.metric_depth_reg=False
    backend=Backend(net,video,cfg)
    torch.cuda.empty_cache();backend.dense_ba(7,enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'])
    torch.cuda.empty_cache();backend.dense_ba(12,enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'],save_edges_weights=False)
    video.metric_depth_reg=metric
    save('keyframe_state.npz')
    video._dinov3_stage='TRAJECTORY_FILLER'
    fill=PoseTrajectoryFiller(cfg,net,video,Printer(),device='cuda:0')
    fill.setup_feature_extractor()
    with torch.no_grad():full,_=fill(stream)
    c2w=full.inv().matrix().cpu().numpy()
    assert c2w.shape==(64,4,4) and np.isfinite(c2w).all(),'Incomplete/nonfinite output'
    video._dinov3_finish_feature_observer()
    np.savez_compressed(out/'trajectory.npz',rgb_ids=stream.ids,c2w=c2w)
    torch.cuda.synchronize();writer.close()
    calls=[json.loads(line) for line in (out/'BA_CALLS.jsonl').read_text().splitlines()]
    assert sum(r['stage']=='FINAL_GLOBAL_BA' for r in calls)==19
    assert all(not r['native_arguments_changed'] for r in calls)
    with np.load(out/'frontend_state.npz') as fs,np.load(out/'keyframe_state.npz') as ks:
        assert np.array_equal(fs['U'],ks['U']),'Unexpected final BA U change'
    write(out/'COMPLETE.json',dict(status='COMPLETE',window=a.window,arm=a.arm,seed=a.seed,frames=64,keyframes=int(video.counter.value),
        seconds=time.perf_counter()-started,peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
        extension_sha256=extsha,trajectory_sha256=sha(out/'trajectory.npz'),initial_affine_sha256=sha(out/'initial_affine.npy'),
        native_BA_calls=len(calls),feature_assignments=getattr(video,'_dinov3_feature_assignments',None),GT_deserialized=False,remote_connections=0))
    print('ARM_COMPLETE',a.window,a.seed,a.arm,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--window',required=True);ap.add_argument('--seed',type=int,required=True);ap.add_argument('--arm',required=True)
    args=ap.parse_args()
    try:main(args)
    except BaseException:
        text=traceback.format_exc();print(text,flush=True)
        folder=TASK/'outputs'/run_id(args.window,args.seed,args.arm)
        if folder.exists():write(folder/'FAILURE.json',dict(status='FAILED',traceback=text))
        raise
