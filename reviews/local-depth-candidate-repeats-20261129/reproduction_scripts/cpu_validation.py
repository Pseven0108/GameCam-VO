"""Real CPU regression and independent orchestration admission checks."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import ast, hashlib, json, pathlib, sys, unittest
ROOT=pathlib.Path(__file__).resolve().parent;TASK=ROOT/'candidate'
sys.path[:0]=[str(TASK/'src'),str(TASK/'scripts')]
import torch

class RepeatContracts(unittest.TestCase):
    def setUp(self):self.p=json.loads((TASK/'configs/PROTOCOL.json').read_text())
    def test_exact_budget(self):self.assertEqual(len(self.p['schedule']),12)
    def test_complete_seed_blocks(self):
        for seed in [43,44,45]:
            self.assertEqual(sorted(r['arm'] for r in self.p['schedule'] if r['seed']==seed),sorted(self.p['order']))
    def test_unique_attempts(self):
        self.assertEqual(len({r['run_id'] for r in self.p['schedule']}),12)
        self.assertTrue(all(r['attempt']=='001' for r in self.p['schedule']))
    def test_seed_reaches_native_call_and_config(self):
        tree=ast.parse((TASK/'scripts/run_arm.py').read_text())
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='setup_seed']
        self.assertEqual(len(calls),1);self.assertEqual(ast.unparse(calls[0].args[0]),'a.seed')
        self.assertIn("cfg['setup_seed']=a.seed",(TASK/'scripts/run_arm.py').read_text())
    def test_native_math_unchanged(self):
        for p in (TASK/'src').glob('*.py'):
            self.assertEqual(p.read_bytes(),(ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/candidate/src'/p.name).read_bytes())
    def test_native_source_byte_identical(self):
        for p in (ROOT/'upstream/DROID-W').rglob('*'):
            if p.is_file():self.assertEqual(p.read_bytes(),(ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/upstream/DROID-W'/p.relative_to(ROOT/'upstream/DROID-W')).read_bytes())
    def test_no_gpu_initialization(self):self.assertFalse(torch.cuda.is_initialized())
    def test_no_remote_in_launchers(self):
        for p in [ROOT/'run_wsl.py',ROOT/'run_schedule.py',TASK/'scripts/run_arm.py',TASK/'scripts/runtime_local.py']:
            t=ast.parse(p.read_text());calls=[]
            for n in ast.walk(t):
                if isinstance(n,ast.Constant) and isinstance(n.value,str):calls.append(n.value.lower())
            self.assertFalse(any(x in {'ssh','scp','shutdown','reboot'} for x in calls))

def main():
    suite=unittest.defaultTestLoader.discover(str(TASK/'tests'))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(RepeatContracts))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    receipt=dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),
        successful=result.wasSuccessful(),cuda_initialized=torch.cuda.is_initialized(),torch_version=torch.__version__)
    (TASK/'reports/CPU_TEST_RESULTS.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt));raise SystemExit(not result.wasSuccessful())

if __name__=='__main__':main()
