"""Bind the user-authorized R9 repair to the sealed R8 failure and 79 successes."""
from pathlib import Path
import csv
import base64
import hashlib
import json
import sys
import uuid

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R8_20261129'
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    if (BASE/'R9_PREPARATION.json').exists():raise FileExistsError('R9 already prepared')
    previous=json.loads((OLD/'R8_PREPARATION.json').read_text(encoding='utf-8'))
    old_task=previous['remote_task']
    plan=list(csv.DictReader((TASK/'configs/EXECUTION_ORDER.csv').open(encoding='utf-8')))
    key=plan[79]['job_key'];assert len(plan)==285
    code=r'''
import base64,hashlib,json,pathlib
task=pathlib.Path(__TASK__);key=__KEY__
terminal=task/'execution_ledger'/key/'TERMINAL.json'
failure=json.loads(terminal.read_text())
stopped=json.loads((task/'BATCH_STOPPED.json').read_text())
check=json.loads((task/'BATCH_CHECKPOINT.json').read_text())
assert failure['job_key']==key and failure['status']=='ENGINEERING_FAILURE'
assert stopped['failed_job']==key and check['terminal']==80
run=task/'runs/43/val_039_00350-00413/A0'
paths=[terminal,task/'BATCH_STOPPED.json',task/'BATCH_CHECKPOINT.json',
 run/'CHILD_EXCEPTION.json',run/'GRAPHAGG_DIAGNOSTICS.jsonl',
 task/'execution_ledger'/key/'stderr.txt',task/'execution_ledger'/key/'stdout.txt']
files=[dict(path=p.relative_to(task).as_posix(),bytes=p.stat().st_size,
 sha256=hashlib.sha256(p.read_bytes()).hexdigest(),data_b64=base64.b64encode(p.read_bytes()).decode()) for p in paths]
print(json.dumps(dict(status='SEALED_R8_CONFIRMED',failure=failure,
 failure_sha256=hashlib.sha256(terminal.read_bytes()).hexdigest(),files=files)))
'''.replace('__TASK__',repr(old_task)).replace('__KEY__',repr(key))
    sealed=json.loads(remote(code,timeout=90).decode())
    atomic(BASE/'R8_SEALED_FAILURE_VERIFICATION.json',sealed)
    for row in sealed['files']:
        path=BASE/'evidence/R8'/row['path'];path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(base64.b64decode(row['data_b64']))
        assert sha(path)==row['sha256'],row['path']
    failure=sealed['failure'];failed_hash=sealed['failure_sha256']
    registry=json.loads((TASK/'configs/RESUME_REGISTRY.json').read_text(encoding='utf-8'))
    assert len(registry['reused_jobs'])==79
    registry['preserved_failures'].append(dict(source_task=old_task,
        terminal_relative='execution_ledger/'+key+'/TERMINAL.json',job_key=key,
        terminal_sha256=failed_hash,stage='R8 GraphAgg automatic output-size inference failure'))
    registry.update(next_failed_source_task=old_task,next_failed_terminal_sha256=failed_hash,
                    next_failed_job=key,r9_retry_limit_for_failed_job=1,successful_jobs_recomputed=0)
    atomic(TASK/'configs/RESUME_REGISTRY.json',registry)
    attempt='R9_'+uuid.uuid4().hex
    root='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_'+attempt
    identity=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text(encoding='utf-8'))
    identity.update(attempt_id=attempt,snapshot_relative_root='fixed_state/snapshots/'+attempt,
        recovery_from=previous['attempt_id'],retry_target_previous_attempt=previous['attempt_id']+'_'+key,
        additional_repair_attempts_authorized=1,retry_limit_for_target=1,shutdown_after_stage=False,
        explicit_scatter_output_dim_size_from_validated_CPU_inverse_map=True)
    atomic(TASK/'configs/ATTEMPT_IDENTITY.json',identity)
    for name in ('USER_AUTHORIZATION.txt','RETRY_AUTHORIZATION.txt'):
        path=TASK/'intake'/name
        path.write_text(path.read_text(encoding='utf-8')+
            '\n\n2026-11-29 R9 user instruction: 看一下实验进度，是否停止，若停止就修复继续运行。\n'
            'One independent repaired attempt at order 80, then the frozen pending order. '
            'Preserve all 79 completed results and R1-R8 failure evidence. Engineering repair '
            'only: pass the validated minimal GraphAgg output dim_size to the unchanged '
            'native scatter_mean. No tensor edits, index clipping, BA changes, extension '
            'rebuilds, parameter changes, weight changes or model substitutions. '
            'Stop the sequence on a new engineering failure; no automatic retry, skip '
            'or shutdown. Maintain the 10 GiB remote safety floor.\n',encoding='utf-8')
    protocol_path=TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json'
    protocol=json.loads(protocol_path.read_text(encoding='utf-8'))
    unchanged=[]
    mutable={'configs/IMPLEMENTATION_LOCK.json','configs/ATTEMPT_IDENTITY.json','configs/RESUME_REGISTRY.json'}
    for row in protocol['files']:
        if row['path'] not in mutable:
            assert sha(TASK/row['path'])==sha(OLD/'repo/experiments/TASK011E'/row['path']),row['path']
            unchanged.append(dict(path=row['path'],sha256=sha(TASK/row['path'])))
    atomic(BASE/'reports/SCIENTIFIC_PROTOCOL_PRESERVATION.json',dict(status='PASS',files=unchanged,
        changed_BA_math=False,changed_weights=False,changed_frozen_baseline=False,
        changed_cuda_extension=False,changed_execution_order=False))
    protocol.update(archive_recovery_attempt=attempt,continued_from_attempt=previous['attempt_id'],
                    r9_single_retry_job=key,scientific_protocol_changed=False)
    atomic(protocol_path,protocol)
    auth_path=TASK/'RUNTIME_AUTHORIZATION.json'
    auth=json.loads(auth_path.read_text(encoding='utf-8'))
    auth.update(user_authorization_reference='2026-11-29 用户明确指令：若停止就修复继续运行；独立R9',
        attempt_id=attempt,r8_failed_terminal_sha256=failed_hash,
        approved_job_keys=[row['job_key'] for row in plan[79:]],
        additional_retry_attempts=1,automatic_retry=False,successful_jobs_recomputed=0,shutdown=False)
    atomic(auth_path,auth)
    archive=Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_'+attempt)
    archive.mkdir(exist_ok=False)
    atomic(archive/'ARCHIVE_IDENTITY.json',dict(attempt_id=attempt,remote=root,
        canonical_copy=True,history_preserved=True))
    prep=dict(status='PACKAGE_PREPARED',attempt_id=attempt,remote_root=root,
        remote_task=root+'/repo/experiments/TASK011E',previous_remote_root=previous['remote_root'],
        reused_complete=79,retry_job=key,retry_count=1,remaining_unique_jobs=206,
        approved_job_keys=206,successful_jobs_recomputed=0,shutdown=False,local_archive=archive.as_posix())
    atomic(BASE/'R9_PREPARATION.json',prep)
    atomic(BASE/'targets/R9.json',dict(label='R9',receiver_id='r9-'+attempt[3:],attempt_id=attempt,
        remote_task=prep['remote_task'],local_archive=archive.as_posix()))
    print(json.dumps(prep,indent=2))

if __name__=='__main__':main()
