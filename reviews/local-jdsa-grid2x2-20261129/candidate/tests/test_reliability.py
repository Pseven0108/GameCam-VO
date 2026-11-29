import os,sys,pathlib,unittest,json
os.environ['CUDA_VISIBLE_DEVICES']='-1'
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'candidate/src'))
import numpy as np
from module_reliability import error_rank_strength,flip_strength,matched_uniform
from module_controller import eligible,MAIN,OTHER
import torch

class ReliabilityTests(unittest.TestCase):
    def test_rank_direction(self):
        v=error_rank_strength(np.arange(12).reshape(3,4));self.assertEqual(v[0,0],1);self.assertEqual(v[-1,-1],.5);self.assertTrue((np.diff(v.ravel())<0).all())
    def test_rank_invariant_units(self):
        e=np.array([[1.,2.,2.],[7.,8.,9.]])
        np.testing.assert_array_equal(error_rank_strength(e),error_rank_strength(23*e+4))
    def test_rank_ties(self):np.testing.assert_array_equal(error_rank_strength(np.ones((3,4))),np.full((3,4),.75))
    def test_rank_permutation(self):
        e=np.arange(12).reshape(3,4);np.testing.assert_array_equal(error_rank_strength(e[:,::-1])[:,::-1],error_rank_strength(e))
    def test_rank_reject_nan(self):
        with self.assertRaises(ValueError):error_rank_strength(np.full((2,2),np.nan))
    def test_rank_reject_negative(self):
        with self.assertRaises(ValueError):error_rank_strength(-np.ones((2,2)))
    def test_flip_agreement(self):np.testing.assert_array_equal(flip_strength(np.ones((2,3)),np.ones((2,3))),np.ones((2,3)))
    def test_flip_symmetric(self):
        a=np.array([[1.,2.],[3.,4.]]);b=np.array([[2.,3.],[5.,6.]])
        np.testing.assert_array_equal(flip_strength(a,b),flip_strength(b,a))
    def test_flip_scale_invariant(self):
        a=np.array([[1.,2.],[3.,4.]]);b=a*1.01
        np.testing.assert_allclose(flip_strength(a,b),flip_strength(a*33,b*33))
    def test_flip_floor(self):np.testing.assert_array_equal(flip_strength(np.ones((2,3)),np.ones((2,3))*10),np.full((2,3),.5))
    def test_flip_reject_zero(self):
        with self.assertRaises(ValueError):flip_strength(np.zeros((2,3)),np.ones((2,3)))
    def test_uniform_same_support_mass(self):
        a=np.linspace(.5,1,12).reshape(3,4);m=np.arange(12).reshape(3,4)%3!=0
        u=matched_uniform(a,m);self.assertAlmostEqual(float(u[m].sum()),float(a[m].sum()),places=6);self.assertEqual(np.unique(u).size,1)
    def test_empty_support_neutral(self):np.testing.assert_array_equal(matched_uniform(np.full((2,3),.5),np.zeros((2,3))),np.ones((2,3)))
    def test_missing_phase_stops(self):
        with self.assertRaises(RuntimeError):eligible(None,False,True)
    def test_invalid_phase_stops(self):
        with self.assertRaises(RuntimeError):eligible('LOCAL',False,True)
    def test_motion_only_neutral(self):self.assertFalse(eligible(MAIN,True,True))
    def test_initialization_backend_filler_neutral(self):
        for stage in OTHER:self.assertFalse(eligible(stage,False,True))
    def test_only_main_local_allowed(self):self.assertTrue(eligible(MAIN,False,True));self.assertFalse(eligible(MAIN,False,False))
    def test_no_cuda_initialization(self):self.assertFalse(torch.cuda.is_initialized())

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ReliabilityTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    (ROOT/'candidate/reports/RELIABILITY_CPU_TESTS.json').write_text(json.dumps(dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),cuda_initialized=torch.cuda.is_initialized()),indent=2))
    raise SystemExit(not result.wasSuccessful())
