"""Read-only R3 success admission and the first A0 storage gate."""
import json
from pathlib import Path,PurePosixPath
import time
from stream_snapshot_io import file_sha
from archive_contract import archive_lock,identity,verify_reference


def reuse_item(task,key):
    registry=json.loads((Path(task)/'configs/RESUME_REGISTRY.json').read_text())
    rows=[r for r in registry['reused_jobs'] if r['job_key']==key]
    if len(rows)!=1:raise ValueError('Unregistered historical success')
    return rows[0]

def verify_reused_job(task,job):
    task=Path(task);item=reuse_item(task,job['job_key']);source=Path(item['source_stage'])
    terminal=source/item['ledger_relative']/'TERMINAL.json'
    if file_sha(terminal)!=item['terminal_sha256']:raise ValueError('Historical terminal changed')
    value=json.loads(terminal.read_text())
    if value!=item['terminal'] or value['status']!='COMPLETE':raise ValueError('Reuse only sealed COMPLETE')
    if (value['job_key'],value['arm'],int(value['seed']))!=(job['job_key'],job['arm'],int(job['seed'])):raise ValueError('Reused job identity mismatch')
    for name in ('run_relative','ledger_relative'):
        linked=task/item[name]
        if not linked.is_symlink() or linked.resolve()!=(source/item[name]).resolve():raise ValueError('Historical reference changed')
    with archive_lock(source):
        for r in value['artifacts']:
            rel=PurePosixPath(r['path'])
            if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe historical path')
            p=source/r['path']
            if r.get('storage_kind')=='R4_VERIFIED_ARCHIVABLE':verify_reference(source,r)
            elif not p.is_file() or p.stat().st_size!=r['bytes'] or file_sha(p)!=r['sha256']:raise ValueError('Historical success artifact changed')
    return value

def verify_reused_successes(task):
    import csv
    task=Path(task);registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text())
    plan=list(csv.DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
    if registry['approved_reuse_prefix']!=50 or [r['job_key'] for r in registry['reused_jobs']]!=[j['job_key'] for j in plan[:50]]:raise ValueError('Reuse must be exact first50 frozen jobs')
    if registry['failed_job']!=plan[50]['job_key']:raise ValueError('Resume start changed')
    verified=[]
    for j in plan[:50]:
        v=verify_reused_job(task,j);verified.append(dict(job_key=j['job_key'],status=v['status'],recomputed=False,artifacts_verified=len(v['artifacts'])))
    source=Path(registry['source_task']);failed=source/'execution_ledger'/registry['failed_job']/'TERMINAL.json'
    if file_sha(failed)!=registry['failed_terminal_sha256']:raise ValueError('Original failure changed')
    p=task/'REUSED_SUCCESS_VERIFICATION.json'
    with p.open('x') as f:json.dump(dict(status='PASS',jobs=verified,when_unix=time.time(),successful_jobs_recomputed=0),f,indent=2)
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
        if job['job_key']==json.loads((task/'configs/RESUME_REGISTRY.json').read_text())['failed_job'] and not rows[0].get('original_device_restore_verified'):
            raise ValueError('First A0 lacks original-device restoration validation')
        if list(root.glob('*.partial')) or list(root.glob('*.pt')):raise ValueError('Uncommitted or uncompressed A0 snapshot')
        result=dict(status='PASS',job_key=job['job_key'],snapshots=len(rows),
            total_raw_serialized_bytes=sum(row['raw_bytes'] for row in rows),
            total_compressed_bytes=sum(row['bytes'] for row in rows),
            all_snapshots_restored_and_verified=True,all30_inputs_preserved=True,
            attempt_id=expected,when_unix=time.time(),native_BA_replayed=False)
        run=task/'runs'/str(job['seed'])/job['window']/job['arm']
        (run/'A0_STORAGE_VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n')
        if job['job_key']==json.loads((task/'configs/RESUME_REGISTRY.json').read_text())['failed_job']:
            gate=task/'FIRST_A0_STORAGE_GPU_VALIDATION.json'
            with gate.open('x') as output:json.dump(result,output,indent=2);output.write('\n')
        return result
