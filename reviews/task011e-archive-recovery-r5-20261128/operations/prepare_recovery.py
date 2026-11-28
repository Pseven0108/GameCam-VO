"""Build an isolated attempt from exact R4 source and 35 sealed success receipts."""
import ast,hashlib,io,json,pathlib,shutil,tarfile,uuid
from transport import BASE,R4,remote,sha,atomic
TASK=BASE/'repo/experiments/TASK011E'
def stage_original():
    if TASK.exists():raise FileExistsError(TASK)
    code=r'''import io,json,pathlib,tarfile,sys
task=pathlib.Path(TASK);data=io.BytesIO()
with tarfile.open(fileobj=data,mode='w:gz') as tar:
 for p in sorted(task.iterdir()):
  if p.is_file() and (p.suffix=='.py' or p.name in ('MODEL_WEIGHT_IDENTITY.json','RUNTIME_AUTHORIZATION.json')):tar.add(p,arcname=p.name,recursive=False)
 for n in ('configs','reports','intake','frozen_metrics'):
  for p in sorted((task/n).rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts:tar.add(p,arcname=p.relative_to(task).as_posix(),recursive=False)
sys.stdout.buffer.write(data.getvalue())
'''.replace('pathlib.Path(TASK)','pathlib.Path('+repr(R4)+')')
    payload=remote(code,timeout=90);(BASE/'R4_SOURCE_EXPORT.tar.gz').write_bytes(payload)
    TASK.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(payload),mode='r:gz') as tar:
        for m in tar.getmembers():
            p=TASK/m.name
            if not m.isfile() or not p.resolve().is_relative_to(TASK.resolve()):raise ValueError('Invalid source member')
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(tar.extractfile(m).read())
    (BASE/'r4_original_source').mkdir()
    for p in TASK.glob('*.py'):shutil.copyfile(p,BASE/'r4_original_source'/p.name)
    code=r'''import csv,hashlib,json,pathlib
task=pathlib.Path(TASK);rows=[]
jobs=list(csv.DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
for j in jobs[:35]:
 p=task/'execution_ledger'/j['job_key']/'TERMINAL.json';raw=p.read_bytes();v=json.loads(raw)
 assert v['status']=='COMPLETE' and v['job_key']==j['job_key']
 rows.append(dict(job_key=j['job_key'],source_stage=str(task),ledger_relative='execution_ledger/'+j['job_key'],run_relative='runs/'+j['seed']+'/'+j['window']+'/'+j['arm'],terminal_sha256=hashlib.sha256(raw).hexdigest(),terminal=v))
failed=task/'execution_ledger'/jobs[35]['job_key']/'TERMINAL.json';assert json.loads(failed.read_text())['status']=='ENGINEERING_FAILURE'
print(json.dumps(dict(reused_jobs=rows,failed_job=jobs[35]['job_key'],failed_terminal_sha256=hashlib.sha256(failed.read_bytes()).hexdigest(),prefix_order=35,source_task=str(task))))
'''.replace('pathlib.Path(TASK)','pathlib.Path('+repr(R4)+')')
    inventory=json.loads(remote(code));atomic(BASE/'R4_SEALED_SUCCESS_INVENTORY.json',inventory)
    return inventory

def main():
    if not TASK.exists():inventory=stage_original()
    else:
        if (BASE/'PREPARATION.json').exists():raise RuntimeError('Already sealed; no restaging')
        identity=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text(encoding='utf-8'))
        if not identity['attempt_id'].startswith('R4_'):raise RuntimeError('Do not mutate an advanced local attempt')
        for p in (BASE/'r4_original_source').glob('*.py'):
            if sha(p)!=sha(TASK/p.name):raise RuntimeError('Cannot resume a changed local source stage')
        inventory=json.loads((BASE/'R4_SEALED_SUCCESS_INVENTORY.json').read_text(encoding='utf-8'))
    registry=dict(inventory,stage='TASK011E_STORAGE_RESUME_R4',approved_reuse_prefix=35,reuse_only_verified_successes=True,automatic_retry=False)
    atomic(TASK/'configs/RESUME_REGISTRY.json',registry)
    identity=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text());old_id=identity['attempt_id'];new_id='R5_'+uuid.uuid4().hex
    identity.update(attempt_id=new_id,snapshot_relative_root='fixed_state/snapshots/'+new_id,recovery_from=old_id,failed_job=inventory['failed_job'],successful_jobs_recomputed=0,shutdown_after_stage=False)
    atomic(TASK/'configs/ATTEMPT_IDENTITY.json',identity)
    authorization='2026-11-28 Asia/Shanghai\nUser: ok帮我应修复归档接收链路，保留已完成结果，再为失败任务建立独立 Attempt 续跑，最好帮我把原生的可视化方案的TensorBoard开启\nScope: preserve35 successes and all failures; retry job36 in this unique R5 attempt, then remaining frozen285 order. No algorithm, CUDA, seeds, windows, resolution, buffer500, stride1 or10GiB safety-floor changes; no shutdown.\n'
    (TASK/'intake/ARCHIVE_RECOVERY_AUTHORIZATION.txt').write_text(authorization,encoding='utf-8')
    auth=(TASK/'authorization.py').read_text()
    marker="x.get('storage_resume_authorization_sha256')==sha(TASK/'intake/STORAGE_RESUME_AUTHORIZATION.txt'),"
    if auth.count(marker)!=1:raise RuntimeError('Authorization contract drift')
    auth=auth.replace(marker,marker+"\n        x.get('archive_recovery_authorization_sha256')==sha(TASK/'intake/ARCHIVE_RECOVERY_AUTHORIZATION.txt'),")
    (TASK/'authorization.py').write_text(auth)
    old=(TASK/'resume_support.py').read_text();start=old.index('def verify_reused_successes(');end=old.index('\ndef snapshot_root(',start)
    replacement='''def reuse_item(task,key):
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
    if registry['approved_reuse_prefix']!=35 or [r['job_key'] for r in registry['reused_jobs']]!=[j['job_key'] for j in plan[:35]]:raise ValueError('Reuse must be exact first35 frozen jobs')
    if registry['failed_job']!=plan[35]['job_key']:raise ValueError('Resume start changed')
    verified=[]
    for j in plan[:35]:
        v=verify_reused_job(task,j);verified.append(dict(job_key=j['job_key'],status=v['status'],recomputed=False,artifacts_verified=len(v['artifacts'])))
    source=Path(registry['source_task']);failed=source/'execution_ledger'/registry['failed_job']/'TERMINAL.json'
    if file_sha(failed)!=registry['failed_terminal_sha256']:raise ValueError('Original failure changed')
    p=task/'REUSED_SUCCESS_VERIFICATION.json'
    with p.open('x') as f:json.dump(dict(status='PASS',jobs=verified,when_unix=time.time(),successful_jobs_recomputed=0),f,indent=2)
    return verified

'''
    old=old[:start]+replacement+old[end:]
    old=old.replace("job['job_key']=='s43_val_038_00448-00511_A0'", "job['job_key']==json.loads((task/'configs/RESUME_REGISTRY.json').read_text())['failed_job']")
    (TASK/'resume_support.py').write_text(old)
    runner=(TASK/'run_end_to_end.py').read_text()
    marker="    attempt=out/'ATTEMPT.json';terminal=out/'TERMINAL.json'"
    runner=runner.replace(marker,"    if out.is_symlink():\n        from resume_support import verify_reused_job\n        return verify_reused_job(TASK,job)\n"+marker)
    marker="    require_approved_runtime(approval,'END_TO_END',job['job_key'])\n    existing=verify_terminal(job)\n    if existing:return existing"
    if runner.count(marker)!=1:raise RuntimeError('Run launch contract drift')
    runner=runner.replace(marker,"    existing=verify_terminal(job)\n    if existing:return existing\n    require_approved_runtime(approval,'END_TO_END',job['job_key'])")
    (TASK/'run_end_to_end.py').write_text(runner)
    # Scientific formulas and the native collector are byte-identical.
    protected=['native_driver.py','collect_snapshots.py','uniform_control.py','runtime.py','native_binding.py','process_launcher.py','spawn_supervisor.py','stream_snapshot_io.py','archive_store.py','archive_contract.py','frozen_metrics/offline_eval.py','configs/EXECUTION_ORDER.csv']
    checks=[]
    for n in protected:
        old_path=(BASE/'r4_original_source'/n) if '/' not in n else None
        if old_path is None:
            raw=remote('import pathlib,sys;sys.stdout.buffer.write(pathlib.Path('+repr(R4+'/'+n)+').read_bytes())')
            digest=hashlib.sha256(raw).hexdigest()
        else:digest=sha(old_path)
        if sha(TASK/n)!=digest:raise RuntimeError('Scientific or native IO change: '+n)
        checks.append(dict(path=n,sha256=digest,unchanged=True))
    lock=json.loads((TASK/'configs/IMPLEMENTATION_LOCK.json').read_text())
    lock['files']=[dict(path=r['path'],bytes=(TASK/r['path']).stat().st_size,sha256=sha(TASK/r['path'])) for r in lock['files']]
    atomic(TASK/'configs/IMPLEMENTATION_LOCK.json',lock)
    protocol=json.loads((TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json').read_text())
    for r in protocol['files']:r.update(bytes=(TASK/r['path']).stat().st_size,sha256=sha(TASK/r['path']))
    protocol['archive_recovery_attempt']=new_id;protocol['scientific_protocol_changed']=False
    atomic(TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json',protocol)
    grant=json.loads((TASK/'RUNTIME_AUTHORIZATION.json').read_text())
    prior={r['job_key'] for r in registry['reused_jobs']}
    grant.update(approved_job_keys=[k for k in grant['approved_job_keys'] if k not in prior],attempt_id=new_id,
        user_authorization_reference='2026-11-28 explicit archive recovery and independent failed-job continuation',
        archive_recovery_authorization_sha256=sha(TASK/'intake/ARCHIVE_RECOVERY_AUTHORIZATION.txt'),resume_registry_sha256=sha(TASK/'configs/RESUME_REGISTRY.json'),
        attempt_identity_sha256=sha(TASK/'configs/ATTEMPT_IDENTITY.json'),protocol_sha256=sha(TASK/'configs/FROZEN_EXPERIMENT_PROTOCOL.json'),successful_jobs_to_recompute=0)
    atomic(TASK/'RUNTIME_AUTHORIZATION.json',grant)
    for p in TASK.glob('*.py'):ast.parse(p.read_text())
    record=dict(attempt_id=new_id,remote_root='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261128_'+new_id,
        source_task=R4,reused_successes=35,remaining_new_jobs=250,first_job=registry['failed_job'],scientific_files=checks,shutdown=False,prepared_only=True)
    atomic(BASE/'PREPARATION.json',record)
    print(json.dumps(record,indent=2))
if __name__=='__main__':main()
