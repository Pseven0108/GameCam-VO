"""Prepare observation-only scale layers and seal before independent scoring.

Native historical runs contain only final keyframe maps. Their causal results
are explicitly unavailable. No historical final map is relabelled online.
"""
import argparse,hashlib,importlib.util,json,math,sys,time
from pathlib import Path
import numpy as np
from clean_latest import CleanLatest
from input_adapter import HERE,OLD,NATIVE,sha,native_video,K_out

GEOM_PATH=Path(r'D:\aaa\GameCam-VO-FIXED-SHAPE-SCALE-20261129\scale_math.py')
PROTOCOL_PATH=Path(r'D:\aaa\GameCam-VO-CAUSAL-FIXED-SCALE-20261130\PROTOCOL.json')
SETTINGS=json.loads(PROTOCOL_PATH.read_text())['geometry_support']
s=importlib.util.spec_from_file_location('frozen_scale_math',GEOM_PATH);G=importlib.util.module_from_spec(s);s.loader.exec_module(G)
def load(p,keys=None):
 with np.load(p,allow_pickle=False) as z:return {k:z[k].copy() for k in (z.files if keys is None else keys)}
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def uniform(poses,scale):
 x=np.asarray(poses,dtype=np.float64).copy();o=x[0,:3,3].copy();x[:,:3,3]=o+scale*(x[:,:3,3]-o);return x
def observe(seq,state,now=None,half_boundary=None):
 stamps=np.asarray(state['timestamps'],int);d=state.get('disps',state.get('droid_disps'));p=state.get('poses_w2c',state.get('tum_poses'));k=state.get('K_low',state.get('intrinsics'))
 if k.ndim==2:
  if not np.all(k==k[0]):raise ValueError('Variable intrinsics unsupported by frozen scale geometry')
  k=k[0]
 if not np.array_equal(k,K_out(seq)/8):raise ValueError('Mismatch with true effective K_out/8')
 if now is not None and (np.any(stamps>=now) or np.any(np.diff(stamps)<=0)):raise ValueError('Noncausal input')
 priors=[];hashes=[]
 for t in stamps:
  path=HERE/'unidepth'/seq/f'{t:05d}.npz'
  if not path.exists():raise FileNotFoundError('PRIOR_PENDING '+str(path))
  with np.load(path,allow_pickle=False) as z:
   if not np.array_equal(z['K_out'],K_out(seq)):raise ValueError('UniDepth K mismatch')
   priors.append(z['depth'][3::8,3::8].copy())
  hashes.append(dict(timestamp=int(t),sha256=sha(path)))
 support,counts=G.geometric_support(d,p,k,SETTINGS)
 obs,rows,_,valid=G.estimate_scale(d,np.asarray(priors),support,stamps,SETTINGS)
 # Generalize the *diagnostic split*, not the support/scale formula, from the
 # old hard-coded RGB32 to chronological halves of this observed context.
 if half_boundary is None:half_boundary=(float(stamps[0])+float(stamps[-1]))/2
 halves=[set(stamps[stamps<half_boundary]),set(stamps[stamps>=half_boundary])]
 logs=[]
 for label,subset in zip(('first_half','second_half'),halves):
  v=[r['log_scale'] for r in rows if r['admitted'] and r['index'] in subset]
  obs[label+'_frames']=len(v);obs[label+'_scale']=float(np.exp(np.median(v))) if len(v)>=5 else None;logs.append(v)
 a,b=obs['first_half_scale'],obs['second_half_scale'];obs['half_log_difference']=float(np.log(b/a)) if a is not None and b is not None else None
 return dict(input_timestamp=now,settled_timestamps=stamps.tolist(),excluded_current_candidate=now is not None,observation=obs,per_keyframe=rows,supporting_pixels=int(support.sum()),valid_pixels=int(valid.sum()),prior_hashes=hashes,GT_read=False,final_map_read=now is None,half_boundary_rgb=half_boundary)
def causal(events,emissions,total):
 filt=CleanLatest(capacity=80);bytime={int(e['input_timestamp']):e for e in events}
 if len(bytime)!=len(events):raise ValueError('Duplicate observation event')
 ts=np.asarray(emissions['timestamps'],int);av=np.asarray(emissions['emitted_at'],int);poses=emissions['c2w']
 if poses.shape!=(len(ts),4,4) or np.any(np.diff(ts)<=0) or np.any(np.diff(av)<0) or np.any(av<ts) or np.any(av>=total):raise ValueError('Invalid emissions')
 output=[];raw=[];emitted=[];scales=[];trace=[];cursor=0
 for now in range(total):
  if now in bytime:
   event=bytime[now];action=filt.update(event)
   trace.append(dict(input_timestamp=now,action=action,scale=1. if filt.state is None else float(np.exp(filt.state)),history_keyframes=len(filt.history),clean_history=dict(filt.history),between_frame_log_mad=event['observation'].get('between_frame_log_mad'),half_log_difference=event['observation'].get('half_log_difference')))
  scale=1. if filt.state is None else float(np.exp(filt.state));ready=int(np.searchsorted(av,now,side='right'))
  if filt.state is not None:
   for pose in poses[cursor:ready]:
    out=pose.copy();out[:3,3]=poses[0,:3,3]+scale*(pose[:3,3]-poses[0,:3,3]) if not output else output[-1][:3,3]+scale*(pose[:3,3]-raw[-1][:3,3])
    output.append(out);raw.append(pose.copy());emitted.append(now);scales.append(scale)
   cursor=ready
 if filt.state is None:output=list(poses.copy());emitted=[total-1]*len(poses);scales=[1.]*len(poses);cursor=len(poses)
 if cursor!=len(poses):raise ValueError('Lost pose emission')
 terminal=1. if filt.state is None else float(np.exp(filt.state))
 return dict(timestamps=ts,c2w=np.asarray(output).reshape(-1,4,4),raw_emitted_at=av,emitted_at=np.asarray(emitted),scale=np.asarray(scales)),trace,terminal

def native_only(seq):
 dest=HERE/'part2_native'/seq
 if (dest/'SCALE_OUTPUTS_SEAL.json').exists():return
 dest.mkdir(parents=True,exist_ok=True)
 path=native_video(seq);v=load(path,('timestamps','droid_disps','tum_poses','intrinsics'))
 trajectory=path.parent/'traj/est_poses_full.txt';rows=np.loadtxt(trajectory)
 if not np.array_equal(rows[:,0],np.arange(len(rows))):raise ValueError('Native trajectory order')
 record=observe(seq,v,half_boundary=len(rows)/2)
 scale=record['observation'].get('scale')
 from scipy.spatial.transform import Rotation
 poses=np.repeat(np.eye(4)[None],len(rows),axis=0);poses[:,:3,3]=rows[:,1:4];poses[:,:3,:3]=Rotation.from_quat(rows[:,4:8]).as_matrix()
 write(dest/'native_OFFLINE_GLOBAL_SCALE.json',dict(scale=scale,**record))
 np.savez_compressed(dest/'native_RAW_final.npz',c2w=poses,timestamps=np.arange(len(poses)))
 if scale is not None:np.savez_compressed(dest/'native_OFFLINE_GLOBAL_SCALE_final.npz',c2w=uniform(poses,scale),timestamps=np.arange(len(poses)),scale=scale)
 files=[p for p in dest.rglob('*') if p.is_file()]
 write(dest/'SCALE_OUTPUTS_SEAL.json',dict(status='SEALED_PRE_GT',sequence=seq,time_unix=time.time(),GT_read=False,BA_feedback=False,source=dict(video_sha256=sha(path),trajectory_sha256=sha(trajectory),keyframes=len(v['timestamps'])),files=[dict(path=p.relative_to(dest).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in files]))
 print('NATIVE_SEALED',seq,scale,flush=True)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--sequence',required=True,choices=list(NATIVE));ap.add_argument('--native-only',action='store_true');a=ap.parse_args();seq=a.sequence
 if a.native_only:return native_only(seq)
 dest=HERE/'part2_scale'/seq
 if (dest/'SCALE_OUTPUTS_SEAL.json').exists():print('ALREADY_SEALED',seq);return
 dest.mkdir(parents=True,exist_ok=True)
 attempt=f'e1_{seq}_b560_s43_a01';received=HERE/'received'/attempt
 if not (received/'LOCAL_RECEIPT.json').exists():raise RuntimeError('E1_NOT_RECEIVED')
 sources={}
 for arm,video_path in (('native',native_video(seq)),('e1',next((received/'outputs').glob('*/video.npz')))):
  v=load(video_path,('timestamps','droid_disps','tum_poses','intrinsics'))
  count=len(np.loadtxt(video_path.parent/'traj/est_poses_full.txt'))
  record=observe(seq,v,half_boundary=count/2)
  scale=record['observation'].get('scale')
  write(dest/f'{arm}_OFFLINE_GLOBAL_SCALE.json',dict(scale=scale,**record))
  # Full final trajectories are saved before official alignment in these txts.
  from scipy.spatial.transform import Rotation
  rows=np.loadtxt(video_path.parent/'traj/est_poses_full.txt')
  if not np.array_equal(rows[:,0],np.arange(len(rows))):raise ValueError('Final trajectory order')
  poses=np.repeat(np.eye(4)[None],len(rows),axis=0);poses[:,:3,3]=rows[:,1:4];poses[:,:3,:3]=Rotation.from_quat(rows[:,4:8]).as_matrix()
  np.savez_compressed(dest/f'{arm}_RAW_final.npz',c2w=poses,timestamps=np.arange(len(poses)))
  if scale is not None:np.savez_compressed(dest/f'{arm}_OFFLINE_GLOBAL_SCALE_final.npz',c2w=uniform(poses,scale),timestamps=np.arange(len(poses)),scale=scale)
  sources[arm]=dict(video_sha256=sha(video_path),trajectory_sha256=sha(video_path.parent/'traj/est_poses_full.txt'),keyframes=len(v['timestamps']))
  if arm=='e1':e1poses=poses
 write(dest/'NATIVE_CAUSAL_AVAILABILITY.json',dict(status='UNAVAILABLE_HISTORICAL_ONLINE_STATE_NOT_CAPTURED',causal_metrics_computed=False,reason='Historical Native runs retained final keyframe maps and final full trajectories, not per-event pre-Final-BA states or timestamped online emissions. No unauthorized Native rerun; final states cannot be used as online evidence.'))
 frontend=load(received/'observer/frontend_state.npz')
 front_record=observe(seq,frontend,half_boundary=len(e1poses)/2)
 front_record['final_map_read']=False;front_record['frontend_completed_map']=True
 write(dest/'e1_FRONTEND_GLOBAL_SCALE_OFFLINE.json',front_record)
 events=[]
 for path in sorted((received/'observer/states').glob('*.npz')):
  state=load(path);now=int(state['input_timestamp']);events.append(observe(seq,state,now))
 for index,e in enumerate(events):write(dest/'events'/f'event_{index:05d}.json',e)
 emissions=load(received/'observer/causal_emissions.npz')
 online,trace,terminal=causal(events,emissions,len(e1poses))
 np.savez_compressed(dest/'e1_CAUSAL_CLEAN_LATEST_online.npz',**online)
 np.savez_compressed(dest/'e1_RAW_online.npz',**emissions)
 np.savez_compressed(dest/'e1_TERMINAL_CAUSAL_SCALE_OFFLINE_final.npz',c2w=uniform(e1poses,terminal),timestamps=np.arange(len(e1poses)),scale=terminal)
 initialized=next((e['input_timestamp'] for e in trace if e['action']=='INITIALIZE_CLEAN_LATEST'),None)
 write(dest/'CAUSAL_TRACE.json',dict(events=trace,status='ESTIMATED' if initialized is not None else 'INSUFFICIENT_SUPPORT_RAW_FALLBACK',terminal_scale=terminal,initialized_at=initialized,delayed_points=int(np.sum(online['emitted_at']>online['raw_emitted_at'])),maximum_added_latency_frames=int(np.max(online['emitted_at']-online['raw_emitted_at'])),history_capacity=80,observation_window=12,threshold=0.11486409730327682,GT_read=False))
 files=[p for p in dest.rglob('*') if p.is_file()]
 write(dest/'SCALE_OUTPUTS_SEAL.json',dict(status='SEALED_PRE_GT',sequence=seq,time_unix=time.time(),GT_read=False,BA_feedback=False,parameters_tuned_after_GT=False,native_causal_available=False,source=sources,geometry_source_sha256=sha(GEOM_PATH),geometry_protocol_sha256=sha(PROTOCOL_PATH),files=[dict(path=p.relative_to(dest).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in files]))
 print('SEALED',seq,terminal,flush=True)
if __name__=='__main__':main()
