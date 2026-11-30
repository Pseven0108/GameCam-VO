"""Adapt the proven cached-prior native runner; no GT or scale observer."""
import argparse
import collections
import os
import pathlib
import shutil
import sys
import time
import traceback
import types
import numpy as np
from common import ROOT,load,localpath,plan,read,sha,window_info,write


class Printer:
    def print(self,message,*args,**kwargs):print(str(message),flush=True)
    def update_pbar(self,*args,**kwargs):pass
    def pbar_ready(self,*args,**kwargs):pass


class Pipe:
    def send(self,value):pass


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--window',required=True);parser.add_argument('--arm',required=True);parser.add_argument('--seed',required=True,type=int);args=parser.parse_args()
    protocol=plan();info=window_info(args.window)
    if args.arm not in protocol['arms'] or args.seed not in protocol['seeds']:raise RuntimeError('Condition not in protocol')
    out=ROOT/'outputs'/(args.window+'__'+args.arm+'_seed'+str(args.seed)+'_001');out.mkdir(exist_ok=False)
    write(out/'ATTEMPT.json',dict(status='STARTED',window=args.window,arm=args.arm,seed=args.seed,GT_read=False,
       linux_worker_pid=os.getpid(),protocol_sha256=sha(ROOT/'PROTOCOL.json'),scope='LOCAL_EXPLORATORY_BUFFER96',remote_connections=0))
    os.environ['LOCAL_STUDY_WINDOW']=args.window
    runtime=load('reused_native_runtime',localpath(info['runtime']));sys.path.insert(0,str(ROOT))
    import torch
    torch.set_num_threads(4)
    import droid_backends
    if sha(droid_backends.__file__)!='de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc':
        raise RuntimeError('Native compiled extension drift')
    free,total=torch.cuda.mem_get_info()
    if free<5.7*1024**3 or shutil.disk_usage(ROOT).free<10*1024**3:raise RuntimeError('Local VRAM/disk gate')
    torch.cuda.set_per_process_memory_fraction(.8)
    from src.utils.common import setup_seed
    from src.modules.droid_net import DroidNet
    from src.depth_video import DepthVideo
    from src.tracker import Tracker
    from src.frontend import Frontend
    from src.backend import Backend
    from src.trajectory_filler import PoseTrajectoryFiller
    from torch.utils.tensorboard import SummaryWriter
    from ba_observer import install
    setup_seed(args.seed);cfg=runtime.config(out);cfg['setup_seed']=args.seed
    import hashlib, random
    write(out/'SEED_RECEIPT.json',dict(seed=args.seed,torch_cpu_rng_sha256=hashlib.sha256(torch.get_rng_state().numpy().tobytes()).hexdigest(),torch_cuda_rng_sha256=hashlib.sha256(torch.cuda.get_rng_state().cpu().numpy().tobytes()).hexdigest(),numpy_rng_sha256=hashlib.sha256(np.random.get_state()[1].tobytes()).hexdigest(),python_rng_sha256=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()))
    if cfg['tracking']['buffer']!=96 or cfg['tracking']['uncertainty_params']['gamma_depth']!=.01:
        raise RuntimeError('Frozen capacity/coefficient drift')
    import yaml
    (out/'native_config.yaml').write_text(yaml.safe_dump(cfg),encoding='utf-8')
    write(out/'ENVIRONMENT.json',dict(torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0),
       free_vram_before=free,total_vram=total,pytorch_allocator_fraction=.8,
       native_extension_path=str(droid_backends.__file__),native_extension_sha256=sha(droid_backends.__file__),
       native_frontend_file=sys.modules[Frontend.__module__].__file__,
       cudnn_benchmark=torch.backends.cudnn.benchmark,cudnn_deterministic=torch.backends.cudnn.deterministic))
    stream=runtime.stream_class()(cfg);common_cache=localpath(info['common_cache'])
    prior=None
    if args.arm!='BASE':
        receipt=read(ROOT/'CACHE_REGISTRY.json')[args.window]
        if receipt['status']!='COMPLETE_64':raise RuntimeError('Incomplete derived MetricAnything receipt')
        prior={int(row['index']):row for row in receipt['frames']}
        if set(prior)!=set(range(64)):raise RuntimeError('Missing64 MetricAnything priors')
    import src.motion_filter as motion
    import src.trajectory_filler as filler
    now=[-1];reads=[]
    def depth(model,index,image,config,device,**kwargs):
        index=int(index)
        if not 0<=index<=now[0]<=63:raise RuntimeError('Future cached depth access')
        if prior is None:
            path=common_cache/'depth'/f'{index:05d}.npz';field='native_depth'
        else:
            row=prior[index];path=localpath(row['path']);field='depth'
            if row['maximum_input_index']!=index or row['rgb_id']!=stream.ids[index]:raise RuntimeError('Causal/RGB identity drift')
            if sha(path)!=row['sha256']:raise RuntimeError('MetricAnything prior file drift')
        with np.load(path,allow_pickle=False) as data:value=data[field].copy()
        from prior_contract import validate_input
        support=None
        if prior is not None:
            with np.load(path,allow_pickle=False) as data:support=data['support'].copy()
        validate_input(value,support)
        reads.append(dict(kind='depth',index=index,current=now[0],arm=args.arm))
        return torch.from_numpy(value).to(device)
    def feature(model,index,image,config,device,**kwargs):
        index=int(index)
        if not 0<=index<=now[0]<=63:raise RuntimeError('Future feature access')
        with np.load(common_cache/'features'/f'{index:05d}.npz',allow_pickle=False) as data:value=data['feature'].copy()
        reads.append(dict(kind='features',index=index,current=now[0]))
        return torch.from_numpy(value).to(device)
    motion.get_metric_depth_estimator=lambda config:None
    motion.get_feature_extractor=lambda config:None
    motion.predict_metric_depth=depth;motion.predict_img_features=feature
    filler.get_feature_extractor=lambda config:None;filler.predict_img_features=feature
    net=DroidNet()
    state=collections.OrderedDict((key.replace('module.',''),value) for key,value in
       torch.load(cfg['tracking']['pretrained'],map_location='cpu',weights_only=True).items())
    for name in ['update.weight.2.weight','update.weight.2.bias','update.delta.2.weight','update.delta.2.bias']:state[name]=state[name][:2]
    net.load_state_dict(state,strict=True);del state;net=net.cuda().eval()
    video=DepthVideo(cfg,Printer());video._pilot_stage='INITIALIZATION';video._pilot_input=-1
    native_calls=install(video,out)
    pose_math=load('reused_camera_pose_math',localpath(protocol['sources']['pose_math']))
    emissions={};bootstrap_at=[None];(out/'prefixes').mkdir();frontend_times=[]
    def record(front,label):
        n=int(video.counter.value)
        if not front.is_initialized or n==0:return
        stamps=video.timestamp[:n].detach().cpu().numpy().astype(int)
        poses=video.poses[:n].detach().cpu().numpy()
        if int(stamps.max())>now[0]:raise RuntimeError('Future prefix pose')
        rotations,centres=pose_math.camera_centres(poses)
        np.savez(out/'prefixes'/f'input_{now[0]:03d}_{label}.npz',timestamps=stamps,poses_w2c=poses,input_timestamp=now[0])
        if not emissions:
            bootstrap_at[0]=now[0];positions=range(n)
        elif label=='second_stage' and now[0]==bootstrap_at[0]:
            positions=[i for i,stamp in enumerate(stamps) if int(stamp) in emissions and emissions[int(stamp)][1]==now[0]]
        else:positions=[n-1] if stamps[-1]==now[0] and int(stamps[-1]) not in emissions else []
        for i in positions:
            pose=np.eye(4);pose[:3,:3]=rotations[i];pose[:3,3]=centres[i]
            emissions[int(stamps[i])]=(pose,now[0])
    call=Frontend.__call__;second=Frontend.initialize_second_stage
    def frontend(front,*values,**kwargs):
        video._pilot_stage='FRONTEND_MAIN_LOOP' if front.is_initialized else 'INITIALIZATION'
        started=time.perf_counter();result=call(front,*values,**kwargs);record(front,'frontend')
        frontend_times.append(dict(input_index=now[0],seconds=time.perf_counter()-started,keyframes=int(video.counter.value)))
        return result
    def second_stage(front,*values,**kwargs):
        video._pilot_stage='INITIALIZATION_SECOND_STAGE';result=second(front,*values,**kwargs);record(front,'second_stage');return result
    Frontend.__call__=frontend;Frontend.initialize_second_stage=second_stage
    original_track=motion.MotionFilter.track
    def track(filter_object,index,*values,**kwargs):
        now[0]=int(index);video._pilot_input=int(index)
        if video.counter.value>=cfg['tracking']['buffer']-17:raise RuntimeError('LOCAL_BUFFER_CAPACITY')
        result=original_track(filter_object,index,*values,**kwargs)
        write(out/'PROGRESS.json',dict(input_index=now[0],keyframes=int(video.counter.value)))
        print('FRAME',now[0],'KF',int(video.counter.value),flush=True);return result
    motion.MotionFilter.track=track
    fake=types.SimpleNamespace(cfg=cfg,device='cuda:0',droid_net=net,video=video,verbose=cfg['verbose'],save_dir=str(out/'native'),printer=Printer())
    pathlib.Path(fake.save_dir).mkdir()
    if cfg['mapping']['enable'] or cfg['tracking']['frontend']['enable_online_ba']:raise RuntimeError('Unexpected mapper/global-onlineBA')
    writer=SummaryWriter(str(out/'events'));tracker=Tracker(fake,Pipe(),writer)
    torch.cuda.reset_peak_memory_stats();started=time.perf_counter();tracker.run(stream);torch.cuda.synchronize()
    tracking_seconds=time.perf_counter()-started
    if not tracker.frontend.is_initialized:
        write(out/'ALGORITHM_FAILURE.json',dict(status='INITIALIZATION_NOT_COMPLETED',frames=64));raise RuntimeError('Native initialization failed')
    n=int(video.counter.value)
    def save_state(name):
        np.savez_compressed(out/name,timestamps=video.timestamp[:n].cpu().numpy(),poses_w2c=video.poses[:n].cpu().numpy(),
          disps=video.disps[:n].cpu().numpy(),native_mono_disps=video.mono_disps[:n].cpu().numpy(),U=video.uncertainties[:n].cpu().numpy())
    save_state('frontend_state.npz')
    stamps=np.array(sorted(emissions),dtype=int)
    np.savez(out/'causal_emissions.npz',timestamps=stamps,rgb_ids=np.array(stream.ids)[stamps],
       c2w=np.asarray([emissions[int(stamp)][0] for stamp in stamps]),emitted_at=np.asarray([emissions[int(stamp)][1] for stamp in stamps]))
    write(out/'ONLINE_SEAL.json',dict(status='COMPLETE',frames=64,GT_read=False,final_BA_run=False,filler_run=False,
       causal_emissions_sha256=sha(out/'causal_emissions.npz'),frontend_state_sha256=sha(out/'frontend_state.npz'),
       future_cache_reads=sum(r['index']>r['current'] for r in reads),tracking_seconds=tracking_seconds,
       bootstrap_emission_input=bootstrap_at[0],online_emitted_keyframes=len(stamps)))
    video._pilot_stage='FINAL_GLOBAL_BA';metric=video.metric_depth_reg;video.metric_depth_reg=False
    backend=Backend(net,video,cfg)
    torch.cuda.empty_cache();backend.dense_ba(7,enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'])
    torch.cuda.empty_cache();backend.dense_ba(12,enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'],save_edges_weights=False)
    video.metric_depth_reg=metric;save_state('keyframe_state.npz');video._pilot_stage='TRAJECTORY_FILLER'
    fill=PoseTrajectoryFiller(cfg,net,video,Printer(),device='cuda:0');fill.setup_feature_extractor()
    with torch.no_grad():full,_=fill(stream)
    c2w=full.inv().matrix().cpu().numpy()
    if c2w.shape!=(64,4,4) or not np.isfinite(c2w).all():raise RuntimeError('Incomplete final trajectory')
    np.savez(out/'trajectory.npz',rgb_ids=stream.ids,c2w=c2w)
    writer.close();torch.cuda.synchronize()
    write(out/'CACHE_READ_AUDIT.json',reads);write(out/'FRONTEND_TIMES.json',frontend_times)
    write(out/'COMPLETE.json',dict(status='COMPLETE',window=args.window,environment=info['environment'],arm=args.arm,seed=args.seed,frames=64,
       keyframes=n,seconds=time.perf_counter()-started,cache_backed_tracking_seconds=tracking_seconds,native_BA_calls=native_calls[0],
       peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
       no_buffer_eviction=True,native_extension_unchanged=True,GT_read=False,remote_connections=0,trajectory_sha256=sha(out/'trajectory.npz')))
    print('TRACK_COMPLETE',args.window,args.arm,flush=True)


if __name__=='__main__':
    try:main()
    except BaseException:traceback.print_exc();raise
