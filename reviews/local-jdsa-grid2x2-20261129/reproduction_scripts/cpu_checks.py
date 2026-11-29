"""Numerical and isolation contracts, CPU only; regression tests retained."""
import ast
import json
import os
import sys
import unittest
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']='-1'
from common import ROOT,TASK,CROSS,sha,put
sys.path[:0]=[str(TASK/'src'),str(ROOT)]
import numpy as np
import torch
from jdsa_math import bilinear_basis,solve
from jdsa_controller import AuxiliaryJDSA

class GridComplexityChecks(unittest.TestCase):
    def test_2x2_reproduces_analytic_bilinear_field(self):
        h,w=9,13
        B=bilinear_basis(h,w,(2,2))
        y,x=np.meshgrid(np.linspace(0,1-1e-6,h),np.linspace(0,1-1e-6,w),indexing='ij')
        target=1.2+.3*x-.2*y+.1*x*y
        corners=np.array([1.2,1.5,1.,1.4])
        np.testing.assert_allclose((B@corners).reshape(h,w),target,rtol=0,atol=5e-16)
    def test_2x2_partition_and_nonnegative_at_native_size(self):
        B=bilinear_basis(45,80,(2,2))
        self.assertEqual(B.shape,(3600,4));self.assertGreaterEqual(B.min(),0)
        # Summing four float64 products can differ from unity by one ULP.
        np.testing.assert_allclose(B.sum(1),1,rtol=0,atol=2*np.finfo(np.float64).eps)
    def test_2x2_schur_matches_full_joint_system(self):
        rng=np.random.default_rng(45);n=48;p=rng.uniform(.05,1,n)
        a=dict(Cg=rng.uniform(.01,.2,n),bg=rng.normal(0,.03,n),disparity=rng.uniform(.03,.4,n),
               prior=p,eta=np.full(n,.1),strength=rng.uniform(.01,1,n),
               basis=p[:,None]*bilinear_basis(6,8,(2,2)),parameters=np.ones(4))
        result=solve(**a)
        matrix=np.block([[result['Hd'],result['E']],[result['E'].T,np.diag(result['C'])]])
        independent=np.linalg.solve(matrix,np.r_[result['v'],result['w']])
        np.testing.assert_allclose(np.r_[result['ds'],result['dz']],independent,rtol=1e-11,atol=1e-12)
    def test_weak_geometry_remains_finite_without_fabricated_scale_anchor(self):
        p=np.linspace(.02,.1,48);B=p[:,None]*bilinear_basis(6,8,(2,2))
        # Use the represented prior, so this is exactly the zero-residual case.
        represented_prior=B@np.ones(4)
        result=solve(np.zeros(48),np.zeros(48),represented_prior,p,np.full(48,.1),np.ones(48),B,np.ones(4))
        np.testing.assert_array_equal(result['ds'],np.zeros(4))
        np.testing.assert_array_equal(result['dz'],np.zeros(48))
        self.assertTrue(np.isfinite(result['condition']))
    def test_real_controller_four_parameters_preserves_poses_and_prior(self):
        import tempfile
        h,w=6,8
        args=[None]*30
        args[0]=torch.tensor([[0.,0.,0.,0.,0.,0.,1.],[.1,0.,0.,0.,0.,0.,1.]])
        args[1]=torch.full((2,h,w),.08)
        args[2]=torch.ones(4);args[3]=torch.full((2,h,w),.08)
        args[10]=torch.full((2,h,w),.1);args[11]=torch.tensor([0,1]);args[12]=torch.tensor([1,0])
        args[13]=0;args[14]=2;args[26]=False;args[28]=False
        poses=args[0].clone();prior=args[3].clone()
        class Geometry:
            def geometry_terms(self,*unused):
                return torch.full((2,h*w),.1),torch.full((2,h*w),.0001),torch.tensor([0,1])
        tempbase=ROOT/'toolchain/tmp';tempbase.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tempbase) as name:
            ctrl=AuxiliaryJDSA('hi',Geometry(),Path(name))
            updated,proof=ctrl.apply(tuple(args),[0,1],1,torch.full((2,h,w),.5),1)
            self.assertTrue(proof['jdsa_active']);self.assertEqual(ctrl.grid.shape,(48,4))
            self.assertTrue(all(v.shape==(4,) for v in ctrl.params.values()))
            np.testing.assert_array_equal(args[0],poses);np.testing.assert_array_equal(args[3],prior)
            self.assertIs(updated[0],args[0]);self.assertIsNot(updated[3],args[3])
            saved=np.load(Path(name)/'jdsa_00001.npz',allow_pickle=False)
            self.assertEqual(saved['parameters_after'].shape,(2,4));saved.close()
            _,reused=ctrl.apply(tuple(args),[0,1],1,torch.full((2,h,w),.5),2)
            self.assertFalse(reused['jdsa_active']);self.assertEqual(len(list(Path(name).glob('*.npz'))),1)
    def test_only_two_controller_source_edits(self):
        text=(CROSS/'candidate/src/jdsa_controller.py').read_text()
        expected=text.replace('self.grid=bilinear_basis(h,w)','self.grid=bilinear_basis(h,w,(2,2))').replace('else np.ones(25)','else np.ones(self.grid.shape[1])')
        self.assertEqual(expected,(TASK/'src/jdsa_controller.py').read_text())
        for p in (TASK/'src').glob('*.py'):
            if p.name!='jdsa_controller.py':self.assertEqual(p.read_bytes(),(CROSS/'candidate/src'/p.name).read_bytes())
    def test_runner_and_seed_code_unchanged(self):
        for name in ['run_arm.py','seed_receipt.py']:
            self.assertEqual((TASK/'scripts'/name).read_bytes(),(CROSS/'candidate/scripts'/name).read_bytes())
    def test_no_gt_reader_or_communication_added(self):
        for p in [TASK/'scripts/runtime_local.py',TASK/'scripts/run_arm.py',ROOT/'run_study.py']:
            strings=[x.value for x in ast.walk(ast.parse(p.read_text())) if isinstance(x,ast.Constant) and isinstance(x.value,str)]
            self.assertFalse(any(x in {'ssh','scp','shutdown','reboot','nvcc','pip','conda'} for x in strings))
            if p.parent.name=='scripts':self.assertNotIn('offline_gt',p.read_text())
    def test_preserved_source_tree(self):
        for p in (ROOT/'upstream/DROID-W').rglob('*'):
            if p.is_file():self.assertEqual(sha(p),sha(CROSS/'upstream/DROID-W'/p.relative_to(ROOT/'upstream/DROID-W')))
    def test_fixed_budget_and_existing_windows(self):
        p=json.loads((TASK/'configs/PROTOCOL.json').read_text());self.assertEqual(len(p['schedule']),12)
        self.assertEqual(len({(r['window'],r['seed']) for r in p['schedule']}),12)
        self.assertEqual((p['buffer'],p['frames'],p['stride'],p['gamma_depth']),(96,64,1,.01))
        self.assertEqual(p['new_prior_forwards'],0);self.assertEqual(p['grid_hw'],[2,2])
    def test_cuda_never_initialized(self):self.assertFalse(torch.cuda.is_initialized())

if __name__=='__main__':
    suite=unittest.defaultTestLoader.discover(str(TASK/'tests'))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(GridComplexityChecks))
    with (TASK/'reports/CPU_TEST_LOG.txt').open('x',encoding='utf-8') as f:
        result=unittest.TextTestRunner(stream=f,verbosity=2).run(suite)
    record=dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),successful=result.wasSuccessful(),cuda_initialized=torch.cuda.is_initialized())
    put(TASK/'reports/CPU_TEST_RESULTS.json',record)
    print(json.dumps(record));raise SystemExit(not result.wasSuccessful())
