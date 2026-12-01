"""Causal clean-latest median; no GT, models, or final map input."""
import math
from collections import OrderedDict
import numpy as np

THRESHOLD=0.11486409730327682
class CleanLatest:
 def __init__(self,minimum=5,capacity=None,bounds=(-2.3025850929940455,2.995732273553991)):
  self.minimum=minimum;self.capacity=capacity;self.bounds=bounds
  self.history=OrderedDict();self.state=None;self.first_time=None;self.last_time=-1
 def update(self,event):
  now=int(event['input_timestamp'])
  if now<=self.last_time:raise ValueError('Non-monotone observation')
  self.last_time=now
  if self.first_time is None:self.first_time=now;return 'SKIP_PHASE_SWITCH_FIRST_EVENT'
  settled=set(map(int,event['settled_timestamps']))
  if not settled or max(settled)>=now or not event['excluded_current_candidate']:raise ValueError('Noncausal input')
  obs=event['observation'];mad=obs.get('between_frame_log_mad')
  if obs.get('status')!='ESTIMATED' or int(obs.get('admitted_frames',0))<self.minimum:return 'HOLD_INSUFFICIENT_SUPPORT'
  if mad is None or not math.isfinite(float(mad)) or float(mad)>THRESHOLD:return 'HOLD_BETWEEN_FRAME_MAD'
  values=[]
  for row in event['per_keyframe']:
   stamp=int(row['index'])
   if stamp not in settled:raise ValueError('Keyframe outside settled observation')
   if row['admitted']:
    value=float(row['log_scale'])
    if not math.isfinite(value):raise ValueError('Nonfinite admitted log scale')
    values.append((stamp,value))
  if len(values)<self.minimum:return 'HOLD_INSUFFICIENT_VALID_ROWS'
  for stamp,value in values:self.history[stamp]=value
  # Capacity is by RGB timestamp, not last-update order; old frames cannot
  # evict a newer keyframe merely because they were revisited by BA.
  self.history=OrderedDict(sorted(self.history.items()))
  if self.capacity:
   while len(self.history)>self.capacity:self.history.popitem(last=False)
  before=self.state;self.state=float(np.clip(np.median(list(self.history.values())),*self.bounds))
  return 'INITIALIZE_CLEAN_LATEST' if before is None else 'UPDATE_CLEAN_LATEST'

def replay(events,emissions,method,settings,base):
 if method!='CAUSAL_CLEAN_LATEST_MEDIAN':return base(events,emissions,method,settings)
 filt=CleanLatest(int(settings['minimum_admitted_keyframes']),None,settings['log_bounds'])
 events=list(events);by_time={int(e['input_timestamp']):e for e in events}
 if len(by_time)!=len(events):raise ValueError('Duplicate event time')
 times=np.asarray(emissions['timestamps'],int);available=np.asarray(emissions['emitted_at'],int)
 poses=np.asarray(emissions['c2w'],float)
 if poses.shape!=(len(times),4,4) or np.any(np.diff(times)<=0) or np.any(np.diff(available)<0) or np.any(available<times):raise ValueError('Invalid emissions')
 raw=[];output=[];emitted=[];scales=[];trace=[];per_input=[];cursor=0
 for now in range(64):
  if now in by_time:
   event=by_time[now];action=filt.update(event);obs=event['observation']
   trace.append(dict(input_timestamp=now,method=method,action=action,between_frame_log_mad=obs.get('between_frame_log_mad'),half_log_difference=obs.get('half_log_difference'),admitted_frames=obs.get('admitted_frames'),initialized=filt.state is not None,scale=1. if filt.state is None else float(np.exp(filt.state)),history_keyframes=len(filt.history),clean_history=';'.join(f'{k}:{v:.17g}' for k,v in filt.history.items())))
  scale=1. if filt.state is None else float(np.exp(filt.state))
  ready=int(np.searchsorted(available,now,side='right'))
  if filt.state is not None:
   for pose in poses[cursor:ready]:
    out=pose.copy()
    out[:3,3]=(poses[0,:3,3]+scale*(pose[:3,3]-poses[0,:3,3])) if not output else output[-1][:3,3]+scale*(pose[:3,3]-raw[-1][:3,3])
    raw.append(pose.copy());output.append(out);emitted.append(now);scales.append(scale)
   cursor=ready
  per_input.append(dict(input_timestamp=now,initialized=filt.state is not None,scale=scale))
 if filt.state is None:
  output=list(poses.copy());emitted=[63]*len(poses);scales=[1.]*len(poses);cursor=len(poses)
 if cursor!=len(poses):raise ValueError('Missing online emissions')
 result=dict(timestamps=times,c2w=np.asarray(output).reshape(-1,4,4),raw_emitted_at=available,emitted_at=np.asarray(emitted),scale=np.asarray(scales))
 summary=dict(method=method,status='ESTIMATED' if filt.state is not None else 'INSUFFICIENT_SUPPORT',initialized_at=next((r['input_timestamp'] for r in trace if r['action']=='INITIALIZE_CLEAN_LATEST'),None),terminal_scale=1. if filt.state is None else float(np.exp(filt.state)),output_points=len(times),delayed_points=int(np.sum(result['emitted_at']>available)),maximum_added_latency_frames=int(np.max(result['emitted_at']-available)) if len(times) else 0,history_keyframes=len(filt.history),skip_first_event=True,mad_threshold=THRESHOLD,GT_read=False,final_map_read=False,native_state_written=False)
 return result,trace,per_input,summary
