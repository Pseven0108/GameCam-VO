"""Read-only R12 progress; no model imports, scoring, or process changes."""
from pathlib import Path
import json,sys,time
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote

def main():
    prep=json.loads((BASE/'R12_PREPARATION.json').read_text(encoding='utf-8'))
    code=r'''import pathlib,json,subprocess,shutil,time
root=pathlib.Path(ROOT);task=root/'repo/experiments/TASK011E'
out=dict(when_unix=time.time(),disk_free_bytes=shutil.disk_usage(task).free)
def read(p,limit=3500):return p.read_text(errors='replace')[-limit:] if p.is_file() else None
for name in ('BATCH_CHECKPOINT.json','BATCH_STOPPED.json','BATCH_TERMINAL.json','ARCHIVE_RECEIVER.json'):
 out[name]=read(task/name)
out['service_tail']=read(root/'SERVICE.log')
terms=[];active=[]
for p in sorted((task/'execution_ledger').iterdir()):
 if not p.is_dir() or p.is_symlink():continue
 terminal=p/'TERMINAL.json'
 if terminal.is_file():terms.append(json.loads(terminal.read_text()))
 elif (p/'ATTEMPT.json').is_file():
  j=json.loads((p/'ATTEMPT.json').read_text());run=task/'runs'/str(j['seed'])/j['window']/j['arm']
  active.append(dict(job_key=j['job_key'],order=j['order'],started_unix=j['started_unix'],
   stage=read(run/'CHILD_STAGE.json'),exception=read(run/'CHILD_EXCEPTION.json'),
   graphagg_tail=read(run/'GRAPHAGG_DIAGNOSTICS.jsonl'),stderr_tail=read(p/'stderr.txt'),
   stdout_tail=read(p/'stdout.txt'),tracking_complete=read(run/'TRACKING_CHILD_COMPLETE.json'),
   native_cache_equivalence=read(run/'NATIVE_CACHE_EQUIVALENCE.json')))
out.update(reused_terminal=139,reused_complete=134,reused_algorithm_failures=5,new_terminal_count=len(terms),
 new_complete_count=sum(r['status']=='COMPLETE' for r in terms),
 new_engineering_failures=[dict(job_key=r['job_key'],status=r['status']) for r in terms if r['status']=='ENGINEERING_FAILURE'],
 new_algorithm_failures=[dict(job_key=r['job_key'],status=r['status']) for r in terms if r['status'] not in ('COMPLETE','ENGINEERING_FAILURE')],
 terminal_unique_jobs=139+len(terms),active=active)
out['gpu']=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free,utilization.gpu','--format=csv,noheader,nounits'],text=True).strip()
out['gpu_processes']=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True).strip()
print(json.dumps(out))
'''.replace('ROOT',repr(prep['remote_root']))
    r=json.loads(remote(code,timeout=90).decode())
    folder=BASE/'progress';folder.mkdir(exist_ok=True)
    (folder/('STATUS_'+str(time.time_ns())+'.json')).write_text(json.dumps(r,indent=2),encoding='utf-8')
    print(json.dumps(r,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
