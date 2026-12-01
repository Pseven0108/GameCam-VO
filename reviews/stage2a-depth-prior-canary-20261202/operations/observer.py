"""Causal telemetry and depth-only gamma_depth intervention; native U/W preserved."""
import atexit
import inspect
import json
import time
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation


def c2w(w2c):
    r=Rotation.from_quat(w2c[:,3:]).as_matrix().transpose(0,2,1)
    out=np.repeat(np.eye(4)[None],len(w2c),axis=0)
    out[:,:3,:3]=r;out[:,:3,3]=-(r@w2c[:,:3,None]).squeeze(-1)
    return out


def install(arm,out,context,log,geometry,settings):
    import torch
    import lietorch
    import droid_backends
    from src.frontend import Frontend
    from src.depth_video import DepthVideo
    from src.tracker import Tracker
    from src.slam import SLAM
    from src.trajectory_filler import PoseTrajectoryFiller
    from src.motion_filter import MotionFilter
    out=Path(out);phase=['UNMARKED'];calls=[0];emissions={};updates=[]
    context.update(timestamp=-1,K=None,alpha=1.,stats={'status':'GATE_PAUSED_NOT_COMPUTED'},second_initialized=False)

    def save(name,**values):
        path=out/name
        if path.exists():raise FileExistsError(path)
        with path.open('xb') as f:np.savez_compressed(f,**values)

    def snapshot(video):
        n=int(video.counter.value)
        return dict(timestamps=video.timestamp[:n].detach().cpu().numpy(),poses_w2c=video.poses[:n].detach().cpu().numpy(),disps=video.disps[:n].detach().cpu().numpy(),K_low=video.intrinsics[:n].detach().cpu().numpy(),mono_disps_low=video.mono_disps[:n].detach().cpu().numpy(),uncertainties=video.uncertainties[:n].detach().cpu().numpy())

    def conflict(video):
        n=int(video.counter.value)
        ts=video.timestamp[:n].detach().cpu().numpy().astype(int)
        selection=np.flatnonzero(ts<context['timestamp'])[-12:]
        if len(selection)<5:return dict(alpha=1.,status='INSUFFICIENT_SETTLED_FRAMES',admitted_frames=0)
        idx=selection.tolist()
        disp=video.disps[idx].detach().cpu().numpy()
        prior=video.mono_disps[idx].detach().cpu().numpy()
        pose=video.poses[idx].detach().cpu().numpy()
        k=video.intrinsics[idx].detach().cpu().numpy()
        assert np.all(k==k[0])
        support,_=geometry.geometric_support(disp,pose,k[0],settings)
        rows=[]
        for i,t in enumerate(ts[selection]):
            mask=support[i]&np.isfinite(disp[i])&(disp[i]>1e-5)&np.isfinite(prior[i])&(prior[i]>0)
            v=np.log(prior[i][mask].astype(np.float64))-np.log(disp[i][mask].astype(np.float64));ok=len(v)>=100
            med=float(np.median(v)) if ok else None
            rows.append(dict(timestamp=int(t),pixels=int(mask.sum()),admitted=ok,log_scale=med,log_mad=float(np.median(np.abs(v-med))) if ok else None))
        return dict(**from_rows(rows),settled_timestamps=ts[selection].tolist(),per_keyframe=rows,support_fraction=float(support.mean()),excluded_current=True)

    def emit(video):
        n=int(video.counter.value)
        if n==0:return
        ts=video.timestamp[:n].detach().cpu().numpy().astype(int)
        poses=c2w(video.poses[:n].detach().cpu().numpy())
        for i,t in enumerate(ts):emissions.setdefault(int(t),(poses[i].copy(),context['timestamp']))
        updates.append((context['timestamp'],ts.copy(),poses.astype(np.float32)))
        log('CAUSAL_EVENTS.jsonl',dict(event=len(updates)-1,input_timestamp=context['timestamp'],keyframes=n,phase=phase[0],first_releases=len(emissions)))

    native_track=MotionFilter.track
    def track(self,tstamp,image,intrinsics=None):
        context['timestamp']=int(tstamp)
        k=intrinsics.detach().cpu().numpy().copy()
        expected=np.asarray(context['sequence_meta']['K_out'],np.float32)
        assert np.array_equal(k,expected),('Unexpected effective K',k,expected)
        context['K']=k
        context['rgb_sha256']=context['sequence_meta']['images'][int(tstamp)]['rgb_sha256']
        log('INPUT_K.jsonl',dict(input_timestamp=int(tstamp),image_shape=list(image.shape),K_out=k.tolist(),range=[float(image.min()),float(image.max())]))
        return native_track(self,tstamp,image,intrinsics)
    MotionFilter.track=track

    native_front=Frontend.__call__
    def front(self,*a,**k):
        old=phase[0];initialized=bool(self.is_initialized)
        phase[0]='FRONTEND_MAIN_LOOP_LOCAL_BA' if initialized else 'INITIALIZATION_FIRST_STAGE'
        before=calls[0]
        context['stats']=dict(alpha=1.,status='GATE_PAUSED_NOT_COMPUTED')
        context['alpha']=1.
        try:
            result=native_front(self,*a,**k)
            if initialized and calls[0]>before and context['second_initialized']:emit(self.video)
            return result
        finally:phase[0]=old
    Frontend.__call__=front

    native_second=Frontend.initialize_second_stage
    def second(self,*a,**k):
        old=phase[0];phase[0]='INITIALIZATION_SECOND_STAGE'
        context['stats']=dict(alpha=1.,status='GATE_PAUSED_NOT_COMPUTED');context['alpha']=1.
        try:
            result=native_second(self,*a,**k);context['second_initialized']=True;emit(self.video);return result
        finally:phase[0]=old
    Frontend.initialize_second_stage=second

    native_ba=DepthVideo.ba;signature=inspect.signature(native_ba)
    native_cuda_ba=droid_backends.ba
    def cuda_ba(*a,**k):
        # Assert the values reaching the frozen extension, not just Python config.
        check=context.get('cuda_expected')
        if check is not None:
            assert abs(float(a[19])-check['gamma_prior'])<1e-12
            assert abs(float(a[20])-check['gamma_depth'])<1e-12
        return native_cuda_ba(*a,**k)
    droid_backends.ba=cuda_ba

    def ba(*a,**k):
        bound=signature.bind(*a,**k);bound.apply_defaults();v=bound.arguments['self']
        if phase[0]=='UNMARKED':raise RuntimeError('Missing BA stage marker')
        if phase[0].startswith('FRONTEND') and not v.metric_depth_reg:raise RuntimeError('Main-loop depth prior was unexpectedly disabled')
        if phase[0]=='FINAL_GLOBAL_BA' and v.metric_depth_reg:raise RuntimeError('Native Final BA prior-off contract changed')
        params=v.cfg['tracking']['uncertainty_params'];base=float(params['gamma_depth']);prior=float(params['gamma_prior'])
        permitted=phase[0] in ('FRONTEND_MAIN_LOOP_LOCAL_BA','INITIALIZATION_SECOND_STAGE') and bool(v.metric_depth_reg) and not bound.arguments['motion_only']
        alpha=context['alpha'] if arm=='DA3_ConflictGate' and permitted else 1.
        effective=base*alpha
        row=dict(call=calls[0],input_timestamp=context['timestamp'],phase=phase[0],metric_depth_reg=bool(v.metric_depth_reg),enable_udba=bool(bound.arguments['enable_udba']),enable_update_uncer=bool(bound.arguments['enable_update_uncer']),motion_only=bool(bound.arguments['motion_only']),gamma_prior_base=prior,gamma_prior_effective=prior,gamma_depth_base=base,gamma_depth_effective=effective,alpha_prior=alpha,conflict_stats=context['stats'] if permitted else {'status':'NOT_APPLIED_IN_THIS_PHASE'})
        log('BA_CALLS.jsonl',row);calls[0]+=1
        params['gamma_depth']=effective;context['cuda_expected']=dict(gamma_prior=prior,gamma_depth=effective)
        try:return native_ba(*bound.args,**bound.kwargs)
        finally:params['gamma_depth']=base;context.pop('cuda_expected',None)
    DepthVideo.ba=ba

    native_backend=SLAM.backend
    def backend(self,*a,**k):
        old=phase[0];phase[0]='FINAL_GLOBAL_BA'
        try:
            save('pre_final_ba_state.npz',**snapshot(self.video))
            return native_backend(self,*a,**k)
        finally:phase[0]=old
    SLAM.backend=backend
    native_fill=PoseTrajectoryFiller.__call__
    def fill(self,*a,**k):
        old=phase[0];phase[0]='TRAJECTORY_FILLER'
        try:return native_fill(self,*a,**k)
        finally:phase[0]=old
    PoseTrajectoryFiller.__call__=fill

    native_run=Tracker.run
    def run(self,stream):
        r=native_run(self,stream)
        ts=np.asarray(sorted(emissions),dtype=np.int64)
        save('causal_emissions.npz',timestamps=ts,c2w=np.asarray([emissions[int(t)][0] for t in ts]),emitted_at=np.asarray([emissions[int(t)][1] for t in ts]),definition=np.asarray('First release after initialized frontend BA; no later overwrite'))
        offsets=np.r_[0,np.cumsum([len(x[1]) for x in updates])]
        save('causal_updates.npz',input_timestamp=np.asarray([x[0] for x in updates]),offsets=offsets,timestamps=np.concatenate([x[1] for x in updates]) if updates else np.empty(0,int),c2w=np.concatenate([x[2] for x in updates]) if updates else np.empty((0,4,4),np.float32))
        return r
    Tracker.run=run

    def save_video(self,path):
        n=int(self.counter.value)
        values=dict(timestamps=self.timestamp[:n].detach().cpu().numpy(),tum_poses=self.poses[:n].detach().cpu().numpy(),poses=lietorch.SE3(self.poses[:n]).inv().matrix().detach().cpu().numpy(),mono_disps=self.mono_disps_up[:n].detach().cpu().numpy(),droid_disps=self.disps[:n].detach().cpu().numpy(),intrinsics=self.intrinsics[:n].detach().cpu().numpy(),uncertainties=self.uncertainties[:n].detach().cpu().numpy())
        with Path(path).open('xb') as f:np.savez_compressed(f,**values)
        log('STORAGE_RECEIPT.jsonl',dict(path=str(path),bytes=Path(path).stat().st_size,fields=list(values),omitted=['images','droid_disps_up'],reason='Redundant RGB and upsampled VO depth; all prior, raw map, poses and U retained losslessly'))
    DepthVideo.save_video=save_video
    atexit.register(lambda: (out/'OBSERVER_RECEIPT.json').write_text(json.dumps(dict(arm=arm,BA_calls=calls[0],emitted_poses=len(emissions),events=len(updates),U_regularization_changed=False,depth_gate_parameter='gamma_depth',GT_pose_read=False))))
