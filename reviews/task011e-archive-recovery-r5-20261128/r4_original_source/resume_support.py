"""Read-only R3 success admission and the first A0 storage gate."""
import json
from pathlib import Path,PurePosixPath
import time
from stream_snapshot_io import file_sha
from archive_contract import archive_lock,identity,verify_reference


def verify_reused_successes(task):
    task=Path(task);registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text())
    verified=[]
    for item in registry['reused_jobs']:
        source=Path(item['source_stage']);terminal=source/item['ledger_relative']/'TERMINAL.json'
        if file_sha(terminal)!=item['terminal_sha256']:raise ValueError('Sealed R3 terminal changed')
        result=json.loads(terminal.read_text())
        if result!=item['terminal'] or result['status']!='COMPLETE':raise ValueError('Reuse requires an exact complete R3 terminal')
        for name in ('run_relative','ledger_relative'):
            linked=task/item[name]
            if not linked.is_symlink() or linked.resolve()!=(source/item[name]).resolve():
                raise ValueError('Reused output must be a read-only reference to the exact historical folder')
        for row in result['artifacts']:
            part=PurePosixPath(row['path'])
            if part.is_absolute() or '..' in part.parts:raise ValueError('Unsafe reused artifact path')
            path=source/row['path']
            if not path.is_file() or path.stat().st_size!=row['bytes'] or file_sha(path)!=row['sha256']:
                raise ValueError('Sealed successful output changed')
        verified.append(dict(job_key=item['job_key'],source_stage=str(source),terminal_sha256=item['terminal_sha256'],
            artifacts_verified=len(result['artifacts']),recomputed=False,historical_outputs_modified=False))
    if len(verified)!=3 or {row['job_key'] for row in verified}!={
        's43_val_038_00448-00511_A4','s43_val_038_00448-00511_A7','s43_val_038_00448-00511_A5'}:
        raise ValueError('Unexpected success reuse set')
    output=task/'REUSED_SUCCESS_VERIFICATION.json'
    if output.exists():raise FileExistsError('Preserve previous reuse admission; do not relaunch')
    output.write_text(json.dumps(dict(status='PASS',jobs=verified,when_unix=time.time()),indent=2)+'\n')
    return verified


def snapshot_root(task,job):
    stage=identity(task)
    return Path(task)/stage['snapshot_relative_root']/str(job['seed'])/job['window']


def validate_A0_storage(task,job):
    task=Path(task);root=snapshot_root(task,job);index=root/'SNAPSHOT_INDEX.jsonl'
    if not index.is_file():raise ValueError('A0 complete trajectory lacks snapshot index')
    with archive_lock(task):
        rows=[json.loads(line) for line in index.read_text().splitlines() if line]
        if not rows or [row['call'] for row in rows]!=list(range(len(rows))):
            raise ValueError('A0 snapshots missing or not continuous')
        expected=identity(task)['attempt_id']+'_'+job['job_key']
        for row in rows:
            if not(row['attempt_id']==expected and row['full_restore_verified'] and row['RNG_unchanged']
                   and row['uncompressed_disk_file_created'] is False and len(row['original_30_input_hashes'])==30
                   and row['maximum_raw_buffer_bytes']<=4*1024**2):
                raise ValueError('A0 snapshot storage/restore contract mismatch')
            record=dict(row,path=(root/row['path']).relative_to(task).as_posix())
            verify_reference(task,record)
        if job['job_key']=='s43_val_038_00448-00511_A0' and not rows[0].get('original_device_restore_verified'):
            raise ValueError('First A0 lacks original-device restoration validation')
        if list(root.glob('*.partial')) or list(root.glob('*.pt')):raise ValueError('Uncommitted or uncompressed A0 snapshot')
        result=dict(status='PASS',job_key=job['job_key'],snapshots=len(rows),
            total_raw_serialized_bytes=sum(row['raw_bytes'] for row in rows),
            total_compressed_bytes=sum(row['bytes'] for row in rows),
            all_snapshots_restored_and_verified=True,all30_inputs_preserved=True,
            attempt_id=expected,when_unix=time.time(),native_BA_replayed=False)
        run=task/'runs'/str(job['seed'])/job['window']/job['arm']
        (run/'A0_STORAGE_VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n')
        if job['job_key']=='s43_val_038_00448-00511_A0':
            gate=task/'FIRST_A0_STORAGE_GPU_VALIDATION.json'
            with gate.open('x') as output:json.dump(result,output,indent=2);output.write('\n')
        return result
