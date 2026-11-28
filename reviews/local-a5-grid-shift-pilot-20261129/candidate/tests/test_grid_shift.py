"""Independent float64 equations and cross-call CPU contracts for grid+shift."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import importlib.util
import pathlib
import sys
import tempfile
import unittest
import numpy as np

TASK=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TASK/'src'))
from jdsa_math import alignment_basis,bilinear_basis,solve
from jdsa_controller import AuxiliaryJDSA
import torch


class GridShiftMath(unittest.TestCase):
    def inputs(self):
        rng=np.random.default_rng(1721);h,w=6,8;n=h*w
        p=rng.uniform(.1,2,n);grid=bilinear_basis(h,w)
        B,s=alignment_basis(p,'hi_shift',grid)
        return dict(Cg=rng.uniform(.05,1,n),bg=rng.normal(0,.02,n),
            disparity=p+rng.normal(0,.1,n),prior=p,eta=np.full(n,.1),
            strength=rng.uniform(.5,1,n),basis=B,parameters=s)
    def test_exact_26_parameters(self):
        a=self.inputs();self.assertEqual(a['basis'].shape,(48,26));self.assertEqual(a['parameters'].size,26)
    def test_identity_initialization(self):
        a=self.inputs();np.testing.assert_allclose(a['basis']@a['parameters'],a['prior'],rtol=1e-15,atol=1e-15)
    def test_shift_is_one_global_inverse_depth_offset(self):
        a=self.inputs();a['parameters'][-1]=.12
        np.testing.assert_allclose(a['basis']@a['parameters'],a['prior']+.12,rtol=1e-15,atol=1e-15)
    def test_constant_grid_contains_global_scale(self):
        a=self.inputs();a['parameters'][:25]=1.1;a['parameters'][-1]=-.02
        np.testing.assert_allclose(a['basis']@a['parameters'],1.1*a['prior']-.02,rtol=1e-15,atol=1e-15)
    def test_existing_grid_exactly_preserved(self):
        a=self.inputs();g=bilinear_basis(6,8);B,s=alignment_basis(a['prior'],'hi',g)
        np.testing.assert_array_equal(B,a['prior'][:,None]*g);np.testing.assert_array_equal(s,np.ones(25))
        np.testing.assert_array_equal(a['basis'][:,:25],B)
    def test_zero_shift_matches_grid_prediction(self):
        a=self.inputs();B,s=alignment_basis(a['prior'],'hi',bilinear_basis(6,8))
        rng=np.random.default_rng(4);s=rng.uniform(.8,1.2,25)
        np.testing.assert_allclose(a['basis']@np.r_[s,0.],B@s,rtol=1e-15,atol=1e-15)
    def test_schur_matches_full_74_by_74_joint_system(self):
        a=self.inputs();r=solve(**a)
        J=np.block([[r['Hd'],r['E']],[r['E'].T,np.diag(r['C'])]])
        rhs=np.r_[r['v'],r['w']];direct=np.linalg.solve(J,rhs)
        np.testing.assert_allclose(np.r_[r['ds'],r['dz']],direct,rtol=1e-10,atol=2e-12)
        self.assertLess(np.linalg.norm(J@np.r_[r['ds'],r['dz']]-rhs),1e-12)
    def test_normal_equations_match_independent_linearized_residual(self):
        a=self.inputs();r=solve(**a);B=a['basis'];beta=.01*a['strength'];res=a['disparity']-B@a['parameters']
        np.testing.assert_allclose(r['E'],-B.T@np.diag(beta),atol=1e-17)
        np.testing.assert_allclose(r['v'],B.T@(beta*res),atol=1e-17)
        np.testing.assert_allclose(r['w'],a['bg']-beta*res,atol=1e-17)
        np.testing.assert_allclose(r['Hd'],B.T@np.diag(beta)@B+np.diag(.1+.0001*np.diag(B.T@np.diag(beta)@B)),atol=1e-17)
    def test_zero_strength_recovers_unregularized_native_depth_route(self):
        a=self.inputs();a['strength'][:]=0;r=solve(**a)
        np.testing.assert_array_equal(r['ds'],np.zeros(26));np.testing.assert_allclose(r['dz'],a['bg']/(a['Cg']+a['eta']))
    def test_invalid_prior_masks_shift_too(self):
        a=self.inputs();a['prior'][::3]=0;a['basis'],a['parameters']=alignment_basis(a['prior'],'hi_shift',bilinear_basis(6,8))
        r=solve(**a);np.testing.assert_array_equal(a['basis'][::3],np.zeros((16,26)))
        np.testing.assert_allclose(r['C'][::3],a['Cg'][::3]+a['eta'][::3])
        np.testing.assert_array_equal(r['w'][::3],a['bg'][::3]);np.testing.assert_array_equal(r['corrected_prior'][::3],np.zeros(16))
    def test_no_residual_no_geometry_gradient_no_update(self):
        a=self.inputs();a['disparity']=a['basis']@a['parameters'];a['bg'][:]=0;r=solve(**a)
        np.testing.assert_array_equal(r['ds'],np.zeros(26));np.testing.assert_array_equal(r['dz'],np.zeros(48))
    def test_rank_deficient_raw_prior_is_regularized(self):
        a=self.inputs();a['prior'][:]=1;a['basis'],a['parameters']=alignment_basis(a['prior'],'hi_shift',bilinear_basis(6,8));r=solve(**a)
        self.assertGreater(r['min_eigenvalue'],0);self.assertTrue(np.isfinite(r['condition']))
    def test_reject_nonfinite_basis(self):
        with self.assertRaises(ValueError):alignment_basis(np.ones(48),'hi_shift',np.full((48,25),np.nan))
    def test_reject_extra_global_scale_basis(self):
        with self.assertRaises(ValueError):alignment_basis(np.ones(48),'hi_shift',np.ones((48,26)))
    def test_reject_unknown_kind(self):
        with self.assertRaises(ValueError):alignment_basis(np.ones(48),'unknown',bilinear_basis(6,8))
    def test_inputs_immutable(self):
        a=self.inputs();copies={k:v.copy() for k,v in a.items()};solve(**a)
        for k,v in a.items():np.testing.assert_array_equal(v,copies[k])


class ControllerContracts(unittest.TestCase):
    def context(self,evidence,negative=False):
        self.geometry_calls=0;n,h,w=3,6,8
        def geometry_terms(*args):
            self.geometry_calls+=1
            return (torch.full((2,h*w),.4),torch.full((2,h*w),-100. if negative else .01),torch.tensor([0,1]))
        geometry=type('Geometry',(),{'geometry_terms':staticmethod(geometry_terms)})()
        controller=AuxiliaryJDSA('hi_shift',geometry,evidence)
        args=[None]*30;args[0]=torch.zeros((n,7));args[1]=torch.full((n,h,w),.8)
        args[2]=torch.tensor([10.,10.,4.,3.]);args[3]=torch.full((n,h,w),.9)
        for index in (4,5,6):args[index]=torch.ones((n,h,w))
        args[10]=torch.full((2,h,w),.1);args[11]=torch.tensor([0,1]);args[12]=torch.tensor([1,0])
        args[13]=0;args[14]=2;args[26]=True;args[28]=True
        return controller,args,torch.ones_like(args[1])
    def test_raw_prior_not_modified_and_corrected_copy_returned(self):
        with tempfile.TemporaryDirectory() as d:
            ctrl,args,a=self.context(pathlib.Path(d));raw=args[3].clone();updated,proof=ctrl.apply(tuple(args),[5,9,11],12,a,1)
            self.assertTrue(torch.equal(raw,args[3]));self.assertNotEqual(updated[3].data_ptr(),args[3].data_ptr())
            self.assertEqual(proof['jdsa_parameter_count'],26)
    def test_one_solve_per_input_and_timestamp_keyed_state(self):
        with tempfile.TemporaryDirectory() as d:
            ctrl,args,a=self.context(pathlib.Path(d));ctrl.apply(tuple(args),[5,9,11],12,a,1)
            _,proof=ctrl.apply(tuple(args),[9,5,11],12,a,2)
            self.assertEqual(self.geometry_calls,1);self.assertTrue(proof['jdsa_reused_alignment']);self.assertEqual(set(ctrl.params),{5,9})
    def test_negative_corrected_prior_rejects_whole_source(self):
        with tempfile.TemporaryDirectory() as d:
            ctrl,args,a=self.context(pathlib.Path(d),negative=True);before=args[1].clone();raw=args[3].clone()
            _,proof=ctrl.apply(tuple(args),[5,9,11],12,a,1)
            self.assertEqual(proof['jdsa_rejected_sources'],2);self.assertTrue(torch.equal(before,args[1]));self.assertTrue(torch.equal(raw,args[3]))
            np.testing.assert_array_equal(ctrl.params[5],np.r_[np.ones(25),0.])
    def test_no_cuda_used(self):self.assertFalse(torch.cuda.is_initialized())


if __name__=='__main__':unittest.main(verbosity=2)
