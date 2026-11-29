"""Bind an observer-only repair to the sealed R9 failure, without redoing successes."""
import base64
import csv
import hashlib
import json
from pathlib import Path
import sys
import uuid

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129'
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

if __name__=='__main__':
    if (BASE/'R10_PREPARATION.json').exists():raise FileExistsError('R10 already prepared')
    previous=json.loads((OLD/'R9_PREPARATION.json').read_text(encoding='utf-8'))
    plan=list(csv.DictReader((TASK/'configs/EXECUTION_ORDER.csv').open(encoding='utf-8')))
    assert len(plan)==285
    key=plan[79]['job_key'];old_task=previous['remote_task']
    code=r'''
import base64,hashlib,json,pathlib
task=pathlib.Path(TASK);key=KEY
terminal=task/'execution_ledger'/key/'TERMINAL.json'
failure=json.loads(terminal.read_text());stopped=json.loads((task/'BATCH_STOPPED.json').read_text())
check=json.loads((task/'BATCH_CHECKPOINT.json').read_text())
assert failure['job_key']==key and failure['status']=='ENGINEERING_FAILURE'
assert stopped['failed_job']==key and check['terminal']==80
run=task/'runs/43/val_039_00350-00413/A0'
paths=[terminal,task/'BATCH_STOPPED.json',task/'BATCH_CHECKPOINT.json',
 run/'CHILD_EXCEPTION.json',run/'GRAPHAGG_DIAGNOSTICS.jsonl',task/'execution_ledger'/key/'stderr.txt',task/'execution_ledger'/key/'stdout.txt']
files=[dict(path=p.relative_to(task).as_posix(),bytes=p.stat().st_size,
 sha256=hashlib.sha256(p.read_bytes()).hexdigest(),data_b64=base64.b64encode(p.read_bytes()).decode()) for p in paths]
partials=sorted((task/'fixed_state/snapshots').rglob('*.partial'))
assert len(partials)==1
p=partials[0];h=hashlib.sha256()
with p.open('rb') as f:
 for b in iter(lambda:f.read(4194304),b''):h.update(b)
print(json.dumps(dict(status='SEALED_R9_CONFIRMED',failure=failure,
 failure_sha256=hashlib.sha256(terminal.read_bytes()).hexdigest(),files=files,
 partial=dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest()))))
'''.replace('TASK',repr(old_task)).replace('KEY',repr(key))
    sealed=json.loads(remote(code,timeout=90))
    diagnosis=json.loads((BASE/'evidence/R9_FAILED_SNAPSHOT_MANIFEST_DIAGNOSIS.json').read_text(encoding='utf-8'))
    assert sealed['partial']['sha256']==diagnosis['sha256']
    atomic(BASE/'R9_SEALED_FAILURE_VERIFICATION.json',sealed)
    for row in sealed['files']:
        p=BASE/'evidence/R9'/row['path'];p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(base64.b64decode(row['data_b64']));assert sha(p)==row['sha256']
    registry=json.loads((TASK/'configs/RESUME_REGISTRY.json').read_text(encoding='utf-8'))
    assert len(registry['reused_jobs'])==79
    registry['preserved_failures'].append(dict(source_task=old_task,
        terminal_relative='execution_ledger/'+key+'/TERMINAL.json',job_key=key,
        terminal_sha256=sealed['failure_sha256'],stage='R9 observer-only A5 full-storage digest mismatch',
        failed_partial=sealed['partial']))
    registry.update(next_failed_source_task=old_task,next_failed_terminal_sha256=sealed['failure_sha256'],
        next_failed_job=key,r10_retry_limit_for_failed_job=1,successful_jobs_recomputed=0)
    atomic(TASK/'configs/RESUME_REGISTRY.json',registry)
    attempt='R10_'+uuid.uuid4().hex
    root='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_'+attempt
    identity=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text(encoding='utf-8'))
    identity.update(attempt_id=attempt,snapshot_relative_root='fixed_state/snapshots/'+attempt,
        recovery_from=previous['attempt_id'],retry_target_previous_attempt=previous['attempt_id']+'_'+key,
        additional_repair_attempts_authorized=1,retry_limit_for_target=1,shutdown_after_stage=False,
        observer_auxiliary_storage='CPU_SOURCE_COPY_ZERO_INACTIVE_V1',
        original_30_native_arguments_unchanged=True,full_storage_integrity_checks_unchanged=True)
    atomic(TASK/'configs/ATTEMPT_IDENTITY.json',identity)
    for name in ('USER_AUTHORIZATION.txt','RETRY_AUTHORIZATION.txt'):
        p=TASK/'intake'/name
        p.write_text(p.read_text(encoding='utf-8')+
            '\n\n2026-11-29 user: 看一下实验进度，是否停止，若停止就修复继续运行。\n'
            'R10: one isolated observer-only repaired attempt at frozen order80; then frozen pending order. '
            'Keep all79 successes and all prior failures. Assemble archive-only A5/A7/validity full-slot '
            'buffers on CPU from identical selected native values; do not change any of30 native BA inputs. '
            'No changes to math, CUDA extensions, source baseline, arms, seeds, schedule or weights. '
            'Keep full-storage/layout/alias/RNG checks and10GiB storage floor. '
            'Stop on a new engineering failure; no automatic retry, skip or shutdown.\n',encoding='utf-8')
    protocol=json.loads((TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json').read_text(encoding='utf-8'))
    mutable={'configs/IMPLEMENTATION_LOCK.json','configs/ATTEMPT_IDENTITY.json','configs/RESUME_REGISTRY.json'}
    protected=[]
    for row in protocol['files']:
        if row['path'] not in mutable:
            assert sha(TASK/row['path'])==sha(OLD/'repo/experiments/TASK011E'/row['path']),row['path']
            protected.append(dict(path=row['path'],sha256=sha(TASK/row['path'])))
    atomic(BASE/'reports/SCIENTIFIC_PROTOCOL_PRESERVATION.json',dict(status='PASS',files=protected,
        changed_BA_math=False,changed_weights=False,changed_frozen_baseline=False,
        changed_cuda_extension=False,changed_execution_order=False))
    protocol.update(archive_recovery_attempt=attempt,continued_from_attempt=previous['attempt_id'],
        r10_single_retry_job=key,scientific_protocol_changed=False)
    atomic(TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json',protocol)
    auth=json.loads((TASK/'RUNTIME_AUTHORIZATION.json').read_text(encoding='utf-8'))
    auth.update(user_authorization_reference='2026-11-29 用户要求停止则修复继续，独立R10',
        attempt_id=attempt,r9_failed_terminal_sha256=sealed['failure_sha256'],
        approved_job_keys=[row['job_key'] for row in plan[79:]],additional_retry_attempts=1,
        automatic_retry=False,successful_jobs_recomputed=0,shutdown=False)
    atomic(TASK/'RUNTIME_AUTHORIZATION.json',auth)
    archive=Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_'+attempt)
    archive.mkdir(exist_ok=False)
    atomic(archive/'ARCHIVE_IDENTITY.json',dict(attempt_id=attempt,remote=root,canonical_copy=True,history_preserved=True))
    prep=dict(status='PACKAGE_PREPARED',attempt_id=attempt,remote_root=root,
        remote_task=root+'/repo/experiments/TASK011E',previous_remote_root=previous['remote_root'],
        reused_complete=79,retry_job=key,retry_count=1,remaining_unique_jobs=206,
        approved_job_keys=206,successful_jobs_recomputed=0,shutdown=False,local_archive=archive.as_posix())
    atomic(BASE/'R10_PREPARATION.json',prep)
    atomic(BASE/'targets/R10.json',dict(label='R10',receiver_id='r10-'+attempt[4:],attempt_id=attempt,
        remote_task=prep['remote_task'],local_archive=archive.as_posix()))
    print(json.dumps(prep,indent=2))
