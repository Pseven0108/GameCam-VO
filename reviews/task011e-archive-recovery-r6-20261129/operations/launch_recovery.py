"""Single authorized R6 launch after CPU, archive, identity and capacity checks."""
import json
import time

import psutil

from transport import BASE, PYTHON, atomic, remote


def main():
    if (BASE / 'SERVICE_START.json').exists():
        raise RuntimeError('R6 was already started; no automatic GPU retry')
    for name in ['RETAINED_ARCHIVE_INTEGRITY.json', 'SERVER_CPU_TESTS.json', 'LOCAL_CPU_TESTS.json']:
        if json.loads((BASE / name).read_text())['status'] != 'PASS':
            raise RuntimeError('Admission missing: ' + name)
    r = json.loads((BASE / 'R6_RECEIVER_START.json').read_text())
    process = psutil.Process(r['pid'])
    if 'receiver_service.py' not in ' '.join(process.cmdline()):
        raise RuntimeError('Receiver process identity changed')
    prep = json.loads((BASE / 'PREPARATION.json').read_text())
    code = r'''
import csv,json,os,pathlib,shutil,subprocess,sys,time
prep=__PREP__;root=pathlib.Path(prep['remote_root']);task=root/'repo/experiments/TASK011E';sys.path.insert(0,str(task))
assert not (root/'SERVICE_START.json').exists(),'No automatic model restart'
assert json.loads((root/'CPU_TESTS.json').read_text())['status']=='PASS'
assert shutil.disk_usage(task).free>=10*1024**3+512*1024**2
hb=json.loads((task/'ARCHIVE_RECEIVER.json').read_text());assert hb['attempt_id']==prep['attempt_id'] and time.time()-hb['when_unix']<30
assert hb['archive_progress']['version']==1
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader,nounits'],text=True).strip()
assert '3090' in gpu and int(gpu.rsplit(',',1)[1].strip())>=23000
assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
assert shutil.disk_usage('/dev/shm').free>=8*1024**3
from authorization import require_approved_runtime
from native_binding import verify_upstream_source,verify_candidate_identity
from resume_support import verify_reused_job
plan=list(csv.DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
assert plan[50]['job_key']==prep['first_job']
require_approved_runtime(task/'RUNTIME_AUTHORIZATION.json','END_TO_END',prep['first_job'])
verify_upstream_source();verify_candidate_identity()
for j in plan[:50]:verify_reused_job(task,j)
pre=dict(status='PASS',gpu=gpu,disk_free_bytes=shutil.disk_usage(task).free,shm_free_bytes=shutil.disk_usage('/dev/shm').free,
 first_job=prep['first_job'],attempt_id=prep['attempt_id'],reused_successes=50,when_unix=time.time(),
 baseline_and_native_extension_unchanged=True,all_original_50_successes_verified=True,shutdown=False)
(root/'FINAL_PREFLIGHT.json').write_text(json.dumps(pre,indent=2)+'\n')
with (root/'SERVICE.log').open('xb') as log:
 p=subprocess.Popen([__PYTHON__,'-B','-u',str(task/'batch_service.py'),'--approval',str(task/'RUNTIME_AUTHORIZATION.json')],
  cwd=task,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
result=dict(status='STARTED_ONCE',pid=p.pid,root=str(root),when_unix=time.time(),first_job=prep['first_job'],successful_jobs_to_recompute=0,shutdown=False)
with (root/'SERVICE_START.json').open('x') as f:json.dump(result,f,indent=2)
print(json.dumps(dict(start=result,preflight=pre)))
'''.replace('__PREP__', repr(prep)).replace('__PYTHON__', repr(PYTHON))
    result = json.loads(remote(code, timeout=180))
    atomic(BASE / 'SERVICE_START.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
