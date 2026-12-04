"""CPU-only tests bind the actual frozen DepthVideo.ba body, not a mirror."""
import ast
import contextlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
import numpy as np
import torch
import online_prior as op
from protocol import *

assert not torch.cuda.is_initialized()

def actual_method(backend):
 tree=ast.parse((HERE/'depth_video_native.py').read_text(encoding='utf-8'))
 cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='DepthVideo')
 node=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='ba')
 ns={'torch':torch,'droid_backends':backend}
 exec(compile(ast.Module(body=[node],type_ignores=[]),'frozen-native-ba','exec'),ns)
 return ns['ba']

def saturation_reference(x):
 return (1. + STRENGTH_SAT_C) * (x / (x + STRENGTH_SAT_C))


class Contracts(unittest.TestCase):
 def test_01_phase_matrix(self):
  for p in ONLINE_PHASES:
   self.assertTrue(op.should_intervene(p,False,True))
   self.assertFalse(op.should_intervene(p,True,True))
   self.assertFalse(op.should_intervene(p,False,False))
  for p in PASSTHROUGH:self.assertFalse(op.should_intervene(p,False,True))
  with self.assertRaises(RuntimeError):op.should_intervene('TYPO',False,True)
 def test_02_a5_fallback(self):
  from task011b_controller import coefficient_map,arm_config
  a=np.array([[1.,2.,0.],[4.,5.,6.]])
  b=np.array([[1.,4.,0.],[4.,0.,6.]])
  c=np.array([[.9,.8,.7],[.6,.5,.4]])
  valid=np.isfinite(b)&(b>0)&(a>0)
  expected,_=coefficient_map(a,b,c,valid,arm_config('A5'))
  result,trace=op.coefficient(a,b,c,valid,TOP50)
  factor=np.clip(1/(1+(a/trace['range_z0'])**2),RANGE_FACTOR_FLOOR,1.)
  np.testing.assert_allclose(result,saturation_reference(expected*factor),rtol=1e-7,atol=1e-8)
  self.assertEqual(result[0,2],0)
  self.assertGreater(result[1,1],0)
 def test_03_same_saturation_for_all_arms(self):
  for z in (1.5,2.,4.):
   expected=max(RANGE_Z0,RANGE_Q50_MULTIPLIER*z)
   depth=np.full((10,10),z);depth.flat[:4]=[0.,np.nan,np.inf,-2.]
   a5=np.linspace(.05,.99,100).reshape(10,10)
   normalized,trace=op.adaptive_strength(depth,a5)
   self.assertEqual(trace['range_z0'],expected)
   self.assertEqual(trace['z_q50'],z)
   raw=a5.flat[4:] * max(RANGE_FACTOR_FLOOR,1./(1+(z/expected)**2))
   ref=np.quantile(raw,NORM_QUANTILE)
   self.assertAlmostEqual(trace['norm_ref'],ref)
   self.assertEqual(trace['norm_quantile'],NORM_QUANTILE)
   self.assertEqual(trace['strength_sat_c'],STRENGTH_SAT_C)
   np.testing.assert_allclose(normalized.flat[4:],saturation_reference(np.minimum(raw/ref,1)),rtol=1e-6)
   self.assertTrue(np.isfinite(normalized).all() and ((normalized>=0)&(normalized<=1)).all())
   np.testing.assert_array_equal(normalized.flat[:4],0)
   valid=np.isfinite(depth)&(depth>0)
   endpoint=[op.coefficient(depth,depth,a5,valid,arm)[0] for arm in NEW_ARMS]
   for value in endpoint[1:]:np.testing.assert_array_equal(value,endpoint[0])
 def test_03b_range_floor_and_sparse_fallback(self):
  depth=np.array([[np.nan,1.,1.,1.,300.]])
  raw,trace=op.adaptive_strength(depth,np.ones_like(depth))
  self.assertEqual(trace['range_z0'],3.)
  self.assertEqual(trace['norm_ref'],1.)
  self.assertEqual(trace['range_factor_floor'],RANGE_FACTOR_FLOOR)
  self.assertAlmostEqual(raw[0,-1],saturation_reference(RANGE_FACTOR_FLOOR))
  empty,trace=op.adaptive_strength(np.zeros((2,2)),np.ones((2,2)))
  self.assertIsNone(trace['z_q50']);np.testing.assert_array_equal(empty,0)
 def test_03c_q50_separates_from_q25(self):
  depth=np.array([[1.,1.,1.,7.,9.,300.]])
  strength,trace=op.adaptive_strength(depth,np.ones_like(depth))
  self.assertEqual(trace['z_q50'],4.)
  self.assertEqual(trace['range_z0'],4.*RANGE_Q50_MULTIPLIER)
  self.assertAlmostEqual(strength[0,-1],saturation_reference(RANGE_FACTOR_FLOOR))
  self.assertEqual(trace['norm_ref'],1.)
 def test_03d_saturation_preserves_exact_zeros_and_bounds(self):
  depth=np.full(100,5.)
  depth[:4]=[0.,-1.,np.inf,np.nan]
  a5=np.linspace(0.,1.,100)
  a5[4]=0.
  strength,trace=op.adaptive_strength(depth,a5)
  np.testing.assert_array_equal(strength[:5],0.)
  self.assertEqual(float(strength[-1]),1.)
  self.assertTrue(np.all(np.diff(strength[4:])>=0))
  valid=depth[4:]
  distance=np.clip(1./(1.+(valid/trace['range_z0'])**2),RANGE_FACTOR_FLOOR,1.)
  linear=np.clip(a5[4:] * distance / trace['norm_ref'],0.,1.)
  self.assertTrue(np.all(strength[4:] >= linear-1e-7))
  self.assertTrue(np.any(strength[4:] > linear+.05))
 def test_04_slots_survive_deletion(self):
  f={2:np.ones((2,3))*2,7:np.ones((2,3))*7,9:np.ones((2,3))*9}
  out=op.slot_fields([9.,2.],f,(2,3))
  self.assertEqual(out[0][0,0],9);self.assertEqual(out[1][0,0],2)
  for ts in ([7.5],[8.]):
   with self.assertRaises(RuntimeError):op.slot_fields(ts,f,(2,3))
  with self.assertRaises(RuntimeError):op.slot_fields([2],f,(3,3))
 def fixture(self):
  calls=[]
  class Backend:
   fail=False
   def ba(self,*args):
    calls.append(('native',args))
    if self.fail:raise RuntimeError('injected')
    return torch.zeros(1),torch.zeros(1)
  native=Backend()
  class Candidate:
   def ba(self,*args):
    calls.append(('candidate',args))
    if native.fail:raise RuntimeError('injected')
    return torch.zeros(1),torch.zeros(1),torch.zeros(1)
  cls=type('DepthVideo',(),{'ba':actual_method(native)})
  v=cls();v.ht=16;v.wd=24;v.down_scale=8;v.device='cpu';v.uncertainty_aware=False
  v.get_lock=contextlib.nullcontext;v.metric_depth_reg=True
  v.counter=types.SimpleNamespace(value=2);v.timestamp=torch.tensor([7.,2.,0.])
  v.poses=torch.zeros(3,7);v.disps=torch.ones(3,2,3);v.intrinsics=torch.ones(3,4)
  v.zeros=torch.zeros(3,2,3);v.mono_disps=torch.ones(3,2,3)
  v.uncertainties=torch.ones(3,2,3);v.temp_y_cdot=torch.zeros(3,2,3)
  v.dino_feats_resize=torch.zeros(3,4,2,3);v.affine_weights=torch.zeros(5)
  v.enable_affine_transform=True;v.enable_bidirectional_uncer=False;v.debug=False
  v.cfg={'tracking':{'uncertainty_params':dict(gamma_depth=.001,gamma_prior=.1,gamma_data=.1)}}
  context={'phase':ONLINE_PHASES[0],'strength_by_timestamp':{7:np.ones((2,3),np.float32)*.7,2:np.ones((2,3),np.float32)*.2}}
  mod=types.ModuleType('src.depth_video');mod.DepthVideo=cls
  target=torch.ones(1,2,3,2);weight=target.clone();eta=torch.ones(2,2,3)
  ii=torch.tensor([0]);jj=torch.tensor([1])
  return v,cls,native,Candidate(),calls,context,mod,(target,weight,eta,ii,jj)
 def test_05_actual_native_binding_all_phases(self):
  v,cls,native,candidate,calls,context,mod,args=self.fixture()
  old=cls.ba
  with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':mod}),patch.object(op,'load_candidate',return_value=candidate):
   op.install(TOP50,context,lambda *x:None)
   for phase in ONLINE_PHASES+PASSTHROUGH:
    context['phase']=phase;v.metric_depth_reg=True
    v.ba(*args,enable_update_uncer=True,enable_udba=True)
    kind,a=calls[-1]
    self.assertEqual(kind,'candidate' if phase in ONLINE_PHASES else 'native')
    self.assertIs(a[6],v.uncertainties);self.assertEqual(a[18:20],(.1,.1))
    self.assertAlmostEqual(a[20],.001*1.75 if kind=='candidate' else .001)
    self.assertTrue(a[25]);self.assertTrue(a[26]);self.assertIs(a[3],v.mono_disps)
    self.assertIs(old.__globals__['droid_backends'],native)
    if kind=='candidate':
     self.assertEqual(len(a),33);self.assertEqual(a[-2:],(True,False))
     np.testing.assert_allclose(a[-3][0].numpy(),.7);np.testing.assert_allclose(a[-3][1].numpy(),.2)
   context['phase']=ONLINE_PHASES[0]
   v.ba(*args,motion_only=True);self.assertEqual(calls[-1][0],'native')
   v.metric_depth_reg=False;v.ba(*args);self.assertEqual(calls[-1][0],'native')
   self.assertIs(calls[-1][1][3],v.zeros)
 def test_06_gamma_budget_is_only_argument_change(self):
  v,cls,native,candidate,calls,context,mod,args=self.fixture()
  v.mono_disps[0,0,0]=0
  v.ba(*args,enable_update_uncer=True,enable_udba=True)
  reference=calls[-1][1]
  with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':mod}),patch.object(op,'load_candidate',return_value=candidate):
   op.install(SOFT_GENTLE,context,lambda *x:None)
   v.ba(*args,enable_update_uncer=True,enable_udba=True)
   kind, actual=calls[-1]
   self.assertEqual(kind,'candidate')
   self.assertAlmostEqual(actual[20],.001*1.75)
   self.assertEqual(reference[20],.001)
   self.assertEqual(v.cfg['tracking']['uncertainty_params']['gamma_depth'],.001)
   for i in (0,1,3,6,7,8,9,10,11,12):self.assertIs(actual[i],reference[i])
   for i in (4,5):torch.testing.assert_close(actual[i],reference[i],rtol=0,atol=0)
   self.assertEqual(actual[13:20],reference[13:20])
   self.assertEqual(actual[21:30],reference[21:30])
   for arm in NEW_ARMS:
    for mean,k in [(0.,1.75),(.05,1.75),(.50,1.75),(.80,1.25/.80),(1.,1.25)]:
     if arm == SOFT_PURE:k=1.
     adjusted,multiplier=op.budget_args(reference,mean,arm)
     self.assertAlmostEqual(multiplier,k)
     self.assertAlmostEqual(adjusted[20],.001*k)
     self.assertTrue(all(adjusted[i] is reference[i] for i in range(30) if i!=20))
     high_base=list(reference);high_base[20]=.01
     adjusted,multiplier=op.budget_args(tuple(high_base),mean,arm)
     expected_high=.01 if arm==SOFT_PURE else min(.01*k,.015)
     self.assertAlmostEqual(multiplier,expected_high/.01)
     self.assertEqual(adjusted[20],expected_high)
   for phase in INIT_PHASES+('FINAL_GLOBAL_BA','TRAJECTORY_FILLER'):
    context['phase']=phase
    v.ba(*args)
    self.assertEqual(calls[-1][0],'native')
    self.assertEqual(calls[-1][1][20],.001)
 def test_07_exception_restores_dispatch(self):
  v,cls,native,candidate,calls,context,mod,args=self.fixture();old=cls.ba
  with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':mod}),patch.object(op,'load_candidate',return_value=candidate):
   op.install(TOP50,context,lambda *x:None);native.fail=True
   with self.assertRaises(RuntimeError):v.ba(*args)
   self.assertIs(old.__globals__['droid_backends'],native);self.assertNotIn('active_video',context)
 def test_08_configs_matrix(self):
  meta=json.loads((HERE/'INPUTS_FROZEN.json').read_text())['sequences']
  from workflow_protocol import NEW_COUNT, configure as configure_phase, matrix_order as queue
  self.assertEqual(len(queue()),NEW_COUNT)
  self.assertEqual(len(meta),16)
  for m in meta:
   cfg=configure_phase(m,45,Path('/fake'),Path('/weights'))
   self.assertEqual(cfg['stride'],1);self.assertTrue(cfg['tracking']['uncertainty_params']['activate'])
   self.assertTrue(cfg['tracking']['frontend']['enable_opt_dyn_mask'])
 def test_09_native_inference_source_unchanged(self):
  import hashlib
  receipt=json.loads((HERE/'VENDORED_SOURCE_SHA256.json').read_text())
  for n,row in receipt['files'].items():
   self.assertEqual(hashlib.sha256((HERE/n).read_bytes()).hexdigest(),row['sha256'])
 def test_10_no_cuda(self):self.assertFalse(torch.cuda.is_initialized())

if __name__=='__main__':
 from gt_guard import install
 install()
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Contracts)
 r=unittest.TextTestRunner(verbosity=2).run(suite)
 result=dict(status='PASS' if r.wasSuccessful() else 'FAIL',count=r.testsRun,
  CUDA_initialized=torch.cuda.is_initialized(),GT_read=False,actual_native_body_bound=True,
  failures=[str(x[0]) for x in r.failures],errors=[str(x[0]) for x in r.errors])
 (HERE/'CPU_B1_CHECKS.json').write_text(json.dumps(result,indent=2))
 raise SystemExit(0 if r.wasSuccessful() and not torch.cuda.is_initialized() else 1)
