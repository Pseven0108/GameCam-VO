"""Preserve the stopped R11 engineering failure using read-only SSH."""
from pathlib import Path
import base64, hashlib, json, sys, time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote, atomic

REMOTE_ROOT = '/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_R11_6f333dddec1742a58f6be9c40ea7d4c0'
CODE = r'''
import base64,hashlib,json,pathlib,subprocess,time,shutil
root=pathlib.Path(ROOT); task=root/'repo/experiments/TASK011E'
job='s44_val_038_00448-00511_A0';run=task/'runs/44/val_038_00448-00511/A0'
ledger=task/'execution_ledger'/job
files=[]
def take(p):
 if not p.is_file() or p.stat().st_size>16*1024**2:return
 data=p.read_bytes(); files.append(dict(path=p.relative_to(root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),data_b64=base64.b64encode(data).decode()))
for p in ledger.glob('*'):take(p)
for p in run.glob('*'):
 if p.suffix in ('.json','.jsonl','.yaml','.txt','.log'):take(p)
for name in ('BATCH_CHECKPOINT.json','BATCH_STOPPED.json','BATCH_TERMINAL.json','ARCHIVE_RECEIVER.json','ARCHIVE_BACKPRESSURE.jsonl'):take(task/name)
take(root/'SERVICE.log')
snapshots=[]
for p in (task/'fixed_state/snapshots').rglob('*'):
 if p.is_file():
  snapshots.append(dict(path=str(p),bytes=p.stat().st_size,mtime=p.stat().st_mtime))
  if p.suffix in ('.json','.jsonl'):take(p)
terms=[]
for p in sorted((task/'execution_ledger').glob('*/TERMINAL.json')):
 terms.append(dict(path=str(p),parent_symlink=p.parent.is_symlink(),value=json.loads(p.read_text())))
print(json.dumps(dict(as_of_unix=time.time(),files=files,snapshots=snapshots,terminals=terms,
 disk_free=shutil.disk_usage(task).free,
 processes=subprocess.check_output(['ps','-eo','pid,ppid,etime,args'],text=True))))
'''.replace('ROOT',repr(REMOTE_ROOT))

def main():
 value=json.loads(remote(CODE,timeout=90))
 folder=BASE/'evidence'/('R11_STOP_'+str(time.time_ns()));folder.mkdir(parents=True,exist_ok=False)
 for row in value['files']:
  rel=Path(row['path'])
  if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe path')
  data=base64.b64decode(row.pop('data_b64'),validate=True)
  if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Transport mismatch')
  p=folder/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 atomic(folder/'CAPTURE.json',value)
 atomic(BASE/'R11_STOP_CAPTURE.json',dict(path=str(folder),as_of_unix=value['as_of_unix']))
 for p in folder.rglob('*'):
  if p.name in ('TERMINAL.json','CHILD_EXCEPTION.json','CHILD_STAGE.json','CHILD_PROCESS_FAILURE.json','stderr.txt','BATCH_STOPPED.json'):
   print(str(p));print(p.read_text(encoding='utf-8',errors='replace')[-18000:])
 print('SNAPSHOT_FILES',json.dumps(value['snapshots']))
 print('RELEVANT_PROCESSES',[x for x in value['processes'].splitlines() if any(k in x for k in ('orchestrator','receiver_service','run_native_arm','tracking_child','archive_worker'))])
 print('EVIDENCE_DIRECTORY',folder)

if __name__=='__main__':main()
