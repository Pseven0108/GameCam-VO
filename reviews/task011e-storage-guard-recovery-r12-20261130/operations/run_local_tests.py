"""Run all CPU I/O/observer tests and unchanged receiver regressions."""
from pathlib import Path
import contextlib,io,json,os,sys,time,unittest
BASE=Path(__file__).resolve().parent
TASK=BASE/'repo/experiments/TASK011E'
os.environ['CUDA_VISIBLE_DEVICES']=''
sys.path.insert(0,str(TASK))

def main():
 stream=io.StringIO();suite=unittest.defaultTestLoader.discover(str(TASK),pattern='test_*.py')
 result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
 import torch
 assert not torch.cuda.is_initialized()
 report=dict(status='PASS' if result.wasSuccessful() else 'FAIL',tests=result.testsRun,
  failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
  skip_reasons=[dict(test=str(t),reason=r) for t,r in result.skipped],CUDA_initialized=False,when_unix=time.time())
 (BASE/'reports/R12_LOCAL_CPU_TESTS.log').write_text(stream.getvalue(),encoding='utf-8')
 (BASE/'reports/R12_LOCAL_CPU_TESTS.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps(report,indent=2));print(stream.getvalue()[-5000:])
 if not result.wasSuccessful():raise SystemExit(1)

if __name__=='__main__':main()
