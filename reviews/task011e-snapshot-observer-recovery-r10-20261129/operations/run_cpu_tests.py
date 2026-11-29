"""Execute the complete isolated repair test suite without CUDA visibility."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

BASE=Path(__file__).resolve().parent
TASK=BASE/'repo/experiments/TASK011E'
env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',
         TEMP='D:/aaa/tmp/gamecam-vo',TMP='D:/aaa/tmp/gamecam-vo')
start=time.time()
p=subprocess.run([sys.executable,'-B','-m','unittest','discover','-p','test_*.py','-v'],
                 cwd=TASK,env=env,capture_output=True)
(BASE/'reports/CPU_REGRESSION.stdout.log').write_bytes(p.stdout)
(BASE/'reports/CPU_REGRESSION.stderr.log').write_bytes(p.stderr)
out=dict(status='PASS' if p.returncode==0 else 'FAIL',exit_code=p.returncode,
         seconds=time.time()-start,python=sys.executable,CUDA_VISIBLE_DEVICES='',
         full_suite=True,tail=p.stderr.decode(errors='replace')[-3500:])
(BASE/'reports/CPU_REGRESSION.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
sys.exit(p.returncode)
