"""CPU-only tests for the new control and its isolation from native stages."""
import json
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import torch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'src'))
from consistency import matched_uniform_strength
from consistency_controller import install, MAIN, OTHER


class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.a=torch.tensor([[[.1,.9],[.4,.8]]],dtype=torch.float32)
        self.g=torch.tensor([[[.5,1.],[.5,1.]]],dtype=torch.float32)
        self.m=torch.ones_like(self.a)

    def test_weighted_mass_not_unweighted_gate_average(self):
        spatial,uniform,rows=matched_uniform_strength(self.a,self.g,self.m,[0])
        scalar=float((self.a*self.g).double().sum()/self.a.double().sum())
        torch.testing.assert_close(uniform,self.a*scalar)
        self.assertNotAlmostEqual(scalar,float(self.g.mean()),places=3)
        self.assertAlmostEqual(float(spatial.sum()),float(uniform.sum()),places=6)

    def test_native_support_excludes_zero_prior(self):
        self.m[0,0,1]=0
        spatial,uniform,rows=matched_uniform_strength(self.a,self.g,self.m,[0])
        self.assertEqual(rows[0]['valid_pixels'],3)
        mask=self.m>0
        self.assertAlmostEqual(float(spatial[mask].sum()),float(uniform[mask].sum()),places=6)

    def test_no_prior_support_falls_back_to_identity(self):
        _,u,r=matched_uniform_strength(self.a,self.g,torch.zeros_like(self.m),[0])
        self.assertTrue(torch.equal(u,self.a));self.assertEqual(r[0]['uniform_gate'],1.)

    def test_all_zero_a5_is_safe(self):
        s,u,r=matched_uniform_strength(self.a*0,self.g,self.m,[0])
        self.assertTrue(torch.equal(s,u));self.assertTrue(torch.equal(u,self.a*0))

    def test_no_conflict_identity(self):
        s,u,r=matched_uniform_strength(self.a,torch.ones_like(self.g),self.m,[0])
        self.assertTrue(torch.equal(s,self.a));self.assertTrue(torch.equal(u,self.a))

    def test_non_source_slots_stay_native_a5(self):
        a=self.a.repeat(2,1,1);g=self.g.repeat(2,1,1);g[1]=1
        _,u,_=matched_uniform_strength(a,g,self.m.repeat(2,1,1),[0])
        self.assertTrue(torch.equal(u[1],a[1]))

    def test_inputs_unchanged(self):
        before=[x.clone() for x in (self.a,self.g,self.m)]
        matched_uniform_strength(self.a,self.g,self.m,[0])
        self.assertTrue(all(torch.equal(x,y) for x,y in zip(before,(self.a,self.g,self.m))))

    def test_random_float32_mass_and_relative_order(self):
        generator=torch.Generator().manual_seed(43)
        a=torch.rand((8,45,80),generator=generator)
        g=torch.where(torch.rand(a.shape,generator=generator)>.7,.5,1.)
        m=(torch.rand(a.shape,generator=generator)>.1).float()
        s,u,r=matched_uniform_strength(a,g,m,list(range(8)))
        for i,row in enumerate(r):
            self.assertLessEqual(row['absolute_mass_error'],row['tolerance'])
            torch.testing.assert_close(u[i],a[i]*row['uniform_gate'])
        self.assertGreaterEqual(float(u.min()),0.);self.assertLessEqual(float(u.max()),1.)

    def test_nan_fails_closed(self):
        self.a[0,0,0]=float('nan')
        with self.assertRaises(ValueError):matched_uniform_strength(self.a,self.g,self.m,[0])

    def test_invalid_gate_fails_closed(self):
        self.g[0,0,0]=.1
        with self.assertRaises(ValueError):matched_uniform_strength(self.a,self.g,self.m,[0])

    def test_shape_mismatch_fails_closed(self):
        with self.assertRaises(ValueError):matched_uniform_strength(self.a,self.g[:,:,:1],self.m,[0])


class Backend:
    def __init__(self):self.calls=[]
    def ba(self,*args):
        self.calls.append(args)
        return torch.zeros(1,6),torch.zeros(1,96)

droid_backends=Backend()

class Video:
    def __init__(self,stage=MAIN):
        self._local_scale_stage=stage;self.metric_depth_reg=True
        self.counter=types.SimpleNamespace(value=3);self.timestamp=torch.arange(3.)
    def ba(self,*args):return droid_backends.ba(*args)

class Extension(Backend):
    def ba(self,*args):
        result=super().ba(*args)
        return (*result,torch.zeros(1))

class SE3Stub:
    def __init__(self,poses):self.n=len(poses)
    def matrix(self):return torch.eye(4).repeat(self.n,1,1)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        global droid_backends
        droid_backends=Backend();self.native=droid_backends;self.ext=Extension()
        self.temp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.temp.name)/'BA_CALLS.jsonl'
        self.args=[None]*30
        self.args[0]=torch.zeros(3,7);self.args[0][:,6]=1.
        self.args[1]=torch.ones(3,8,12)
        self.args[2]=torch.tensor([10.,10.,5.,3.])
        self.args[3]=torch.ones_like(self.args[1]);self.args[3][2]=2.
        self.args[5]=torch.ones(2,2,8,12)
        for i in [6,7,9]:self.args[i]=torch.ones(3,8,12)
        self.args[11]=torch.tensor([2,2]);self.args[12]=torch.tensor([0,1])
        self.args[13]=1;self.args[14]=3;self.args[15]=2;self.args[20]=.01;self.args[23]=False
        self.coeff={i:torch.linspace(.1,.9,96).reshape(8,12) for i in range(3)}
        self.fake=patch.dict(sys.modules,{'lietorch':types.SimpleNamespace(SE3=SE3Stub)})
        self.fake.start()
    def tearDown(self):self.fake.stop();self.temp.cleanup()
    def install(self,stage=MAIN,mode='spatial',a5=True,extension=True):
        v=Video(stage)
        install(v,self.ext if extension else None,gate_mode=mode,a5_enabled=a5,
                coefficients=self.coeff,log_path=self.path)
        return v
    def test_main_spatial_gate(self):
        v=self.install();v.ba(*self.args)
        a=self.ext.calls[0]
        self.assertEqual(len(a),33);self.assertTrue(a[-2]);self.assertFalse(a[-1])
        torch.testing.assert_close(a[30][2],self.coeff[2]*.5)
        self.assertEqual(len(self.native.calls),0)
    def test_main_uniform_matches_own_counterfactual(self):
        v=self.install(mode='uniform');v.ba(*self.args)
        event=json.loads(self.path.read_text())
        for row in event['same_state_matching']:
            self.assertLessEqual(row['absolute_mass_error'],row['tolerance'])
        proof=pathlib.Path(self.temp.name)/event['evidence_file']
        import numpy as np
        with np.load(proof,allow_pickle=False) as z:
            self.assertTrue(np.array_equal(z['source_applied'],z['source_uniform']))
    def test_a5_only_still_uses_original_a5(self):
        v=self.install(mode='none');v.ba(*self.args)
        torch.testing.assert_close(self.ext.calls[0][30],torch.stack(list(self.coeff.values())))
    def test_base_uses_installed_native(self):
        v=self.install(mode='none',a5=False,extension=False);v.ba(*self.args)
        self.assertEqual(len(self.native.calls),1);self.assertEqual(len(self.ext.calls),0)
    def test_all_nonlocal_stages_stay_native(self):
        v=self.install()
        for stage in OTHER:v._local_scale_stage=stage;v.ba(*self.args)
        self.assertEqual(len(self.ext.calls),0);self.assertEqual(len(self.native.calls),len(OTHER))
    def test_motion_only_stays_native(self):
        v=self.install();self.args[23]=True;v.ba(*self.args)
        self.assertEqual(len(self.ext.calls),0)
    def test_disabled_depth_reg_stays_native(self):
        v=self.install();v.metric_depth_reg=False;v.ba(*self.args)
        self.assertEqual(len(self.ext.calls),0)
    def test_raw_prior_geometry_and_poses_not_replaced(self):
        v=self.install();prior=self.args[3].clone();weights=self.args[5].clone();v.ba(*self.args)
        self.assertIs(self.ext.calls[0][3],self.args[3]);self.assertIs(self.ext.calls[0][5],self.args[5])
        self.assertTrue(torch.equal(prior,self.args[3]));self.assertTrue(torch.equal(weights,self.args[5]))
    def test_missing_phase_fails_closed_and_restores_global(self):
        v=self.install(stage=None)
        with self.assertRaises(RuntimeError):v.ba(*self.args)
        self.assertIs(droid_backends,self.native)
    def test_unknown_phase_fails_closed(self):
        v=self.install(stage='WRONG')
        with self.assertRaises(RuntimeError):v.ba(*self.args)
    def test_parameter_drift_fails_closed(self):
        v=self.install();self.args[20]=.001
        with self.assertRaises(RuntimeError):v.ba(*self.args)
    def test_missing_extension_fails_closed(self):
        with self.assertRaises(ValueError):self.install(extension=False)
    def test_invalid_gate_mode_fails_closed(self):
        with self.assertRaises(ValueError):self.install(mode='unexpected')
    def test_invalid_signature_fails_closed(self):
        v=self.install()
        with self.assertRaises(RuntimeError):v.ba(*self.args[:-1])
    def test_duplicate_install_fails_closed(self):
        v=self.install()
        with self.assertRaises(RuntimeError):install(v,self.ext,gate_mode='spatial',a5_enabled=True,
            coefficients=self.coeff,log_path=self.path.parent/'another.jsonl')
    def test_invalid_a5_range_fails_closed(self):
        self.coeff[2][0,0]=1.1;v=self.install()
        with self.assertRaises(RuntimeError):v.ba(*self.args)
    def test_does_not_initialize_cuda(self):self.assertFalse(torch.cuda.is_initialized())

if __name__=='__main__':unittest.main(verbosity=2)
