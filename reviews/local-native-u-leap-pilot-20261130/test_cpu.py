"""Analytical coordinate, missing-data, phase and weighted-mass tests."""
import json,pathlib,sys,tempfile,unittest
import numpy as np
import torch
from pilot_utils import ROOT,plan,write
sys.path.insert(0,str(ROOT/'candidate/src'))
from motion_control import to_tracker,admit_chunk,sparse_pair,native_u_weight,entry_geometry_mass,matched_uniform,sample_pi3
from motion_adapter import install,MAIN
class Core(unittest.TestCase):
    def setUp(self):
        self.s=plan()['leap'];self.a=dict(tracks=np.zeros((1,4,2,2),np.float32),visibility=np.ones((1,4,2),np.float32),cov_x=np.full((1,4,2),.1,np.float32),cov_y=np.full((1,4,2),.1,np.float32),dynamic=np.ones((1,4,2),np.float32),input_hw=np.array([128,224]))
        self.a['tracks'][:]=(np.array([16.,16.])+.5)*np.array([224/640,128/360])-.5
    def test_half_pixel(self):np.testing.assert_allclose(to_tracker(self.a['tracks'][0,0,0],[128,224]),[16,16],atol=1e-5)
    def test_admitted(self):self.assertTrue(admit_chunk(self.a,self.s)['valid'].all())
    def test_occluded(self):
        self.a['visibility'][:]=.5;self.assertFalse(admit_chunk(self.a,self.s)['valid'].any())
    def test_outside(self):
        self.a['tracks'][:]=-5;self.assertFalse(admit_chunk(self.a,self.s)['valid'].any())
    def test_short(self):
        self.a['visibility'][:,0]=0;self.assertFalse(admit_chunk(self.a,self.s)['valid'].any())
    def test_bad_scale(self):
        self.a['cov_x'][:]=-1
        with self.assertRaises(ValueError):admit_chunk(self.a,self.s)
    def test_nonfinite(self):
        self.a['dynamic'][0,0,0]=np.nan
        with self.assertRaises(ValueError):admit_chunk(self.a,self.s)
    def target(self):
        y,x=np.mgrid[:5,:5];return np.stack((x,y),-1).astype(float)
    def test_collision(self):
        ch=admit_chunk(self.a,self.s);g,p=sparse_pair(ch,0,1,self.target(),self.s)
        self.assertEqual(p['attenuated_cells'],1);self.assertEqual(g[2,2],.5)
    def test_static_neutral(self):
        self.a['dynamic'][:]=.2;g,_=sparse_pair(admit_chunk(self.a,self.s),0,1,self.target(),self.s);self.assertTrue((g==1).all())
    def test_one_end_dynamic_neutral(self):
        self.a['dynamic'][:,1]=.1;g,_=sparse_pair(admit_chunk(self.a,self.s),0,1,self.target(),self.s);self.assertTrue((g==1).all())
    def test_target_conflict_neutral(self):
        g,_=sparse_pair(admit_chunk(self.a,self.s),0,1,self.target()+10,self.s);self.assertTrue((g==1).all())
    def test_grid_miss_neutral(self):
        self.a['tracks'][:]=(np.array([19.9,19.9])+.5)*np.array([224/640,128/360])-.5
        g,_=sparse_pair(admit_chunk(self.a,self.s),0,1,self.target(),self.s);self.assertTrue((g==1).all())
    def test_mass_weighted_not_arithmetic(self):
        m=torch.tensor([[[[9.,1.]]]],dtype=torch.float32);c=torch.tensor([[[.5,1.]]]);u,r=matched_uniform(m,c,torch.tensor([0]));self.assertAlmostEqual(float(u[0,0,0]),.55,places=6)
    def test_mass_sources_separate(self):
        m=torch.ones((3,2,2,2));c=torch.ones((3,2,2));c[0,0,0]=.5
        u,r=matched_uniform(m,c,torch.tensor([1,2,1]));self.assertEqual(len(r),2);self.assertEqual(float(u[1].min()),1.)
    def test_zero_mass_neutral(self):
        u,_=matched_uniform(torch.zeros(1,2,3,3),torch.full((1,3,3),.5),torch.tensor([0]));self.assertTrue((u==1).all())
    def test_mass_reject_nan(self):
        with self.assertRaises(ValueError):matched_uniform(torch.full((1,2,1,1),float('nan')),torch.ones((1,1,1)),torch.tensor([0]))
    def test_mass_reject_negative(self):
        with self.assertRaises(ValueError):matched_uniform(-torch.ones((1,2,1,1)),torch.ones((1,1,1)),torch.tensor([0]))
    def test_u_formula(self):
        u=torch.tensor([0.,.8,1.]);np.testing.assert_allclose(native_u_weight(u,True),[1,1,.1],atol=1e-6)
    def test_u_disabled(self):self.assertTrue((native_u_weight(torch.tensor([0.,.8,1.]),False)==1).all())
    def test_pi3_constant(self):
        z=sample_pi3(torch.full((2,4,7),.3),torch.zeros((2,3,5,2)));np.testing.assert_allclose(z,.3,atol=1e-7)
    def test_projection_z_gate(self):
        args=[None]*30;args[0]=torch.zeros(2,7);args[1]=torch.ones(2,2,3);args[2]=torch.tensor([2.,2.,1.,.5]);args[5]=torch.ones(1,2,2,3);args[6]=torch.ones(2,2,3);args[11]=torch.tensor([0]);args[12]=torch.tensor([1]);args[26]=True;args[28]=False
        T=torch.eye(4).repeat(2,1,1);T[1,2,3]=-1
        mass,valid,uba=entry_geometry_mass(args,T);self.assertEqual(float(mass.sum()),0.);self.assertFalse(valid.any())
    def test_identity_projection_mass(self):
        args=[None]*30;args[0]=torch.zeros(2,7);args[1]=torch.ones(2,2,3);args[2]=torch.tensor([2.,2.,1.,.5]);args[5]=torch.ones(1,2,2,3);args[6]=torch.ones(2,2,3);args[11]=torch.tensor([0]);args[12]=torch.tensor([1]);args[26]=True;args[28]=False
        m,_,_=entry_geometry_mass(args,torch.eye(4).repeat(2,1,1));self.assertAlmostEqual(float(m.sum()),1.2,places=6)

class DummyBackend:
    def __init__(self):self.calls=[]
    def ba(self,*args):self.calls.append(args);return torch.zeros(1),torch.zeros(1)
droid_backends=DummyBackend()
class Video:
    def __init__(self):
        self.counter=type('Count',(),dict(value=2))();self.timestamp=torch.arange(2).float();self._motion_stage=MAIN
    def ba(self,*args):return droid_backends.ba(*args)
class Scope(unittest.TestCase):
    def test_all_inactive_stages_preserve_all_arguments(self):
        global droid_backends
        droid_backends=DummyBackend();v=Video();args=[0]*30
        for k in [0,1,6,7,9]:args[k]=torch.zeros(2,3)
        args[15]=2;args[20]=.01
        with tempfile.TemporaryDirectory() as d:
            install(v,'BASE_U',None,d,plan())
            for stage in ['INITIALIZATION','INITIALIZATION_SECOND_STAGE',MAIN,'FINAL_GLOBAL_BA','TRAJECTORY_FILLER']:
                v._motion_stage=stage;v.ba(*args)
                self.assertTrue(all(a is b for a,b in zip(args,droid_backends.calls[-1])))
    def test_unknown_stage_rejected(self):
        v=Video();v._motion_stage='UNKNOWN'
        with tempfile.TemporaryDirectory() as d:
            install(v,'BASE_U',None,d,plan())
            with self.assertRaises(RuntimeError):v.ba(*([0]*30))

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]);result=unittest.TextTestRunner(verbosity=2).run(suite)
    write(ROOT/'results/CPU_TESTS.json',dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),success=result.wasSuccessful(),CUDA_initialized=torch.cuda.is_initialized()))
    raise SystemExit(not result.wasSuccessful())
