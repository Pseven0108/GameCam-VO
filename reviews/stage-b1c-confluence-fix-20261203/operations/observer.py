"""Causal output/storage observation; no DepthVideo.ba or CUDA interception."""
import atexit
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
    from src.frontend import Frontend
    from src.depth_video import DepthVideo
    from src.tracker import Tracker
    from src.slam import SLAM
    from src.trajectory_filler import PoseTrajectoryFiller
    from src.motion_filter import MotionFilter
    out=Path(out);phase=['UNMARKED'];emissions={};updates=[]
    context.update(phase='UNMARKED',timestamp=-1,K=None,alpha=1.,stats={'status':'B1C_PRIOR_ONLY_NATIVE_U_W'},second_initialized=False)

    def save(name,**values):
        path=out/name
        if path.exists():raise FileExistsError(path)
        with path.open('xb') as f:np.savez_compressed(f,**values)

    def snapshot(video):
        n=int(video.counter.value)
        return dict(timestamps=video.timestamp[:n].detach().cpu().numpy(),poses_w2c=video.poses[:n].detach().cpu().numpy(),disps=video.disps[:n].detach().cpu().numpy(),K_low=video.intrinsics[:n].detach().cpu().numpy(),mono_disps_low=video.mono_disps[:n].detach().cpu().numpy(),uncertainties=video.uncertainties[:n].detach().cpu().numpy())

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
        context['video']=self.video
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
        context['phase']=phase[0]
        log('NATIVE_PHASE_EVENTS.jsonl',dict(phase=phase[0],input_timestamp=context['timestamp']))
        will_update=initialized and self.t1 < self.video.counter.value
        context['stats']=dict(alpha=1.,status='B1C_PRIOR_ONLY_NATIVE_U_W')
        context['alpha']=1.
        try:
            result=native_front(self,*a,**k)
            if will_update and context['second_initialized']:emit(self.video)
            return result
        finally:phase[0]=old;context['phase']=old
    Frontend.__call__=front

    native_second=Frontend.initialize_second_stage
    def second(self,*a,**k):
        old=phase[0];phase[0]='INITIALIZATION_SECOND_STAGE'
        context['phase']=phase[0]
        log('NATIVE_PHASE_EVENTS.jsonl',dict(phase=phase[0],input_timestamp=context['timestamp']))
        context['stats']=dict(alpha=1.,status='B1C_PRIOR_ONLY_NATIVE_U_W');context['alpha']=1.
        try:
            result=native_second(self,*a,**k);context['second_initialized']=True;emit(self.video);return result
        finally:phase[0]=old;context['phase']=old
    Frontend.initialize_second_stage=second

    native_backend=SLAM.backend
    def backend(self,*a,**k):
        old=phase[0];phase[0]='FINAL_GLOBAL_BA'
        try:
            context['phase']=phase[0]
            save('pre_final_ba_state.npz',**snapshot(self.video))
            return native_backend(self,*a,**k)
        finally:phase[0]=old;context['phase']=old
    SLAM.backend=backend
    native_fill=PoseTrajectoryFiller.__call__
    def fill(self,*a,**k):
        old=phase[0];phase[0]='TRAJECTORY_FILLER'
        context['phase']=phase[0]
        log('NATIVE_PHASE_EVENTS.jsonl',dict(phase=phase[0],input_timestamp=context['timestamp']))
        try:return native_fill(self,*a,**k)
        finally:phase[0]=old;context['phase']=old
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
    atexit.register(lambda: (out/'OBSERVER_RECEIPT.json').write_text(json.dumps(dict(arm=arm,online_solver_hooks_installed=True,emitted_poses=len(emissions),events=len(updates),U_regularization_changed=False,depth_gate_parameter='gamma_depth',GT_pose_read=False))))
