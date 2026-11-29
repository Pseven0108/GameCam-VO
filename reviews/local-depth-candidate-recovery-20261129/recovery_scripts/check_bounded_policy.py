"""Targeted resumption/storage contracts; CPU only."""
import ast
import json
import os
from pathlib import Path
import sys
import unittest

os.environ["CUDA_VISIBLE_DEVICES"]="-1"
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import torch
from continue_bounded import POLICY,bounded_command
from resume_schedule import planned_command,validate_complete


class BoundedContracts(unittest.TestCase):
    def setUp(self):self.p=json.loads((HERE/"BOUNDED_RESUME_PROTOCOL.json").read_text())
    def test_exact_remaining_original_order(self):
        original=json.loads((HERE.parent/"candidate/configs/PROTOCOL.json").read_text())
        self.assertEqual([(r["arm"],r["seed"],r["sequence"]) for r in self.p["schedule"]],
                         [(r["arm"],r["seed"],r["sequence"]) for r in original["schedule"][5:]])
    def test_preserve_five_completed(self):
        self.assertEqual(len(self.p["keep_completed"]),5)
        for r in self.p["keep_completed"]:validate_complete(r)
    def test_existing_failed_attempts_are_preserved(self):
        for rid in self.p["failed_attempts_retained"]:
            d=HERE.parent/"candidate/outputs"/rid
            self.assertTrue(d.is_dir());self.assertFalse((d/"COMPLETE.json").exists())
    def test_recovered_slot_separate_attempt(self):self.assertEqual(self.p["schedule"][0]["run_id"],"SPLAT_JDSA_seed44_002")
    def test_only_storage_wrapper_and_env_change(self):
        row=self.p["schedule"][0];a,b=planned_command(row),bounded_command(row)
        diff=[(x,y) for x,y in zip(a,b) if x!=y]
        self.assertEqual(len(diff),2)
        self.assertIn("PYTORCH_CUDA_ALLOC_CONF="+POLICY,b)
        self.assertEqual(a[-6:],b[-6:])
    def test_fraction_is_storage_limit_only(self):
        t=ast.parse((HERE/"run_bounded_observed.py").read_text())
        calls=[n for n in ast.walk(t) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=="set_per_process_memory_fraction"]
        self.assertEqual(len(calls),1);self.assertEqual(calls[0].args[0].value,.8)
    def test_seed44_heterogeneity_disclosed(self):self.assertIn("seed44 has one ordinary-cache",self.p["interpretation"])
    def test_no_cuda(self):self.assertFalse(torch.cuda.is_initialized())


with (HERE/"reports/BOUNDED_POLICY_CPU_TEST_LOG.txt").open("x") as f:
    result=unittest.TextTestRunner(stream=f,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BoundedContracts))
r=dict(tests=result.testsRun,successful=result.wasSuccessful(),failures=len(result.failures),errors=len(result.errors),cuda_initialized=torch.cuda.is_initialized())
with (HERE/"reports/BOUNDED_POLICY_CPU_TESTS.json").open("x") as f:json.dump(r,f,indent=2)
print(json.dumps(r));raise SystemExit(not result.wasSuccessful())
