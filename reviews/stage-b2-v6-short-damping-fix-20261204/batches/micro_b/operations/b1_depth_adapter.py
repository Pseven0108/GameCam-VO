"""Preserve FocalFix native depth; derive A5 from native confidence + extra flip."""
import os
import random
import time
from pathlib import Path
import numpy as np
from protocol import NEW_ARMS, USE_SHORT_UNIT_FIELD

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

def valid_depth_unit(depth):
 return (np.isfinite(depth) & (depth > 1e-6)).astype(np.float32)

def save_weights(context,out):
 selected=context.get('strength_sel_by_timestamp',{})
 saturated=context.get('strength_sat_by_timestamp',{})
 unit=context.get('strength_unit_by_timestamp',{})
 assert selected.keys()==saturated.keys()==unit.keys()
 if selected:
  ts=sorted(selected)
  sel=np.stack([selected[t] for t in ts])
  sat=np.stack([saturated[t] for t in ts])
  unit=np.stack([unit[t] for t in ts])
  arrays=dict(timestamps=np.asarray(ts),strength_sel=sel,strength_sat=sat,strength_unit=unit)
  if 'tau_final' in context:
   tau=context['tau_final']
   agree,depth=context['final_consistency_factors']
   if USE_SHORT_UNIT_FIELD and depth!=1. and agree!=0.:
    from online_prior import simplex_weights
    conflict,short,long=simplex_weights(tau,agree,depth)
    strength=np.clip(conflict*sel+short*unit+long*sat,0.,1.)
   else:
    strength=np.clip((1.-tau)*sel+tau*sat,0.,1.)
   arrays.update(tau_final=np.float64(tau),strength=strength)
  np.savez_compressed(Path(out)/'PRIOR_STRENGTHS.npz',**arrays)

def install(arm,context,log,out):
 import torch
 import torch.nn.functional as F
 from src.utils.mono_priors import metric_depth_estimators as mde
 from prior_adapter import effective_focal
 from online_prior import coefficient
 native_predict=mde._predict_metric3d_depth
 checked=[False]
 fields_sel=context.setdefault('strength_sel_by_timestamp',{})
 fields_sat=context.setdefault('strength_sat_by_timestamp',{})
 fields_unit=context.setdefault('strength_unit_by_timestamp',{})
 def fixed(model,image,cfg,device):
  t=time.perf_counter();h,w=image.shape[-2:];fx=effective_focal((h,w),context['K'])
  patched=dict(cfg);patched['cam']=dict(cfg['cam'],fx=fx)
  timestamp=int(context['timestamp'])
  # Native MotionFilter invokes this only for newly accepted keyframes.
  assert arm in NEW_ARMS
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
  w_sel,w_sat,stats=coefficient(a,b,confidence,valid,arm)
  v=context['video']
  low_sel=w_sel[v.slice_h,v.slice_w].copy()
  low_sat=w_sat[v.slice_h,v.slice_w].copy()
  low_unit=valid_depth_unit(a[v.slice_h,v.slice_w])
  assert low_sel.shape==low_sat.shape==low_unit.shape==tuple(v.disps.shape[-2:])
  if timestamp in fields_sel:raise RuntimeError('Duplicate native keyframe prediction')
  fields_sel[timestamp]=low_sel
  fields_sat[timestamp]=low_sat
  fields_unit[timestamp]=low_unit
  sha256=__import__('hashlib').sha256
  stats.update(mean_strength_sel_low=float(low_sel.mean()),mean_strength_sat_low=float(low_sat.mean()),
   strength_sel_low_sha256=sha256(low_sel.tobytes()).hexdigest(),
   strength_sat_low_sha256=sha256(low_sat.tobytes()).hexdigest(),
   strength_unit_low_sha256=sha256(low_unit.tobytes()).hexdigest(),
   strength_unit_valid_pixels=int(low_unit.sum()),
   flip_rng_restored=True,native_depth_returned_unchanged=True)
  if os.environ.get('B1D_CONTRACT_PROBE')=='1' and not checked[0]:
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
