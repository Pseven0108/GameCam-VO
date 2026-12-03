"""Existing TASK011B A5 with B1 phase coverage; native U/weights untouched."""
import hashlib
import importlib.util
import inspect
from pathlib import Path
import numpy as np
from protocol import *

def should_intervene(phase,motion_only,metric):
 if phase not in ONLINE_PHASES+PASSTHROUGH:raise RuntimeError('Unregistered BA phase '+str(phase))
 return phase in ONLINE_PHASES and not motion_only and bool(metric)

def coefficient(native,flip,confidence,tta_valid,arm):
 from task011b_controller import coefficient_map,arm_config
 value,stats=coefficient_map(native,flip,confidence,tta_valid,arm_config('A5'))
 if arm==RANGE:
  z=np.asarray(native,dtype=np.float64)
  factor=np.clip(1./(1.+(z/RANGE_Z0)**2),RANGE_FACTOR_FLOOR,1.)
  value=np.where(np.isfinite(z)&(z>1e-6),value*factor,0.)
  stats.update(range_z0=RANGE_Z0,range_factor_floor=RANGE_FACTOR_FLOOR,
   range_floor_applies_to='range_factor_only; preserves zero A5/native-invalid')
 assert arm in (A5,RANGE) and np.isfinite(value).all() and ((value>=0)&(value<=1)).all()
 return value.astype(np.float32),stats

def slot_fields(timestamps,fields,shape):
 out=[]
 for timestamp in timestamps:
  ts=float(timestamp)
  if not ts.is_integer() or int(ts) not in fields:raise RuntimeError('No exact timestamp prior identity')
  value=fields[int(ts)]
  if tuple(value.shape)!=tuple(shape):raise RuntimeError('Native sampling-grid mismatch')
  out.append(value)
 return out

def load_candidate():
 p=Path(CADP_PATH);assert hashlib.sha256(p.read_bytes()).hexdigest()==CADP_SHA256
 spec=importlib.util.spec_from_file_location('task011b_cadp_dr_c3414af6',str(p))
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def install(arm,context,log,probe_callback=None):
 import torch
 from src.depth_video import DepthVideo
 native=DepthVideo.ba;namespace=native.__globals__;backend=namespace['droid_backends']
 candidate=load_candidate();context['native_video_ba']=native
 fields=context.setdefault('strength_by_timestamp',{})
 counter=[0];parity_done=[False]
 class Proxy:
  def __getattr__(self,name):return getattr(backend,name)
  def ba(self,*args):
   assert len(args)==30,'Frozen binding signature drift'
   v=context['active_video'];phase=context.get('phase','UNMARKED')
   active=should_intervene(phase,bool(args[23]),v.metric_depth_reg)
   if probe_callback and not parity_done[0] and phase in ONLINE_PHASES and not args[23]:
    probe_callback(args,backend.ba,candidate);parity_done[0]=True
   n=int(v.counter.value);ts=v.timestamp[:n].detach().cpu().tolist()
   row=dict(call=counter[0],phase=phase,intervention=active,arm=arm,
    iterations=int(args[15]),motion_only=bool(args[23]),metric_depth_reg=bool(v.metric_depth_reg),
    gamma_data=float(args[18]),gamma_prior=float(args[19]),gamma_depth=float(args[20]),
    enable_update_uncer=bool(args[25]),enable_udba=bool(args[26]),
    geometry_enable=False,keyframe_input_indices=[int(x) for x in ts],
    original_U_and_geometric_weights_forwarded=True)
   counter[0]+=1
   if active:
    if arm==UNIFORM:strength=torch.full_like(v.disps,UNIFORM_STRENGTH)
    else:
     strength=torch.zeros_like(v.disps)
     aligned=slot_fields(ts,fields,v.disps.shape[-2:])
     for k,value in enumerate(aligned):strength[k].copy_(torch.as_tensor(value,device=v.device))
    result=candidate.ba(*args,strength.contiguous(),True,False)
    eligible=args[3][:n]>0;sample=strength[:n][eligible]
    row.update(dispatch='CADP_DR',mean_strength_valid=float(sample.mean().item()) if sample.numel() else 0.,
     min_strength_valid=float(sample.min().item()) if sample.numel() else 0.,
     max_strength_valid=float(sample.max().item()) if sample.numel() else 0.,
     eligible_pixels=int(eligible.sum().item()),strength_pixels=int(sample.numel()))
   else:
    result=backend.ba(*args);row['dispatch']='FROZEN_NATIVE'
   log('ONLINE_BA_CALLS.jsonl',row)
   return result
 proxy=Proxy()
 signature=inspect.signature(native)
 def wrapped(v,*args,**kwargs):
  assert namespace['droid_backends'] is backend,'Competing BA dispatch adapter'
  bound=signature.bind(v,*args,**kwargs);bound.apply_defaults()
  phase=context.get('phase','UNMARKED')
  if not should_intervene(phase,bound.arguments['motion_only'],v.metric_depth_reg):
   # Final BA/Filler invoke the original C binding directly, including native
   # prior-free eta, native gamma arguments, and read-only Final profiling.
   log('ONLINE_PASSTHROUGH.jsonl',dict(phase=phase,motion_only=bool(bound.arguments['motion_only']),
    metric_depth_reg=bool(v.metric_depth_reg),dispatch='FROZEN_NATIVE'))
   return native(v,*args,**kwargs)
  context['active_video']=v
  namespace['droid_backends']=proxy
  try:return native(v,*args,**kwargs)
  finally:
   namespace['droid_backends']=backend
   context.pop('active_video',None)
 DepthVideo.ba=wrapped
 context.update(native_backend=backend,installed_video_ba=wrapped,online_arm=arm)
 return wrapped
