"""CPU-only tests bind the actual frozen DepthVideo.ba body, not a mirror."""
import ast
import contextlib
import inspect
import json
import os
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
  result,_=op.coefficient(a,b,c,valid,A5)
  np.testing.assert_allclose(result,expected,rtol=1e-7,atol=1e-8)
  self.assertEqual(result[0,2],0)
  self.assertGreater(result[1,1],0) # invalid flip uses native confidence
 def test_03_range_floor(self):
  a=np.array([[0.,1.,3.,30.,300.]])
  conf=np.array([[.1,.4,.9,.7,.6]])
  valid=a>0
  base,_=op.coefficient(a,a,conf,valid,A5)
  value,_=op.coefficient(a,a,conf,valid,RANGE)
  factor=np.maximum(.05,1/(1+(a/3.)**2))
  np.testing.assert_allclose(value,base*factor,rtol=1e-6)
  self.assertEqual(value[0,0],0)
  self.assertLessEqual(value[0,-1],.05)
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
   op.install(A5,context,lambda *x:None)
   for phase in ONLINE_PHASES+PASSTHROUGH:
    context['phase']=phase;v.metric_depth_reg=True
    v.ba(*args,enable_update_uncer=True,enable_udba=True)
    kind,a=calls[-1]
    self.assertEqual(kind,'candidate' if phase in ONLINE_PHASES else 'native')
    self.assertIs(a[6],v.uncertainties);self.assertEqual(a[18:21],(.1,.1,.001))
    self.assertTrue(a[25]);self.assertTrue(a[26]);self.assertIs(a[3],v.mono_disps)
    self.assertIs(old.__globals__['droid_backends'],native)
    if kind=='candidate':
     self.assertEqual(len(a),33);self.assertEqual(a[-2:],(True,False))
     np.testing.assert_allclose(a[-3][0].numpy(),.7);np.testing.assert_allclose(a[-3][1].numpy(),.2)
   context['phase']=ONLINE_PHASES[2]
   v.ba(*args,motion_only=True);self.assertEqual(calls[-1][0],'native')
   v.metric_depth_reg=False;v.ba(*args);self.assertEqual(calls[-1][0],'native')
   self.assertIs(calls[-1][1][3],v.zeros)
 def test_06_uniform_keeps_native_mask(self):
  v,cls,native,candidate,calls,context,mod,args=self.fixture();v.mono_disps[0,0,0]=0
  with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':mod}),patch.object(op,'load_candidate',return_value=candidate):
   op.install(UNIFORM,context,lambda *x:None);v.ba(*args)
   a=calls[-1][1];self.assertIs(a[3],v.mono_disps)
   np.testing.assert_allclose(a[-3].numpy(),.36)
 def test_07_exception_restores_dispatch(self):
  v,cls,native,candidate,calls,context,mod,args=self.fixture();old=cls.ba
  with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':mod}),patch.object(op,'load_candidate',return_value=candidate):
   op.install(A5,context,lambda *x:None);native.fail=True
   with self.assertRaises(RuntimeError):v.ba(*args)
   self.assertIs(old.__globals__['droid_backends'],native);self.assertNotIn('active_video',context)
 def test_08_configs_matrix(self):
  meta=json.loads((HERE/'INPUTS_FROZEN.json').read_text())['sequences']
  self.assertEqual(len(matrix_order()),39);self.assertEqual(len(meta),13)
  for m in meta:
   cfg=configure(m,43,Path('/fake'),Path('/weights'))
   self.assertEqual(cfg['stride'],1);self.assertTrue(cfg['tracking']['uncertainty_params']['activate'])
   self.assertTrue(cfg['tracking']['frontend']['enable_opt_dyn_mask'])
 def test_09_native_inference_source_unchanged(self):
  import hashlib
  receipt=json.loads((HERE/'VENDORED_SOURCE_SHA256.json').read_text())
  for n,row in receipt['files'].items():
   self.assertEqual(hashlib.sha256((HERE/n).read_bytes()).hexdigest(),row['sha256'])
 def test_10_no_cuda(self):self.assertFalse(torch.cuda.is_initialized())

if __name__=='__main__':
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Contracts)
 r=unittest.TextTestRunner(verbosity=2).run(suite)
 result=dict(status='PASS' if r.wasSuccessful() else 'FAIL',count=r.testsRun,
  CUDA_initialized=torch.cuda.is_initialized(),GT_read=False,actual_native_body_bound=True,
  failures=[str(x[0]) for x in r.failures],errors=[str(x[0]) for x in r.errors])
 (HERE/'CPU_B1_CHECKS.json').write_text(json.dumps(result,indent=2))
 raise SystemExit(0 if r.wasSuccessful() and not torch.cuda.is_initialized() else 1)
