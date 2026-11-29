import os,sys,pathlib,unittest,json
os.environ['CUDA_VISIBLE_DEVICES']='-1'
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'candidate/src'))
import numpy as np
from jdsa_math import bilinear_basis,solve

class JDSATests(unittest.TestCase):
    def data(self,kind='splat'):
        rng=np.random.default_rng(13);h,w=6,8;P=h*w;p=rng.uniform(.1,2,P);d=p+rng.normal(0,.1,P)
        basis=np.stack([p,np.ones(P)],1) if kind=='splat' else p[:,None]*bilinear_basis(h,w,(3,3))
        s=np.array([1.,0.]) if kind=='splat' else np.ones(9)
        return dict(Cg=rng.uniform(.05,1,P),bg=rng.normal(0,.02,P),disparity=d,prior=p,eta=np.full(P,.1),strength=rng.uniform(.5,1,P),basis=basis,parameters=s)
    def compare_joint(self,kind):
        a=self.data(kind);r=solve(**a)
        joint=np.block([[r['Hd'],r['E']],[r['E'].T,np.diag(r['C'])]])
        truth=np.linalg.solve(joint,np.r_[r['v'],r['w']])
        np.testing.assert_allclose(np.r_[r['ds'],r['dz']],truth,rtol=1e-11,atol=1e-12)
        self.assertLess(np.linalg.norm(joint@truth-np.r_[r['v'],r['w']]),1e-12)
    def test_splat_schur_vs_full_joint(self):self.compare_joint('splat')
    def test_grid_schur_vs_full_joint(self):self.compare_joint('hi')
    def test_grid_partition(self):np.testing.assert_allclose(bilinear_basis(45,80).sum(1),1,atol=2e-16)
    def test_grid_nonnegative(self):self.assertTrue((bilinear_basis(45,80)>=0).all())
    def test_grid_constant_scale(self):np.testing.assert_allclose(bilinear_basis(45,80)@np.full(25,1.4),1.4)
    def test_no_prior_recovers_native_damping(self):
        a=self.data();a['strength'][:]=0;r=solve(**a)
        np.testing.assert_allclose(r['dz'],a['bg']/(a['Cg']+a['eta']));np.testing.assert_array_equal(r['ds'],np.zeros(2))
    def test_zero_residual_zero_update(self):
        a=self.data();a['disparity']=a['prior'].copy();a['bg'][:]=0;r=solve(**a)
        np.testing.assert_array_equal(r['ds'],np.zeros(2));np.testing.assert_array_equal(r['dz'],np.zeros(48))
    def test_prior_mask_eta_route(self):
        a=self.data();a['prior'][::3]=0;a['basis'][::3]=0;r=solve(**a)
        np.testing.assert_allclose(r['C'][::3],a['Cg'][::3]+a['eta'][::3]);np.testing.assert_array_equal(r['w'][::3],a['bg'][::3])
    def test_prior_gradient_sign(self):
        a=self.data();a['bg'][:]=0;a['disparity']=a['prior']+1;r=solve(**a)
        self.assertTrue((r['w']<0).all());self.assertLess(r['dz'].mean(),0)
    def test_inputs_immutable(self):
        a=self.data();copies={k:v.copy() for k,v in a.items()};solve(**a)
        for k,v in a.items():np.testing.assert_array_equal(v,copies[k])
    def test_nonfinite_rejected(self):
        a=self.data();a['bg'][0]=np.nan
        with self.assertRaises(ValueError):solve(**a)
    def test_bad_strength_rejected(self):
        a=self.data();a['strength'][0]=1.1
        with self.assertRaises(ValueError):solve(**a)
    def test_not_fixed_map_scale_fit(self):
        a=self.data();r=solve(**a);self.assertGreater(np.linalg.norm(r['ds']),0);self.assertGreater(np.linalg.norm(r['dz']),0)

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(JDSATests))
    (ROOT/'candidate/reports/JDSA_CPU_TESTS.json').write_text(json.dumps(dict(tests=result.testsRun,errors=len(result.errors),failures=len(result.failures)),indent=2))
    raise SystemExit(not result.wasSuccessful())
