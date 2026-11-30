import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import sys,tempfile,unittest,types,numpy as np,torch
from sentry_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from history_control import History
from history_adapter import install,MAIN
from geometry_mass import native_u_weight,matched_uniform,entry_geometry_mass
def evidence():
    g=np.zeros((64,1,45,80),bool);g[:,:,10:20,10:20]=True
    return dict(grids=g,trusted=np.ones((64,1),bool),valid=np.ones((64,1),bool),conflicts=np.zeros((64,1),bool),max_rgb_index=np.arange(64))
class HistoryTests(unittest.TestCase):
    def setUp(self):self.h=History('synthetic',plan(),evidence());self.raw=torch.full((45,80),.5)
    def add(self,values=(.4,.4,.4)):
        for t,v in enumerate(values):self.h.put(t,torch.full((45,80),v),t)
    def test_three_required(self):
        self.h.put(0,self.raw,0);self.h.put(1,self.raw,1)
        w,_=self.h.field(2,self.raw,True);self.assertTrue(torch.equal(w,self.raw))
    def test_blend_and_outside_identity(self):
        self.add();out,r=self.h.field(3,self.raw,True);self.assertAlmostEqual(float(out[12,12]),.475,places=6)
        self.assertEqual(float(out[0,0]),.5);self.assertTrue(r[0]['used'])
    def test_write_once(self):
        self.h.put(0,self.raw,0);self.assertFalse(self.h.put(0,self.raw+.1,0));self.assertEqual(self.h.commits,1)
    def test_stores_raw(self):
        self.add();out,_=self.h.field(3,self.raw,True);self.h.put(3,self.raw,3)
        self.assertEqual(self.h.records[3]['objects'][0]['raw_median'],.5)
    def test_future_source_excluded(self):
        for t in [10,11,12]:self.h.put(t,self.raw*.8,t)
        out,_=self.h.field(9,self.raw,True);self.assertTrue(torch.equal(out,self.raw))
    def test_availability_excluded(self):
        for t in range(3):self.h.put(t,self.raw*.8,9)
        out,_=self.h.field(3,self.raw,True);self.assertTrue(torch.equal(out,self.raw))
    def test_untrusted_returns_native(self):
        self.add();self.h.e['trusted'][3,0]=False;out,_=self.h.field(3,self.raw,True);self.assertTrue(torch.equal(out,self.raw))
    def test_plain_ignores_identity_gate(self):
        self.add();self.h.e['trusted'][3,0]=False;out,_=self.h.field(3,self.raw,False);self.assertLess(float(out[12,12]),.5)
    def test_rejection_clears_trusted_history(self):
        self.add();self.h.e['trusted'][3,0]=False;self.h.put(3,self.raw,3)
        out,_=self.h.field(4,self.raw,True);self.assertTrue(torch.equal(out,self.raw))
    def test_expiration(self):
        self.add();out,_=self.h.field(12,self.raw,True);self.assertTrue(torch.equal(out,self.raw))
    def test_jump_neutral(self):
        self.add();out,r=self.h.field(3,self.raw+.3,True);self.assertTrue(torch.equal(out,self.raw+.3));self.assertEqual(r[0]['reason'],'weight_jump')
    def test_jump_resets_then_rewarms(self):
        self.add();self.h.put(3,self.raw+.3,3)
        out,_=self.h.field(4,self.raw+.25,True);self.assertTrue(torch.equal(out,self.raw+.25))
    def test_delta_cap(self):
        self.add((.01,.01,.01));out,_=self.h.field(3,self.raw+.4,False)
        self.assertLessEqual(float(((self.raw+.4)-out).max()),.100001)
    def test_invalid_nan_rejected(self):
        with self.assertRaises(ValueError):self.h.put(0,torch.full_like(self.raw,float('nan')),0)
    def test_zero_intervention_exact(self):
        self.add((.5,.5,.5));out,_=self.h.field(3,self.raw,True);self.assertTrue(torch.equal(out,self.raw))
class Geometry(unittest.TestCase):
    def test_native_formula(self):np.testing.assert_allclose(native_u_weight(torch.tensor([.7,.8,1.]),True),[1,1,.1],atol=1e-6)
    def test_mass_match_increase_and_decrease(self):
        m=torch.tensor([[[[9.,1.]]],[[[2.,8.]]]])
        c=torch.tensor([[[2.,.5]],[[1.,1.]]]);u,r=matched_uniform(m,c,torch.tensor([0,1]))
        self.assertAlmostEqual(float(u[0,0,0]),1.85,places=6);self.assertEqual(float(u[1,0,0]),1.)
    def test_zero_mass_neutral(self):
        u,_=matched_uniform(torch.zeros((1,2,2,2)),torch.full((1,2,2),3.),torch.tensor([0]));self.assertTrue((u==1).all())
    def test_actual_component_mass(self):
        m=torch.tensor([[[[9.,1.]],[[1.,9.]]]])
        c=torch.tensor([[[.5,1.]]]);u,_=matched_uniform(m,c,torch.tensor([0]));self.assertAlmostEqual(float(u[0,0,0]),.75)
class DummyBackend:
    def __init__(self):self.calls=[]
    def ba(self,*args):self.calls.append(args);return torch.zeros(1),torch.zeros(1)
droid_backends=DummyBackend()
class Video:
    def __init__(self):self.counter=type('C',(),dict(value=2))();self._history_stage=MAIN
    def ba(self,*args):return droid_backends.ba(*args)
class Scope(unittest.TestCase):
    def test_active_candidate_modifies_only_network_weight(self):
        global droid_backends
        prior=sys.modules.get('lietorch')
        class SE3:
            def __init__(self,poses):self.poses=poses
            def matrix(self):return torch.eye(4).repeat(len(self.poses),1,1)
        sys.modules['lietorch']=types.SimpleNamespace(SE3=SE3)
        try:
            for arm in ['PLAIN_HISTORY_U','TRUSTED_HISTORY_U','UNIFORM_U']:
                droid_backends=DummyBackend();v=Video();v.timestamp=torch.tensor([3.,4.]);v._history_input_index=4
                h=History('synthetic',plan(),evidence())
                for t in range(3):h.put(t,torch.full((45,80),.4),t)
                args=[None]*30;args[0]=torch.zeros((2,7));args[1]=torch.ones((2,45,80));args[2]=torch.tensor([20.,20.,40.,22.])
                args[5]=torch.ones((1,2,45,80));args[6]=torch.full((2,45,80),37/45);args[7]=torch.zeros((2,45,80));args[9]=torch.zeros(4)
                args[11]=torch.tensor([0]);args[12]=torch.tensor([1]);args[15]=2;args[20]=.01;args[23]=False;args[25]=True;args[26]=True;args[28]=False
                saved=args[6].clone()
                with tempfile.TemporaryDirectory() as d:
                    install(v,arm,h,d,plan());v.ba(*args)
                    actual=droid_backends.calls[-1]
                    self.assertTrue(all(a is b for i,(a,b) in enumerate(zip(args,actual)) if i!=5))
                    self.assertIsNot(actual[5],args[5]);self.assertTrue(torch.equal(args[6],saved))
                    if arm=='UNIFORM_U':self.assertEqual(float(actual[5].min()),float(actual[5].max()))
                    else:
                        self.assertLess(float(actual[5][0,0,12,12]),1.)
                        self.assertEqual(float(actual[5][0,0,0,0]),1.)
        finally:
            if prior is None:sys.modules.pop('lietorch',None)
            else:sys.modules['lietorch']=prior
    def test_baseline_all_arguments_identical(self):
        global droid_backends
        droid_backends=DummyBackend();v=Video();args=[None]*30
        for k in [0,1,6,7]:args[k]=torch.zeros((2,3,3))
        args[9]=torch.zeros(4);args[15]=2;args[20]=.01;args[23]=False;args[25]=True;args[26]=True;args[28]=False
        with tempfile.TemporaryDirectory() as d:
            install(v,'BASE_U',None,d,plan())
            for stage in ['INITIALIZATION','INITIALIZATION_SECOND_STAGE',MAIN,'FINAL_GLOBAL_BA','TRAJECTORY_FILLER']:
                v._history_stage=stage;v.ba(*args)
                self.assertTrue(all(a is b for a,b in zip(args,droid_backends.calls[-1])))
    def test_inactive_candidate_arguments_identical(self):
        global droid_backends
        droid_backends=DummyBackend();v=Video();args=[None]*30
        for k in [0,1,6,7]:args[k]=torch.zeros((2,3,3))
        args[9]=torch.zeros(4);args[15]=2;args[20]=.01;args[23]=False;args[25]=True;args[26]=True;args[28]=False
        with tempfile.TemporaryDirectory() as d:
            install(v,'TRUSTED_HISTORY_U',None,d,plan())
            for stage in ['INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER']:
                v._history_stage=stage;v.ba(*args);self.assertTrue(all(a is b for a,b in zip(args,droid_backends.calls[-1])))
if __name__=='__main__':
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    write(ROOT/'results/HISTORY_CPU_TESTS.json',dict(status='PASS' if r.wasSuccessful() else 'FAIL',tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),CUDA_initialized=torch.cuda.is_initialized()))
    raise SystemExit(not r.wasSuccessful())
