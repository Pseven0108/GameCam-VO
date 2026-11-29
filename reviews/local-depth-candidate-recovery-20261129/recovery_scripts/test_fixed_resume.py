"""Repeat the affected contract suite and original math regression after the fix."""
import json
import os
from pathlib import Path
import sys
import unittest

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE),str(ROOT),str(ROOT / "candidate/src"),str(ROOT / "candidate/scripts")]
import torch
from cpu_validation import RepeatContracts

suite = unittest.TestSuite()
suite.addTests(unittest.defaultTestLoader.discover(str(ROOT / "candidate/tests")))
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(RepeatContracts))
suite.addTests(unittest.defaultTestLoader.discover(str(HERE / "tests"), top_level_dir=str(HERE / "tests")))
with (HERE / "reports/CPU_TEST_LOG_ALLOCATOR_FIX.txt").open("x") as stream:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
receipt = dict(tests=result.testsRun, failures=len(result.failures), errors=len(result.errors),
               successful=result.wasSuccessful(), cuda_initialized=torch.cuda.is_initialized())
with (HERE / "reports/CPU_TEST_RESULTS_ALLOCATOR_FIX.json").open("x") as f:
    json.dump(receipt, f, indent=2)
print(json.dumps(receipt))
raise SystemExit(not result.wasSuccessful())
