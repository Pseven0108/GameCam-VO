"""One explicit R5 model launch after archive, CPU, identity and GPU checks."""
import json,time
import psutil
from transport import BASE,R4,PYTHON,remote,atomic
def main():
    if (BASE/'SERVICE_START.json').exists():raise RuntimeError('R5 already launched; no automatic GPU retry')
    if json.loads((BASE/'RETAINED_ARCHIVE_INTEGRITY.json').read_text())['status']!='PASS':raise RuntimeError('Retained archive admission missing')
    own=json.loads((BASE/'R5_RECEIVER_START.json').read_text())
    if not psutil.pid_exists(own['pid']):raise RuntimeError('Local receiver absent')
    target=json.loads((BASE/'targets/R5.json').read_text());dep=json.loads((BASE/'DEPLOYMENT.json').read_text())
    code=r'''import csv,json,os,pathlib,shutil,subprocess,sys,time
root=pathlib.Path(ROOT);task=root/'repo/experiments/TASK011E';sys.path.insert(0,str(task))
assert not (root/'SERVICE_START.json').exists(),'Never relaunch an R5 model attempt'
assert json.loads((root/'CPU_TESTS.json').read_text())['status']=='PASS'
assert shutil.disk_usage(task).free>=10*1024**3+512*1024**2
hb=json.loads((task/'ARCHIVE_RECEIVER.json').read_text());assert hb['attempt_id']==ATTEMPT and time.time()-hb['when_unix']<30
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader,nounits'],text=True).strip()
assert '3090' in gpu and int(gpu.rsplit(',',1)[1].strip())>=23000
assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
assert shutil.disk_usage('/dev/shm').free>=8*1024**3
from authorization import require_approved_runtime
from native_binding import verify_upstream_source,verify_candidate_identity
plan=list(csv.DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
require_approved_runtime(task/'RUNTIME_AUTHORIZATION.json','END_TO_END',plan[35]['job_key'])
verify_upstream_source();verify_candidate_identity()
pre=dict(status='PASS',gpu=gpu,disk_free_bytes=shutil.disk_usage(task).free,shm_free_bytes=shutil.disk_usage('/dev/shm').free,first_job=plan[35]['job_key'],attempt_id=ATTEMPT,when_unix=time.time(),baseline_and_native_extension_unchanged=True,shutdown=False)
(root/'FINAL_PREFLIGHT.json').write_text(json.dumps(pre,indent=2)+'\n')
with (root/'SERVICE.log').open('xb') as log:
 p=subprocess.Popen([PY,'-B','-u',str(task/'batch_service.py'),'--approval',str(task/'RUNTIME_AUTHORIZATION.json')],cwd=task,
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
result=dict(status='STARTED_ONCE',pid=p.pid,root=str(root),when_unix=time.time(),first_job=plan[35]['job_key'],successful_jobs_to_recompute=0,shutdown=False)
with (root/'SERVICE_START.json').open('x') as f:json.dump(result,f,indent=2)
print(json.dumps(dict(start=result,preflight=pre)))
'''.replace('pathlib.Path(ROOT)','pathlib.Path('+repr(dep['root'])+')').replace('==ATTEMPT','=='+repr(target['attempt_id'])).replace('attempt_id=ATTEMPT','attempt_id='+repr(target['attempt_id'])).replace('[PY,','['+repr(PYTHON)+',')
    result=json.loads(remote(code,timeout=180));atomic(BASE/'SERVICE_START.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
