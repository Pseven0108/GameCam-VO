"""CPU-only tests bind the actual frozen DepthVideo.ba body, not a mirror."""
import ast
import contextlib
import json
import math
import struct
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

def frozen_strength(depth, a5, multiplier, floor, quantile, c=None):
 depth=np.asarray(depth,dtype=np.float64)
 valid=np.isfinite(depth)&(depth>1e-6)
 med=float(np.quantile(depth[valid],.50)) if valid.any() else None
 z0=max(3.,multiplier*med) if med is not None else 3.
 weights=np.zeros_like(depth)
 weights[valid]=a5[valid]*np.clip(1./(1.+(depth[valid]/z0)**2),floor,1.)
 ref=float(np.quantile(weights[valid],quantile)) if valid.sum()>=64 else 1.
 w=np.clip(weights/max(ref,1e-3),0.,1.)
 if c is not None:
  w=np.where(valid,w*(1.+c)/(w+c),0.)
 return w.astype(np.float32)


def reference_agreement(d, m, u):
 mads,z90s=[],[]
 for dk,mk,uk in zip(d,m,u):
  nonsky=np.isfinite(mk)&(mk>=.020)&(mk<=5.)
  u_weight=np.clip(1./np.maximum(45.*uk-35.,.1),0.,1.)
  static=nonsky&(u_weight>=.5)&np.isfinite(dk)&(dk>.020)
  if nonsky.sum()>=32:
   z90s.append(np.quantile(1./mk[nonsky],.90))
  lr=np.log(dk[static]/mk[static])
  lr=lr[np.abs(lr)<=1.25]
  if lr.size>=32:
   mads.append(np.median(np.abs(lr-np.median(lr))))
 if min(len(mads),len(z90s))<10:
  return 0.,None,None,len(mads),len(z90s)
 rho,z90=np.median(mads),np.median(z90s)
 def smooth(x):
  t=np.clip(x,0.,1.)
  return t*t*(3.-2.*t)
 return (1.-smooth((rho-.045)/.015))*smooth((z90-8.)/4.),rho,z90,len(mads),len(z90s)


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
  sel,sat,_=op.coefficient(a,b,c,valid,TOP50)
  np.testing.assert_array_equal(sel,frozen_strength(a,expected,2.,.45,.98))
  np.testing.assert_array_equal(sat,frozen_strength(a,expected,2.5,.60,.80,.07))
  self.assertEqual(sel[0,2],0.)
  self.assertGreater(sat[1,1],0.)

 def test_frozen_strength_endpoints_and_interpolation(self):
  for size in (5,68,200):
   depth=np.geomspace(.2,300.,size)
   depth[:4]=[0.,np.nan,np.inf,-2.]
   a5=np.linspace(0.,1.,size)
   a5[4]=0.
   sel,sat,trace=op.adaptive_strength_dual(depth,a5)
   np.testing.assert_array_equal(sel,frozen_strength(depth,a5,2.,.45,.98))
   np.testing.assert_array_equal(sat,frozen_strength(depth,a5,2.5,.60,.80,.07))
   ts,ta=torch.from_numpy(sel),torch.from_numpy(sat)
   self.assertTrue(torch.equal(op.blend_strength(ts,ta,0.),ts))
   self.assertTrue(torch.equal(op.blend_strength(ts,ta,1.),ta))
   self.assertTrue(torch.equal(op.blend_strength(ts,ta,.5),.5*ts+.5*ta))
   np.testing.assert_array_equal(sel[:5],0.)
   np.testing.assert_array_equal(sat[:5],0.)
  empty=op.adaptive_strength_dual(np.zeros((2,2)),np.ones((2,2)))
  self.assertEqual(empty[2]['native_valid_pixels'],0)
  self.assertIsNone(empty[2]['z_q50'])
  np.testing.assert_array_equal(empty[0],0.)
  np.testing.assert_array_equal(empty[1],0.)

 def test_gate_boundaries_and_monotonicity(self):
  factor=op.agreement_factors
  self.assertEqual(factor(.045,12.),(1.,1.))
  self.assertEqual(factor(.060,35.),(0.,1.))
  self.assertEqual(factor(.030,8.),(1.,0.))
  rhos=np.linspace(.045,.060,21)
  z90s=np.linspace(8.,12.,21)
  self.assertTrue(np.all(np.diff([factor(r,10.)[0] for r in rhos])<0.))
  self.assertTrue(np.all(np.diff([factor(.0525,z)[1] for z in z90s])>0.))

 def test_agreement_numpy_reference_bitwise_immutable_and_sparse(self):
  rng=np.random.default_rng(43)
  shape=(17,9,13)
  m=rng.uniform(.087,.13,shape).astype(np.float32)
  d=(m*np.exp(rng.normal(.18,.079,shape))).astype(np.float32)
  u=rng.uniform(.68,.85,shape).astype(np.float32)
  m[1]=.01
  d[2]=np.nan
  u[3]=np.inf
  m[4,0,:3]=[0.,np.inf,5.1]
  d[5,0,0]=m[5,0,0]*np.exp(1.5)
  tensors=[torch.from_numpy(x.copy()) for x in (d,m,u)]
  frozen=[x.view(torch.int32).clone() for x in tensors]
  for k in (0,7,9,10,13,17):
   tau,trace=op.causal_consistency_trust(*(x[:k] for x in tensors))
   want=reference_agreement(*(x[:k].astype(np.float64) for x in (d,m,u)))
   self.assertAlmostEqual(tau,want[0],delta=1e-4)
   if want[1] is None:
    self.assertEqual(tau,0.)
    self.assertTrue(trace['consistency_warmup'])
    self.assertIsNone(trace['consistency_rho'])
    self.assertIsNone(trace['consistency_z90'])
   else:
    self.assertFalse(trace['consistency_warmup'])
    self.assertAlmostEqual(trace['consistency_rho'],want[1],delta=1e-4)
    self.assertAlmostEqual(trace['consistency_z90'],want[2],delta=1e-4)
    scaled_tau,_=op.causal_consistency_trust(tensors[0][:k]*1.2,tensors[1][:k],tensors[2][:k])
    self.assertAlmostEqual(tau,scaled_tau,delta=1e-4)
   self.assertEqual(trace['consistency_valid_kf_mad'],want[3])
   self.assertEqual(trace['consistency_valid_kf_z90'],want[4])
   self.assertEqual(trace['consistency_confirmed_kf'],k)
  for tensor,bits in zip(tensors,frozen):
   self.assertTrue(torch.equal(tensor.view(torch.int32),bits))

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
  fields={7:np.full((2,3),.45,np.float32),2:np.full((2,3),.2,np.float32)}
  context={'phase':ONLINE_PHASES[0],'strength_sel_by_timestamp':fields,
    'strength_sat_by_timestamp':fields}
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
    self.assertAlmostEqual(a[20],.001*(.50/.45) if kind=='candidate' else .001)
    self.assertTrue(a[25]);self.assertTrue(a[26]);self.assertIs(a[3],v.mono_disps)
    self.assertIs(old.__globals__['droid_backends'],native)
    if kind=='candidate':
     self.assertEqual(len(a),33);self.assertEqual(a[-2:],(True,False))
     np.testing.assert_allclose(a[-3][0].numpy(),.45);np.testing.assert_allclose(a[-3][1].numpy(),.2)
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
   self.assertAlmostEqual(actual[20],.001*.50/.45)
   self.assertEqual(reference[20],.001)
   self.assertEqual(v.cfg['tracking']['uncertainty_params']['gamma_depth'],.001)
   for i in (0,1,3,6,7,8,9,10,11,12):self.assertIs(actual[i],reference[i])
   for i in (4,5):torch.testing.assert_close(actual[i],reference[i],rtol=0,atol=0)
   self.assertEqual(actual[13:20],reference[13:20])
   self.assertEqual(actual[21:30],reference[21:30])
   for tau,target,limit,cap in ((0.,.50,1.50,.010),(1.,1.25,1.75,.015)):
    self.assertEqual(op.blend_budget_params(tau),(target,limit,cap))
    for mean in (0.,.05,.36,.50,.85,1.):
     for base in (.001,.01,.025):
      source=(*reference[:20],base,*reference[21:])
      expected=min(base*min(max(target/max(mean,1e-4),1.),limit),max(base,cap))
      adjusted,multiplier=op.budget_args(source,mean,SOFT_GENTLE,tau=tau)
      self.assertEqual(adjusted[20],expected)
      self.assertEqual(multiplier,expected/base)
      self.assertTrue(all(adjusted[i] is source[i] for i in range(30) if i!=20))
   self.assertEqual(op.blend_budget_params(.5),(.875,1.625,.0125))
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
 def test_simplex_corners_and_zero_ulp_v4_boundaries(self):
  def bits(xs):
   return struct.pack('>'+'d'*len(xs),*xs)
  for agree,depth in [(a,1.) for a in np.linspace(0.,1.,257)]+[(0.,d) for d in np.linspace(0.,1.,257)]:
   agree,depth=float(agree),float(depth)
   tau=agree*depth
   low=1.-tau
   prior=(low*.50+tau*1.25,low*1.50+tau*1.75,low*.010+tau*.015)
   self.assertEqual(bits(prior),bits(op.blend_budget_params(tau,tau_agree=agree,tau_range=depth)))
   for base in (.001,.010,.02):
    for mean in (0.,.442,.83,1.):
     want=min(base*min(max(prior[0]/max(mean,1e-4),1.),prior[1]),max(base,prior[2]))
     self.assertEqual(bits([want]),bits([op.effective_gamma(base,mean,tau,tau_agree=agree,tau_range=depth)]))
  for target,floor,mean,want in (
      (1.00,1.00,1.00,.001),
      (.20,.45,.442,.001*(.20/.442)),
      (.20,.45,.468,.001*.45),
  ):
   kwargs=dict(tau_agree=1.,tau_range=0.,clean_short_target=target,clean_short_max=1.)
   self.assertEqual(op.blend_budget_params(0.,**kwargs),(target,1.,.010))
   self.assertEqual(op.effective_gamma(.001,mean,0.,clean_short_min=floor,**kwargs),want)
  for floor,target in ((1.,1.),(.45,.20)):
   for agree,depth in ((0.,.4),(.6,1.)):
    tau=agree*depth
    for mean in (.28,.442,1.):
     frozen=op.effective_gamma(.001,mean,tau)
     gamma=op.effective_gamma(.001,mean,tau,tau_agree=agree,tau_range=depth,
         clean_short_target=target,clean_short_max=1.,clean_short_min=floor)
     self.assertEqual(bits([frozen]),bits([gamma]))
  self.assertEqual(op.blend_budget_params(0.,tau_agree=1.,tau_range=0.),
     (CLEAN_SHORT_BUDGET_TARGET,CLEAN_SHORT_BUDGET_MAX,.010))

 def test_valid_domain_and_exact_spatial_dispatch(self):
  from b1_depth_adapter import valid_depth_unit
  depths=np.array([[.0,1e-7,1e-6,1.1e-6],[np.nan,np.inf,-1.,2.]])
  unit=valid_depth_unit(depths)
  np.testing.assert_array_equal(unit,np.array([[0.,0.,0.,1.],[0.,0.,0.,1.]],dtype=np.float32))
  sel,sat,_=op.adaptive_strength_dual(depths,np.full_like(depths,.65))
  context={'strength_sel_by_timestamp':{9:sel},'strength_sat_by_timestamp':{9:sat},
    'strength_unit_by_timestamp':{9:unit}}
  template=torch.zeros((1,2,4))
  for enabled in (True,False):
   with patch.object(op,'USE_SHORT_UNIT_FIELD',enabled):
    for agree,depth in ((0.,0.),(0.,.45),(.3,1.),(1.,1.)):
     tau=agree*depth
     old=op.blended_slot_strength([9],context,template,tau)
     result=op.blended_slot_strength([9],context,template,tau,tau_agree=agree,tau_range=depth)
     self.assertTrue(torch.equal(old.view(torch.int32),result.view(torch.int32)))
    short=op.blended_slot_strength([9],context,template,0.,tau_agree=1.,tau_range=0.)
    np.testing.assert_array_equal(short.numpy()[0],unit if enabled else sel)
    mask=torch.from_numpy(unit[None]>0)
    if enabled:
     self.assertEqual(torch.count_nonzero(1.-short[mask]).item(),0)

 def test_simplex_partition_continuity(self):
  for agree in np.linspace(0.,1.,25):
   for depth in np.linspace(0.,1.,25):
    agree,depth=float(agree),float(depth)
    tau=agree*depth
    weights=op.simplex_weights(tau,agree,depth)
    self.assertTrue(all(0.<=x<=1. for x in weights))
    self.assertTrue(math.isclose(sum(weights),1.,abs_tol=1e-15,rel_tol=0.))
    near_agree=min(1.,agree+1e-8)
    near_depth=min(1.,depth+1e-8)
    before=op.blend_budget_params(tau,tau_agree=agree,tau_range=depth)
    after=op.blend_budget_params(near_agree*near_depth,tau_agree=near_agree,tau_range=near_depth)
    self.assertLess(max(abs(a-b) for a,b in zip(before,after)),1e-6)

 def test_frontier_cannot_change_gate_or_gamma_and_cache_respects_slots(self):
  for scene_depth,expected_tau in ((13.,1.),(5.,0.)):
   self.assert_frontier_isolation(scene_depth,expected_tau)

 def assert_frontier_isolation(self,scene_depth,expected_tau):
  results=[]
  for mutate_frontier in (False,True):
   v,cls,native,candidate,calls,context,mod,_=self.fixture()
   n,h,w=12,8,12
   v.ht=h*8;v.wd=w*8
   v.counter.value=n
   v.timestamp=torch.arange(n+1,dtype=torch.float32)
   v.poses=torch.zeros(n+1,7);v.intrinsics=torch.ones(n+1,4)
   v.zeros=torch.zeros(n+1,h,w)
   v.mono_disps=torch.full_like(v.zeros,1./scene_depth)
   v.disps=v.mono_disps*torch.exp(torch.linspace(-.03,.03,h*w).reshape(h,w))
   v.uncertainties=torch.full_like(v.zeros,.70)
   v.temp_y_cdot=v.zeros.clone()
   v.dino_feats_resize=torch.zeros(n+1,4,h,w)
   if mutate_frontier:
    v.disps[n-1].fill_(.024)
    v.mono_disps[n-1].zero_()
    v.uncertainties[n-1].fill_(.96)
   context['strength_sel_by_timestamp']={j:np.full((h,w),.31,np.float32) for j in range(n+1)}
   context['strength_sat_by_timestamp']={j:np.full((h,w),.94 if j<n-1 else 0.,np.float32) for j in range(n+1)}
   context['strength_unit_by_timestamp']={j:np.ones((h,w),dtype=np.float32) for j in range(n+1)}
   logs=[]
   target=torch.zeros(1,h,w,2)
   edge=torch.tensor([0])
   args=(target,target.clone(),torch.ones(2,h,w),edge,edge+1)
   with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':mod}),patch.object(
       op,'load_candidate',return_value=candidate),patch.object(op,'causal_consistency_trust',wraps=op.causal_consistency_trust) as gate:
    op.install(SOFT_GENTLE,context,lambda file,row:logs.append(row))
    v.ba(*args)
    self.assertEqual(gate.call_args.args[0].shape[0],n-1)
    v.ba(*args)
    self.assertEqual(gate.call_count,1)
    self.assertFalse(logs[1]['consistency_refreshed'])
    self.assertEqual(logs[0]['consistency_tau'],expected_tau)
    self.assertEqual(logs[0]['w_short'],1.-expected_tau)
    self.assertEqual(logs[0]['budget_target_eff'],SAT_BUDGET_TARGET if expected_tau else CLEAN_SHORT_BUDGET_TARGET)
    self.assertEqual(logs[0]['gamma_depth_effective'],calls[0][1][20])
    self.assertEqual(logs[0]['consistency_confirmed_kf'],n-1)
    results.append((logs[0]['consistency_tau'],logs[0]['gamma_depth_effective']))
    v.timestamp[n-1]=n
    v.ba(*args)
    self.assertEqual(gate.call_count,2)
    self.assertTrue(logs[2]['consistency_refreshed'])
  self.assertEqual(results[0],results[1])
  if expected_tau==1.:
   self.assertGreater(results[0][1],.001)
  elif USE_SHORT_UNIT_FIELD:
   self.assertEqual(results[0][1],.001)
  else:
   self.assertLess(results[0][1],.001)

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
 def test_gate_source_has_no_dataset_routing(self):
  for name in ('online_prior.py','b1_depth_adapter.py','ba_adapter.py'):
   nodes=ast.walk(ast.parse((HERE/name).read_text(encoding='utf-8')))
   tokens={node.value for node in nodes if isinstance(node,ast.Constant) and isinstance(node.value,str)}
   self.assertFalse(any('downtown' in x or 'train_0' in x or x in ('sequence_meta','dataset','sequence') for x in tokens))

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
