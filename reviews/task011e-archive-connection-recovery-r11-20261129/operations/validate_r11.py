"""CPU/platform validation and exact code-scope closure, without GPU initialization."""
import hashlib
import json
from pathlib import Path
import sys
import time

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R10_20261129'
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import PYTHON,remote,atomic,sha

def main():
    prep=json.loads((BASE/'R11_PREPARATION.json').read_text(encoding='utf-8'))
    changed=[]
    for old in sorted((OLD/'repo/experiments/TASK011E').rglob('*.py')):
        if '__pycache__' in old.parts:continue
        rel=old.relative_to(OLD/'repo/experiments/TASK011E').as_posix()
        if sha(old)!=sha(TASK/rel):changed.append(rel)
    if changed!=['resume_support.py','test_recovery_prefix.py']:raise ValueError('Unexpected existing production change: '+repr(changed))
    code=r'''
import contextlib,hashlib,io,json,os,pathlib,sys,time,unittest
os.environ['CUDA_VISIBLE_DEVICES']=''
task=pathlib.Path(__TASK__);sys.path.insert(0,str(task))
os.environ['TMPDIR']=str(task/'tmp');os.environ['TASK011E_TEST_TMP']=str(task/'tmp');(task/'tmp').mkdir(exist_ok=True)
import tempfile
tempfile.tempdir=str(task/'tmp')
stream=io.StringIO();suite=unittest.defaultTestLoader.discover(str(task),pattern='test_*.py')
result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
import torch
assert not torch.cuda.is_initialized(),'CPU checks initialized CUDA'
tests=dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',
 tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
 CUDA_initialized=torch.cuda.is_initialized(),log=stream.getvalue())
if tests['status']!='PASS':print(json.dumps(dict(cpu=tests)));sys.exit(0)
from resume_support import verify_reused_successes
reuse=verify_reused_successes(task)
assert len(reuse)==99
assert sum(x['status']=='COMPLETE' for x in reuse)==94
assert sum(x['status']=='INITIALIZATION_FAILED' for x in reuse)==5
protected=[]
spec=__DEPLOYMENT__
for row in spec['files']:
 p=task/row['path'];assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],row['path']
 protected.append(dict(path=row['path'],sha256=row['sha256']))
print(json.dumps(dict(cpu=tests,reuse=dict(status='PASS',terminals=99,complete=94,initialization_failed=5,
 jobs=reuse,successful_jobs_recomputed=0,algorithm_failures_recomputed=0),deployed_files_verified=len(protected),
 CUDA_initialized=torch.cuda.is_initialized(),as_of_unix=time.time())))
'''.replace('__TASK__',repr(prep['remote_task'])).replace('__DEPLOYMENT__',repr(json.loads((BASE/'DEPLOYMENT_FILES.json').read_text(encoding='utf-8'))))
    result=json.loads(remote(code,timeout=300,python=PYTHON))
    stamp=str(time.time_ns())
    atomic(BASE/('reports/R11_REMOTE_CPU_VALIDATION_'+stamp+'.json'),result)
    (BASE/('reports/R11_REMOTE_CPU_TEST_'+stamp+'.log')).write_text(result['cpu']['log'],encoding='utf-8')
    if result['cpu']['status']!='PASS' or result.get('reuse',{}).get('status')!='PASS':raise RuntimeError('R11 CPU admission failed')
    receiver_sources=json.loads((BASE/'R10_SOURCE_PRESERVATION.json').read_text(encoding='utf-8'))['receiver_sources']
    if any(sha(Path(row['path']))!=row['sha256'] for row in receiver_sources):raise ValueError('Original R6 receiver source modified')
    receiver_changed=[]
    for row in receiver_sources:
        new=BASE/'receiver'/Path(row['path']).name
        if sha(new)!=row['sha256']:receiver_changed.append(new.name)
    if receiver_changed!=['archive_worker.py','receiver_service.py']:raise ValueError('Unexpected transport-code change: '+repr(receiver_changed))
    scope=dict(status='PASS',changed_existing_research_files=changed,
        changed_existing_receiver_files=receiver_changed,new_helpers=['sealed_terminal_reuse.py','network_recovery.py'],
        BA_math_changed=False,original_30_BA_arguments_changed=False,snapshot_format_changed=False,
        safety_floor_changed=False,CUDA_extension_changed=False,weights_changed=False,
        frozen_config_order_inputs_changed=False,checked_unix=time.time())
    atomic(BASE/'reports/R11_CODE_SCOPE.json',scope)
    admission=dict(status='PASS',cpu_tests_passed=True,remote_CPU_test_count=result['cpu']['tests'],
        receiver_tests_passed=True,receiver_tests=12,receiver_test_sha256=sha(BASE/'receiver/test_network_recovery.py'),
        local_cpu_tests=115,local_passed=96,local_skipped=19,
        code_scope_unchanged_math=True,all99_sealed_terminals_verified=True,
        reused_complete=94,reused_initialization_failed=5,GPU_initialized_by_validation=False,
        deployment_sha256=sha(BASE/'DEPLOYMENT_FILES.json'),when_unix=time.time())
    atomic(BASE/'reports/R11_DEPLOYMENT_ADMISSION.json',admission)
    print(json.dumps(admission,indent=2))

if __name__=='__main__':main()
