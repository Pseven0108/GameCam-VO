"""Run real CPU tests without importing any historical test as __main__."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json
import pathlib
import sys
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
sys.path.insert(0,str(TASK/'src'))
suite=unittest.defaultTestLoader.discover(str(TASK/'tests'))
result=unittest.TextTestRunner(verbosity=2).run(suite)
import torch
out=TASK/'reports/CPU_TEST_RESULTS.json'
out.open('x').write(json.dumps(dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),cuda_initialized=torch.cuda.is_initialized()),indent=2)+'\n')
raise SystemExit(not result.wasSuccessful() or torch.cuda.is_initialized())
