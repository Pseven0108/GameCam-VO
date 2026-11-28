"""Small read-only progress snapshots; never reads full tensor snapshots."""
import datetime,json,time
from transport import BASE,remote,atomic
from remote_control import REMOTE,REMOTE_TASK
CODE=r'''import collections,json,pathlib,shutil,subprocess,time
root=pathlib.Path(ROOT);task=pathlib.Path(TASK)
result=dict(when_unix=time.time(),disk_free_bytes=shutil.disk_usage(task).free,reused_successes=35,current_attempt='R5')
for name in ('BATCH_STOPPED.json','BATCH_TERMINAL.json','BATCH_CHECKPOINT.json','CACHE_REUSE_RECEIPT.json','CANARY_ENGINEERING_HEALTH.json','FIRST_A0_STORAGE_GPU_VALIDATION.json','REUSED_SUCCESS_VERIFICATION.json','ARCHIVE_RECEIVER.json'):
 p=task/name
 if p.exists():result[name]=json.loads(p.read_text())
rows=[];attempts=[]
for folder in (task/'execution_ledger').iterdir():
 a=folder/'ATTEMPT.json';t=folder/'TERMINAL.json'
 if a.is_file():attempts.append((a.stat().st_mtime,a))
 if t.is_file():
  value=json.loads(t.read_text());rows.append(dict(job_key=value['job_key'],status=value['status']))
result.update(unique_jobs_entered=len(attempts),terminal=len(rows),complete=sum(r['status']=='COMPLETE' for r in rows),engineering_failed=sum(r['status']=='ENGINEERING_FAILURE' for r in rows),initialization_failed=sum(r['status']=='INITIALIZATION_FAILED' for r in rows))
def tail(p,size=5000):
 if not p.is_file():return ''
 with p.open('rb') as f:f.seek(max(0,p.stat().st_size-size));return f.read().decode(errors='replace')
if attempts:
 a=max(attempts,key=lambda v:v[0])[1];job=json.loads(a.read_text());result['latest_job']=job
 run=task/'runs'/str(job['seed'])/job['window']/job['arm']
 for n in ('CHILD_ENTERED.json','CHILD_STAGE.json','CHILD_EXCEPTION.json','CHILD_PROCESS_FAILURE.json','TRACKING_CHILD_COMPLETE.json'):
  if (run/n).is_file():result[n]=json.loads((run/n).read_text())
 result['stderr_tail']=tail(a.parent/'stderr.txt');result['stdout_tail']=tail(a.parent/'stdout.txt')
 p=run/'native_ba_calls.jsonl';result['native_ba_calls']=sum(1 for _ in p.open()) if p.exists() else 0
stage=json.loads((task/'configs/ATTEMPT_IDENTITY.json').read_text());snap=task/stage['snapshot_relative_root'];known=KNOWN;updated={};total=dict(count=0,raw=0,compressed=0)
for index in snap.rglob('SNAPSHOT_INDEX.jsonl'):
 rel=index.relative_to(task).as_posix();prior=known.get(rel,dict(offset=0,count=0,raw=0,compressed=0));p=dict(prior)
 with index.open('rb') as f:
  f.seek(p['offset'])
  while True:
   line=f.readline()
   if not line or not line.endswith(b'\n'):break
   value=json.loads(line);p['offset']=f.tell();p['count']+=1;p['raw']+=value['raw_bytes'];p['compressed']+=value['bytes']
   result['last_snapshot']={k:value.get(k) for k in ('call','bytes','raw_bytes','observer_wall_seconds','complete_restore_validation_seconds','archive_backpressure_seconds')}
 updated[rel]=p;total['count']+=p['count'];total['raw']+=p['raw'];total['compressed']+=p['compressed']
result.update(snapshots_verified=total['count'],snapshot_raw_bytes=total['raw'],snapshot_compressed_bytes=total['compressed'],snapshots_remote_present=len(list(snap.rglob('*.gcz'))),snapshot_partials=len(list(snap.rglob('*.partial'))),raw_snapshot_files_created=len(list(snap.rglob('*.pt'))),archives_acknowledged=len(list((task/'archive_receipts').glob('*.json'))),index_offsets=updated)
result['gpu']=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,memory.free','--format=csv,noheader'],text=True).strip()
result['service_tail']=tail(root/'SERVICE.log',2000)
print(json.dumps(result))
'''
def sample():
    offsets_path=BASE/'MONITOR_INDEX_OFFSETS.json'
    known=json.loads(offsets_path.read_text()) if offsets_path.exists() else {}
    code=CODE.replace('pathlib.Path(ROOT)','pathlib.Path('+repr(REMOTE)+')').replace('pathlib.Path(TASK)','pathlib.Path('+repr(REMOTE_TASK)+')').replace('known=KNOWN','known='+repr(known))
    value=json.loads(remote(code,timeout=60));atomic(offsets_path,value.pop('index_offsets'))
    if 'last_snapshot' not in value and (BASE/'LATEST_PROGRESS.json').exists():
        previous=json.loads((BASE/'LATEST_PROGRESS.json').read_text());value['last_snapshot']=previous.get('last_snapshot')
    folder=BASE/'progress';folder.mkdir(exist_ok=True)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    atomic(folder/(stamp+'.json'),value);atomic(BASE/'LATEST_PROGRESS.json',value)
    atomic(BASE.parents[1]/'experiments/TASK011E_CURRENT_STATUS.json',dict(status='R5_STOPPED' if value.get('BATCH_STOPPED.json') else ('R5_TERMINAL' if value.get('BATCH_TERMINAL.json') else 'R5_RUNNING'),attempt_id=json.loads((BASE/'PREPARATION.json').read_text())['attempt_id'],remote_root=REMOTE,successful_jobs=value['complete'],terminal_jobs=value['terminal'],planned=285,reused_R4_successes=35,shutdown=False,when_unix=value['when_unix'],local_operation_directory=str(BASE)))
    return value
if __name__=='__main__':
    import sys
    watch='--watch' in sys.argv
    while True:
        try:
            v=sample();print(json.dumps({k:v.get(k) for k in ('when_unix','terminal','complete','engineering_failed','latest_job','gpu','disk_free_bytes','snapshots_verified','archives_acknowledged','BATCH_STOPPED.json','BATCH_TERMINAL.json')},ensure_ascii=False),flush=True)
            if not watch or v.get('BATCH_STOPPED.json') or v.get('BATCH_TERMINAL.json'):break
        except Exception as e:
            atomic(BASE/'MONITOR_LAST_ERROR.json',dict(when_unix=time.time(),type=type(e).__name__,error=str(e)))
            if not watch:raise
        time.sleep(35)
