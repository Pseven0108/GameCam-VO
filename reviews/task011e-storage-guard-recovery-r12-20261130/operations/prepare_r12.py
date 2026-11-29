"""Create an isolated I/O-only R12 and bind it to 139 sealed scientific jobs."""
from pathlib import Path
import csv, hashlib, json, shutil, sys, time, uuid

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R11_20261129'
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote, atomic, sha

def replace_exact(text,before,after):
 if before not in text:raise ValueError('Missing exact substitution: '+before)
 return text.replace(before,after)

def main():
 if (BASE/'repo').exists() or (BASE/'R12_PREPARATION.json').exists():raise FileExistsError('R12 preparation is one-shot')
 rows=[dict(path=p.relative_to(OLD/'repo').as_posix(),bytes=p.stat().st_size,sha256=sha(p))
       for p in sorted((OLD/'repo').rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
 shutil.copytree(OLD/'repo',BASE/'repo',ignore=shutil.ignore_patterns('__pycache__'))
 for row in rows:
  if sha(BASE/'repo'/row['path'])!=row['sha256']:raise ValueError(row['path'])
 for name in ('reports','targets','progress','deliveries','receiver'):(BASE/name).mkdir(exist_ok=True)
 receiver_rows=[]
 for p in sorted((OLD/'receiver').glob('*.py')):
  shutil.copy2(p,BASE/'receiver'/p.name);receiver_rows.append(dict(path=str(p),sha256=sha(p)))
 atomic(BASE/'R11_SOURCE_PRESERVATION.json',dict(files=rows,receiver_sources=receiver_rows))
 previous=json.loads((OLD/'R11_PREPARATION.json').read_text(encoding='utf-8'))
 plan=list(csv.DictReader((TASK/'configs/EXECUTION_ORDER.csv').open(encoding='utf-8')))
 key=plan[139]['job_key'];assert key=='s44_val_038_00448-00511_A0' and len(plan)==285
 code=r'''
import hashlib,json,pathlib,time,csv,subprocess,shutil
task=pathlib.Path(TASK);key=KEY
stop=json.loads((task/'BATCH_STOPPED.json').read_text());checkpoint=json.loads((task/'BATCH_CHECKPOINT.json').read_text())
assert stop['failed_job']==key and checkpoint['terminal']==140 and checkpoint['checkpoint_after_order']==140
terminal=task/'execution_ledger'/key/'TERMINAL.json';failure=json.loads(terminal.read_text())
assert failure['status']=='ENGINEERING_FAILURE'
assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
plan=list(csv.DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text());rows=registry['reused_jobs']
assert len(rows)==99
for job in plan[99:139]:
 ledger='execution_ledger/'+job['job_key'];p=task/ledger/'TERMINAL.json';value=json.loads(p.read_text())
 assert value['status'] in ('COMPLETE','INITIALIZATION_FAILED')
 if value['status']=='INITIALIZATION_FAILED':assert value['initialized'] is False
 rows.append(dict(job_key=job['job_key'],source_stage=str(task),ledger_relative=ledger,
  run_relative='runs/'+str(job['seed'])+'/'+job['window']+'/'+job['arm'],terminal=value,
  terminal_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),approved_terminal_status=value['status'],
  reuse_kind='SEALED_ALGORITHM_FAILURE' if value['status']=='INITIALIZATION_FAILED' else 'SEALED_COMPLETE'))
assert len(rows)==139 and sum(r['terminal']['status']=='COMPLETE' for r in rows)==134
partials=list((task/'fixed_state/snapshots').rglob('*.partial'));assert len(partials)==1
p=partials[0];h=hashlib.sha256()
with p.open('rb') as f:
 for chunk in iter(lambda:f.read(4*1024**2),b''):h.update(chunk)
print(json.dumps(dict(status='SEALED_R11_CONFIRMED',as_of_unix=time.time(),reused_jobs=rows,
 failure=failure,failure_sha256=hashlib.sha256(terminal.read_bytes()).hexdigest(),
 partial=dict(path=str(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns,sha256=h.hexdigest()),
 checkpoint=checkpoint,stop=stop,disk_free_bytes=shutil.disk_usage(task).free)))
'''.replace('pathlib.Path(TASK)','pathlib.Path('+repr(previous['remote_task'])+')').replace('key=KEY','key='+repr(key))
 sealed=json.loads(remote(code,timeout=120));atomic(BASE/'R11_SEALED_FAILURE_AND_PREFIX.json',sealed)
 registry=json.loads((TASK/'configs/RESUME_REGISTRY.json').read_text(encoding='utf-8'))
 registry['preserved_failures'].append(dict(source_task=previous['remote_task'],terminal_relative='execution_ledger/'+key+'/TERMINAL.json',
  job_key=key,terminal_sha256=sealed['failure_sha256'],stage='R11 compressed snapshot capacity guard stop',failed_partial=sealed['partial']))
 registry.update(reused_jobs=sealed['reused_jobs'],approved_reuse_prefix=139,reused_complete=134,reused_initialization_failed=5,
  next_failed_source_task=previous['remote_task'],next_failed_terminal_sha256=sealed['failure_sha256'],next_failed_job=key,
  r12_retry_limit_for_failed_job=1,successful_jobs_recomputed=0,algorithm_failures_recomputed=0)
 atomic(TASK/'configs/RESUME_REGISTRY.json',registry)
 attempt='R12_'+uuid.uuid4().hex
 root='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261130_'+attempt
 identity=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text(encoding='utf-8'))
 identity.update(attempt_id=attempt,snapshot_relative_root='fixed_state/snapshots/'+attempt,recovery_from=previous['attempt_id'],
  retry_target_job=key,retry_target_previous_attempt=previous['attempt_id']+'_'+key,retry_limit_for_target=1,
  shutdown_after_stage=False,additional_repair_attempts_authorized=1,repair_scope='COMPRESSED_WRITE_CAPACITY_OBSERVATION_AND_WAIT_ONLY',
  reused_successes=134,reused_initialization_failed=5,remaining_unique_jobs=146)
 atomic(TASK/'configs/ATTEMPT_IDENTITY.json',identity)
 for name in ('USER_AUTHORIZATION.txt','RETRY_AUTHORIZATION.txt'):
  p=TASK/'intake'/name
  p.write_text(p.read_text(encoding='utf-8')+'\n2026-11-30 user: 看一下实验进度，是否停止，若停止就修复继续运行。\n'
   'R12: one independent repaired attempt at frozen order140, reusing139 sealed outcomes (134 COMPLETE,5 INITIALIZATION_FAILED). '
   'Only compressed-write I/O capacity observation/wait changes; frozen pending order resumes serially. '
   'No successful or scientific-failed job is recalculated. No algorithm, CUDA extension, parameters, weights, inputs, seeds or evaluation changes. '
   '10GiB floor and512MiB output reserve retained. New engineering failure stops; no automatic experiment retry and no shutdown.\n',encoding='utf-8')
 protocol=json.loads((TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json').read_text(encoding='utf-8'))
 protocol.update(archive_recovery_attempt=attempt,continued_from_attempt=previous['attempt_id'],r12_single_retry_job=key,scientific_protocol_changed=False)
 atomic(TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json',protocol)
 auth=json.loads((TASK/'RUNTIME_AUTHORIZATION.json').read_text(encoding='utf-8'))
 auth.update(user_authorization_reference='2026-11-30 用户要求停止则修复继续，独立R12',attempt_id=attempt,
  r11_failed_terminal_sha256=sealed['failure_sha256'],approved_job_keys=[j['job_key'] for j in plan[139:]],
  automatic_retry=False,successful_jobs_recomputed=0,algorithm_failures_recomputed=0,shutdown=False)
 atomic(TASK/'RUNTIME_AUTHORIZATION.json',auth)
 archive=Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_'+attempt);archive.mkdir(exist_ok=False)
 atomic(archive/'ARCHIVE_IDENTITY.json',dict(attempt_id=attempt,remote=root,canonical_copy=True,history_preserved=True))
 prep=dict(status='PACKAGE_PREPARED',attempt_id=attempt,remote_root=root,remote_task=root+'/repo/experiments/TASK011E',
  previous_remote_root=previous['remote_root'],reused_terminal=139,reused_complete=134,reused_initialization_failed=5,
  retry_job=key,retry_count=1,remaining_unique_jobs=146,successful_jobs_recomputed=0,shutdown=False,local_archive=archive.as_posix())
 atomic(BASE/'R12_PREPARATION.json',prep)
 atomic(BASE/'targets/R12.json',dict(label='R12',receiver_id='r12-'+attempt[4:],attempt_id=attempt,remote_task=prep['remote_task'],local_archive=archive.as_posix()))
 source=(TASK/'r11_orchestrator.py').read_text(encoding='utf-8').replace('R11','R12').replace('r11','r12').replace('R10 failure','R11 failure')
 for before,after in [('plan[:99]','plan[:139]'),('!= 99','!= 139'),('first 99','first 139'),('all99','all139'),
  ('plan[99]','plan[139]'),('plan[99:]','plan[139:]'),('order 100','order 140'),('order == 100','order == 140'),
  ('reused_complete=94','reused_complete=134'),('new_attempts=186','new_attempts=146')]:source=replace_exact(source,before,after)
 (TASK/'r12_orchestrator.py').write_text(source,encoding='utf-8')
 p=TASK/'test_recovery_prefix.py';text=p.read_text(encoding='utf-8')
 text=replace_exact(text,"len(grant['approved_job_keys']),186","len(grant['approved_job_keys']),146")
 text=replace_exact(text,"reg['approved_reuse_prefix'],99","reg['approved_reuse_prefix'],139")
 p.write_text(text,encoding='utf-8')
 print(json.dumps(prep,indent=2))

if __name__=='__main__':main()
