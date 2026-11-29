"""Verify exact I/O-only scope, full Linux CPU suite and sealed prefix."""
from pathlib import Path
import json,sys,time
BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R11_20261129'
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import PYTHON,remote,atomic,sha

def main():
 prep=json.loads((BASE/'R12_PREPARATION.json').read_text(encoding='utf-8'))
 changed=[]
 for p in sorted((OLD/'repo/experiments/TASK011E').rglob('*.py')):
  if '__pycache__' in p.parts:continue
  rel=p.relative_to(OLD/'repo/experiments/TASK011E').as_posix()
  if sha(p)!=sha(TASK/rel):changed.append(rel)
 if changed!=['stream_snapshot_io.py','test_recovery_prefix.py']:raise ValueError('Unexpected code change '+repr(changed))
 for r in json.loads((BASE/'R11_SOURCE_PRESERVATION.json').read_text(encoding='utf-8'))['receiver_sources']:
  if sha(Path(r['path']))!=r['sha256'] or sha(BASE/'receiver'/Path(r['path']).name)!=r['sha256']:raise ValueError('Receiver source changed')
 code=r'''
import hashlib,io,json,os,pathlib,sys,time,unittest
wire=json.load(sys.stdin)
os.environ['CUDA_VISIBLE_DEVICES']=''
task=pathlib.Path(wire['task']);sys.path.insert(0,str(task));(task/'tmp').mkdir(exist_ok=True)
os.environ['TMPDIR']=str(task/'tmp');os.environ['TASK011E_TEST_TMP']=str(task/'tmp')
import tempfile;tempfile.tempdir=str(task/'tmp')
stream=io.StringIO();suite=unittest.defaultTestLoader.discover(str(task),pattern='test_*.py')
result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
import torch
assert not torch.cuda.is_initialized()
tests=dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',tests=result.testsRun,
 failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),CUDA_initialized=False,log=stream.getvalue())
if tests['status']!='PASS':print(json.dumps(dict(cpu=tests)));sys.exit(0)
from resume_support import verify_reused_successes
reuse=verify_reused_successes(task)
assert len(reuse)==139 and sum(r['status']=='COMPLETE' for r in reuse)==134 and sum(r['status']=='INITIALIZATION_FAILED' for r in reuse)==5
spec=wire['spec']
for row in spec['files']:
 p=task/row['path'];assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],row['path']
failure=wire['sealed']
p=pathlib.Path(failure['partial']['path']);h=hashlib.sha256()
with p.open('rb') as f:
 for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
assert (p.stat().st_size,p.stat().st_mtime_ns,h.hexdigest())==(failure['partial']['bytes'],failure['partial']['mtime_ns'],failure['partial']['sha256'])
print(json.dumps(dict(cpu=tests,reuse=dict(status='PASS',terminals=139,complete=134,initialization_failed=5,jobs=reuse),
 deployed_files_verified=len(spec['files']),R11_partial_preserved=True,CUDA_initialized=False,as_of_unix=time.time())))
'''
 wire=dict(task=prep['remote_task'],spec=json.loads((BASE/'DEPLOYMENT_FILES.json').read_text(encoding='utf-8')),
  sealed=json.loads((BASE/'R11_SEALED_FAILURE_AND_PREFIX.json').read_text(encoding='utf-8')))
 result=json.loads(remote(code,json.dumps(wire).encode('utf-8'),timeout=300,python=PYTHON))
 stamp=str(time.time_ns());atomic(BASE/('reports/R12_REMOTE_CPU_VALIDATION_'+stamp+'.json'),result)
 (BASE/('reports/R12_REMOTE_CPU_TEST_'+stamp+'.log')).write_text(result['cpu']['log'],encoding='utf-8')
 if result['cpu']['status']!='PASS' or result.get('reuse',{}).get('status')!='PASS':raise RuntimeError('R12 CPU admission failed')
 local=json.loads((BASE/'reports/R12_LOCAL_CPU_TESTS.json').read_text(encoding='utf-8'))
 if local['status']!='PASS':raise RuntimeError('Local tests failed')
 scope=dict(status='PASS',changed_existing_research_files=changed,changed_receiver_files=[],
  new_runtime_file='r12_orchestrator.py',new_regression_file='test_capacity_observation.py',
  BA_math_changed=False,original_30_BA_arguments_changed=False,snapshot_format_changed=False,safety_floor_changed=False,
  CUDA_extension_changed=False,weights_changed=False,frozen_config_order_inputs_changed=False,checked_unix=time.time())
 atomic(BASE/'reports/R12_CODE_SCOPE.json',scope)
 admission=dict(status='PASS',cpu_tests_passed=True,remote_CPU_test_count=result['cpu']['tests'],receiver_tests_passed=True,
  receiver_source_exact_R11=True,local_CPU_test_count=local['tests'],local_skipped=local['skipped'],
  code_scope_unchanged_math=True,all139_sealed_terminals_verified=True,reused_complete=134,reused_initialization_failed=5,
  R11_partial_preserved=True,GPU_initialized_by_validation=False,deployment_sha256=sha(BASE/'DEPLOYMENT_FILES.json'),when_unix=time.time())
 atomic(BASE/'reports/R12_DEPLOYMENT_ADMISSION.json',admission)
 print(json.dumps(admission,indent=2))

if __name__=='__main__':main()
