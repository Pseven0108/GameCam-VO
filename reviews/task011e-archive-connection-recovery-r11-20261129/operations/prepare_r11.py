"""Bind R11 to the exact R10 failure and 99 sealed scientific outcomes."""
import csv
import hashlib
import json
from pathlib import Path
import sys
import uuid

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R10_20261129'
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic,sha

def main():
    if (BASE/'R11_PREPARATION.json').exists():raise FileExistsError('Never prepare R11 twice')
    previous=json.loads((OLD/'R10_PREPARATION.json').read_text(encoding='utf-8'))
    plan=list(csv.DictReader((TASK/'configs/EXECUTION_ORDER.csv').open(encoding='utf-8')))
    key=plan[99]['job_key'];assert key=='s44_val_026_00277-00340_A0' and len(plan)==285
    code=r'''
import hashlib,json,pathlib,time
task=pathlib.Path(__TASK__);key=__KEY__
stop=json.loads((task/'BATCH_STOPPED.json').read_text());checkpoint=json.loads((task/'BATCH_CHECKPOINT.json').read_text())
assert stop['failed_job']==key and checkpoint['terminal']==100 and checkpoint['checkpoint_after_order']==100
terminal=task/'execution_ledger'/key/'TERMINAL.json';failure=json.loads(terminal.read_text())
assert failure['status']=='ENGINEERING_FAILURE'
plan=list(__import__('csv').DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text());rows=registry['reused_jobs']
assert len(rows)==79
for job in plan[79:99]:
 ledger='execution_ledger/'+job['job_key'];p=task/ledger/'TERMINAL.json';value=json.loads(p.read_text())
 assert value['status'] in ('COMPLETE','INITIALIZATION_FAILED')
 if value['status']=='INITIALIZATION_FAILED':assert value['initialized'] is False
 rows.append(dict(job_key=job['job_key'],source_stage=str(task),ledger_relative=ledger,
  run_relative='runs/'+str(job['seed'])+'/'+job['window']+'/'+job['arm'],terminal=value,
  terminal_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),approved_terminal_status=value['status'],
  reuse_kind='SEALED_ALGORITHM_FAILURE' if value['status']=='INITIALIZATION_FAILED' else 'SEALED_COMPLETE'))
assert len(rows)==99 and sum(r['terminal']['status']=='COMPLETE' for r in rows)==94
partials=list((task/'fixed_state/snapshots').rglob('*.partial'));assert len(partials)==1
p=partials[0];h=hashlib.sha256()
with p.open('rb') as f:
 for chunk in iter(lambda:f.read(4*1024**2),b''):h.update(chunk)
print(json.dumps(dict(status='SEALED_R10_CONFIRMED',as_of_unix=time.time(),reused_jobs=rows,
 failure=failure,failure_sha256=hashlib.sha256(terminal.read_bytes()).hexdigest(),
 partial=dict(path=str(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns,sha256=h.hexdigest()),
 checkpoint=checkpoint,stop=stop)))
'''.replace('__TASK__',repr(previous['remote_task'])).replace('__KEY__',repr(key))
    sealed=json.loads(remote(code,timeout=120));atomic(BASE/'R10_SEALED_FAILURE_AND_PREFIX.json',sealed)
    registry=json.loads((TASK/'configs/RESUME_REGISTRY.json').read_text(encoding='utf-8'))
    registry['preserved_failures'].append(dict(source_task=previous['remote_task'],
        terminal_relative='execution_ledger/'+key+'/TERMINAL.json',job_key=key,
        terminal_sha256=sealed['failure_sha256'],stage='R10 archive inspection SSH disconnect; safe writer stop',failed_partial=sealed['partial']))
    registry.update(reused_jobs=sealed['reused_jobs'],approved_reuse_prefix=99,
        reused_complete=94,reused_initialization_failed=5,next_failed_source_task=previous['remote_task'],
        next_failed_terminal_sha256=sealed['failure_sha256'],next_failed_job=key,
        r11_retry_limit_for_failed_job=1,successful_jobs_recomputed=0,algorithm_failures_recomputed=0)
    atomic(TASK/'configs/RESUME_REGISTRY.json',registry)
    attempt='R11_'+uuid.uuid4().hex
    root='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_'+attempt
    identity=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text(encoding='utf-8'))
    identity.update(attempt_id=attempt,snapshot_relative_root='fixed_state/snapshots/'+attempt,
        recovery_from=previous['attempt_id'],retry_target_job=key,
        retry_target_previous_attempt=previous['attempt_id']+'_'+key,retry_limit_for_target=1,
        shutdown_after_stage=False,additional_repair_attempts_authorized=1,
        repair_scope='LOCAL_ARCHIVE_INSPECTION_BOUNDED_RECONNECT_ONLY')
    atomic(TASK/'configs/ATTEMPT_IDENTITY.json',identity)
    for name in ('USER_AUTHORIZATION.txt','RETRY_AUTHORIZATION.txt'):
        path=TASK/'intake'/name
        path.write_text(path.read_text(encoding='utf-8')+
            '\n2026-11-29 user: 看一下实验进度，是否停止，若停止就修复继续运行。\n'
            'R11: one isolated repaired attempt at frozen order100 after archive-only SSH failure; '
            'reuse exactly99 resolved jobs (94 COMPLETE,5 INITIALIZATION_FAILED), then frozen pending order. '
            'No successful or algorithm-failed job is recalculated. Only bounded local read-only archive '
            'inspection reconnects; strict host-key pin and integrity checks remain. '
            'No BA, CUDA, weights, input, arm parameters, seeds, resolution, schedule or evaluation changes. '
            '10GiB safety floor and512MiB snapshot headroom retained. New engineering failure stops; '
            'no automatic experiment retry or shutdown.\n',encoding='utf-8')
    protocol=json.loads((TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json').read_text(encoding='utf-8'))
    protocol.update(archive_recovery_attempt=attempt,continued_from_attempt=previous['attempt_id'],
        r11_single_retry_job=key,scientific_protocol_changed=False)
    atomic(TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json',protocol)
    auth=json.loads((TASK/'RUNTIME_AUTHORIZATION.json').read_text(encoding='utf-8'))
    auth.update(user_authorization_reference='2026-11-29 用户要求停止则修复继续，独立R11',
        attempt_id=attempt,r10_failed_terminal_sha256=sealed['failure_sha256'],
        approved_job_keys=[r['job_key'] for r in plan[99:]],automatic_retry=False,
        successful_jobs_recomputed=0,algorithm_failures_recomputed=0,shutdown=False)
    atomic(TASK/'RUNTIME_AUTHORIZATION.json',auth)
    archive=Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_'+attempt);archive.mkdir(exist_ok=False)
    atomic(archive/'ARCHIVE_IDENTITY.json',dict(attempt_id=attempt,remote=root,canonical_copy=True,history_preserved=True))
    prep=dict(status='PACKAGE_PREPARED',attempt_id=attempt,remote_root=root,remote_task=root+'/repo/experiments/TASK011E',
        previous_remote_root=previous['remote_root'],reused_terminal=99,reused_complete=94,
        reused_initialization_failed=5,retry_job=key,retry_count=1,remaining_unique_jobs=186,
        successful_jobs_recomputed=0,shutdown=False,local_archive=archive.as_posix())
    atomic(BASE/'R11_PREPARATION.json',prep)
    atomic(BASE/'targets/R11.json',dict(label='R11',receiver_id='r11-'+attempt[4:],attempt_id=attempt,
        remote_task=prep['remote_task'],local_archive=archive.as_posix()))
    # Retain the original serial launch logic, changing only the sealed prefix and labels.
    source=(TASK/'r10_orchestrator.py').read_text(encoding='utf-8')
    source=source.replace('R10','R11').replace('r10','r11')
    source=source.replace('plan[:79]','plan[:99]').replace('!= 79','!= 99').replace('first 79','first 99')
    source=source.replace('all 79 prior successful terminals','all99 sealed terminals')
    source=source.replace('plan[79]','plan[99]').replace('plan[79:]','plan[99:]')
    source=source.replace('order 80','order 100').replace('order == 80','order == 100')
    source=source.replace('reused_complete=79, new_attempts=206','reused_complete=94, reused_algorithm_failures=5, new_attempts=186')
    (TASK/'r11_orchestrator.py').write_text(source,encoding='utf-8')
    print(json.dumps(prep,indent=2))

if __name__=='__main__':main()
