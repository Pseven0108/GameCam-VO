"""Task-local read-only telemetry and frontend-only D intervention.

No change to BA formulas, flags, model weights, RNG, or CUDA extension.
Only the initialized frontend call changes metric_depth_reg, with finally restore.
"""
import atexit,inspect,json,os,time
from pathlib import Path
import numpy as np

def install():
 from src.frontend import Frontend
 from src.tracker import Tracker
 from src.depth_video import DepthVideo
 from src.slam import SLAM
 from scipy.spatial.transform import Rotation
 from storage_io import save_video_npz
 out=Path(os.environ['GAMECAM_ARM_RECEIPT']).parent/'observer';out.mkdir(exist_ok=False)
 (out/'states').mkdir()
 phase=['UNMARKED'];current=[-1];calls=[0];events=[0];emissions={};intrinsics=[None]
 def log(name,row):
  with (out/name).open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
 def state(video,selection):
  return dict(timestamps=video.timestamp[selection].detach().cpu().numpy(),poses_w2c=video.poses[selection].detach().cpu().numpy(),disps=video.disps[selection].detach().cpu().numpy(),K_low=video.intrinsics[selection].detach().cpu().numpy())
 def emit(video,all_frames=False):
  n=int(video.counter.value)
  if n==0:return
  stamps=video.timestamp[:n].detach().cpu().numpy().astype(int)
  poses=video.poses[:n].detach().cpu().numpy()
  rotations=Rotation.from_quat(poses[:,3:]).as_matrix().transpose(0,2,1)
  centres=-(rotations@poses[:,:3,None]).squeeze(-1)
  indices=range(n) if all_frames or not emissions else ([n-1] if stamps[-1]==current[0] else [])
  for j in indices:
   pose=np.eye(4);pose[:3,:3]=rotations[j];pose[:3,3]=centres[j]
   emissions[int(stamps[j])]=(pose,current[0])
 original_call=Frontend.__call__
 def front(front,*args,**kwargs):
  initialized=bool(front.is_initialized);video=front.video;before=bool(video.metric_depth_reg)
  previous=phase[0];phase[0]='FRONTEND_MAIN_LOOP_LOCAL_BA' if initialized else 'INITIALIZATION'
  if initialized:
   if not before:raise RuntimeError('E1 unexpected prior-off before main loop')
   n=int(video.counter.value)
   stamps=video.timestamp[:n].detach().cpu().numpy().astype(int)
   sel=np.flatnonzero(stamps<current[0])[-12:]
   if len(sel):
    values=state(video,sel.tolist());values['input_timestamp']=np.int64(current[0]);values['excluded_current_candidate']=np.bool_(True)
    save_video_npz(out/'states'/f'event_{events[0]:05d}_t{current[0]:05d}.npz',**values)
    events[0]+=1
   video.metric_depth_reg=False
  try:result=original_call(front,*args,**kwargs)
  finally:
   during=bool(video.metric_depth_reg);video.metric_depth_reg=before
   log('D_STAGE_AUDIT.jsonl',dict(input_timestamp=current[0],phase=phase[0],initialized=initialized,before=before,during=during,restored=bool(video.metric_depth_reg),intervention=initialized));phase[0]=previous
  if front.is_initialized:emit(video)
  return result
 Frontend.__call__=front
 second=Frontend.initialize_second_stage
 def second_stage(front,*a,**k):
  old=phase[0];phase[0]='INITIALIZATION_SECOND_STAGE'
  try:r=second(front,*a,**k)
  finally:phase[0]=old
  emit(front.video,True);return r
 Frontend.initialize_second_stage=second_stage
 from src.motion_filter import MotionFilter
 track=MotionFilter.track
 def tracked(self,tstamp,image,intrinsics=None,*a,**k):
  current[0]=int(tstamp)
  if intrinsics is not None:
   value=intrinsics.detach().cpu().numpy()
   log('INPUT_K.jsonl',dict(input_timestamp=current[0],image_shape=list(image.shape),K_out=value.tolist(),range=[float(image.min()),float(image.max())]))
  return track(self,tstamp,image,intrinsics,*a,**k)
 MotionFilter.track=tracked
 ba=DepthVideo.ba;signature=inspect.signature(ba)
 def audited(*a,**k):
  b=signature.bind(*a,**k);b.apply_defaults();v=b.arguments['self']
  if phase[0]=='UNMARKED':raise RuntimeError('Missing BA stage marker')
  if phase[0]=='FRONTEND_MAIN_LOOP_LOCAL_BA' and (v.metric_depth_reg or b.arguments.get('motion_only',False)):raise RuntimeError('Invalid E1 main-loop BA contract')
  log('BA_CALLS.jsonl',dict(call=calls[0],phase=phase[0],input_timestamp=current[0],metric_depth_reg=bool(v.metric_depth_reg),enable_udba=bool(b.arguments.get('enable_udba')),enable_update_uncer=bool(b.arguments.get('enable_update_uncer')),motion_only=bool(b.arguments.get('motion_only'))));calls[0]+=1
  return ba(*a,**k)
 DepthVideo.ba=audited
 tracker_run=Tracker.run
 def run_tracker(self,stream):
  r=tracker_run(self,stream);v=self.video;n=int(v.counter.value)
  save_video_npz(out/'frontend_state.npz',**state(v,slice(0,n)))
  stamps=np.asarray(sorted(emissions),int)
  save_video_npz(out/'causal_emissions.npz',timestamps=stamps,c2w=np.asarray([emissions[int(t)][0] for t in stamps]),emitted_at=np.asarray([emissions[int(t)][1] for t in stamps]))
  return r
 Tracker.run=run_tracker
 backend=SLAM.backend
 def final(self,*a,**k):
  old=phase[0];phase[0]='FINAL_GLOBAL_BA'
  try:return backend(self,*a,**k)
  finally:phase[0]=old
 SLAM.backend=final
 from src.trajectory_filler import PoseTrajectoryFiller
 filler=PoseTrajectoryFiller.__call__
 def fill(self,*a,**k):
  old=phase[0];phase[0]='TRAJECTORY_FILLER'
  try:return filler(self,*a,**k)
  finally:phase[0]=old
 PoseTrajectoryFiller.__call__=fill
 def receipt():
  Path(os.environ['GAMECAM_ARM_RECEIPT']).write_text(json.dumps(dict(arm='E1_D0_FRONTEND_MAIN_LOOP_W1_U1',BA_calls=calls[0],observer_events=events[0],emitted_poses=len(emissions),models_skipped=False,stage_only=True,formula_modified=False)))
 atexit.register(receipt)
