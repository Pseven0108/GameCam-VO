"""Preserve FocalFix native depth; derive A5 from native confidence + extra flip."""
import os
import random
import time
from pathlib import Path
import numpy as np
from protocol import UNIFORM,A5,RANGE

def rng_snapshot(torch):
 return (torch.get_rng_state().clone(),torch.cuda.get_rng_state().clone(),
  random.getstate(),np.random.get_state())

def rng_restore(torch,state):
 torch.set_rng_state(state[0]);torch.cuda.set_rng_state(state[1])
 random.setstate(state[2]);np.random.set_state(state[3])

def rng_equal(torch,state):
 new=rng_snapshot(torch)
 return bool(torch.equal(state[0],new[0]) and torch.equal(state[1],new[1])
  and state[2]==new[2] and state[3][0]==new[3][0] and np.array_equal(state[3][1],new[3][1])
  and state[3][2:]==new[3][2:])

def save_weights(context,out):
 fields=context.get('strength_by_timestamp',{})
 if fields:
  ts=sorted(fields)
  np.savez_compressed(Path(out)/'PRIOR_STRENGTHS.npz',timestamps=np.asarray(ts),
   strength=np.stack([fields[t] for t in ts]))

def install(arm,context,log,out):
 import torch
 import torch.nn.functional as F
 from src.utils.mono_priors import metric_depth_estimators as mde
 from prior_adapter import effective_focal
 from online_prior import coefficient
 native_predict=mde._predict_metric3d_depth
 checked=[False];fields=context.setdefault('strength_by_timestamp',{})
 def fixed(model,image,cfg,device):
  t=time.perf_counter();h,w=image.shape[-2:];fx=effective_focal((h,w),context['K'])
  patched=dict(cfg);patched['cam']=dict(cfg['cam'],fx=fx)
  phase=context.get('phase','UNMARKED');timestamp=int(context['timestamp'])
  # Native MotionFilter invokes this only for newly accepted keyframes.
  if arm==UNIFORM:
   result=native_predict(model,image,patched,device)
   stats={};extra_seconds=0.
  else:
   captured={};original=model.inference
   def tapped(value):
    d,c,more=original(value);captured['confidence']=c.detach().clone();return d,c,more
   model.inference=tapped
   try:result=native_predict(model,image,patched,device)
   finally:model.inference=original
   scale=min(616/h,1064/w);dh=616-int(h*scale);dw=1064-int(w*scale)
   conf=captured['confidence'][:,:,dh//2:616-(dh-dh//2),dw//2:1064-(dw-dw//2)]
   conf=F.interpolate(conf,size=(h,w),mode='bilinear',align_corners=False)[0,0]
   state=rng_snapshot(torch);extra_started=time.perf_counter()
   try:flip=native_predict(model,torch.flip(image,[-1]),patched,device)
   finally:rng_restore(torch,state)
   assert rng_equal(torch,state),'Flip changed Tracker RNG'
   extra_seconds=time.perf_counter()-extra_started
   a=result.detach().float().cpu().numpy();b=flip.detach().float().cpu().numpy()[:,::-1].copy()
   confidence=conf.detach().float().cpu().numpy()
   valid=np.isfinite(a)&(a>1e-6)&np.isfinite(b)&(b>1e-6)
   weight,stats=coefficient(a,b,confidence,valid,arm)
   v=context['video'];low=weight[v.slice_h,v.slice_w].copy()
   assert tuple(low.shape)==tuple(v.disps.shape[-2:])
   if timestamp in fields:raise RuntimeError('Duplicate native keyframe prediction')
   fields[timestamp]=low
   native_valid=np.isfinite(a)&(a>1e-6)
   stats.update(mean_strength_full=float(weight.mean()),mean_strength_low=float(low.mean()),
    mean_strength_valid=float(weight[native_valid].mean()) if native_valid.any() else 0.,
    strength_low_sha256=__import__('hashlib').sha256(low.tobytes()).hexdigest(),
    flip_rng_restored=True,native_depth_returned_unchanged=True)
   if os.environ.get('B1_CONTRACT_PROBE')=='1' and not checked[0]:
    state=rng_snapshot(torch)
    try:reference=native_predict(model,image,patched,device)
    finally:rng_restore(torch,state)
    disp=lambda z:torch.where(z>0,1./z,torch.zeros_like(z))[v.slice_h,v.slice_w]
    depth_err=float((reference-result).abs().max().item())
    low_err=float((disp(reference)-disp(result)).abs().max().item())
    assert low_err<=1e-5
    log('METRIC3D_FLIP_CONTRACT.jsonl',dict(status='PASS',timestamp=timestamp,
     native_depth_max_abs=depth_err,mono_disps_low_max_abs=low_err,
     all_rng_restored=rng_equal(torch,state),input_device=str(image.device),
     autocast_enabled=torch.is_autocast_enabled(),fx_eff=fx,confidence_hw=list(conf.shape)))
    checked[0]=True
  if not torch.isfinite(result).all() or (result<0).any():raise RuntimeError('Invalid native M3D depth')
  log('DEPTH_PREDICTIONS.jsonl',dict(timestamp=timestamp,shape=list(result.shape),
   fx_eff=fx,fx_out=float(context['K'][0]),arm=arm,source='M3D_FocalFix',
   native_depth_unchanged=True,seconds=time.perf_counter()-t,extra_flip_seconds=extra_seconds,
   **stats))
  return result
 mde._predict_metric3d_depth=fixed
