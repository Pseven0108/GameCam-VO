"""Read-only inspection of the sealed R10 stop; no research imports."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote, atomic

CODE = r'''
import base64,hashlib,json,pathlib,subprocess,time
root=pathlib.Path('/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_R10_4de852fee4b94b43bd7ddc245c542fcc')
task=root/'repo/experiments/TASK011E'
job='s44_val_026_00277-00340_A0';run=task/'runs/44/val_026_00277-00340/A0'
ledger=task/'execution_ledger'/job
files=[]
def take(p):
 if not p.is_file() or p.stat().st_size>12*1024**2:return
 data=p.read_bytes();files.append(dict(path=p.relative_to(root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),data_b64=base64.b64encode(data).decode()))
for p in ledger.glob('*'):take(p)
for p in run.glob('*'):
 if p.suffix in ('.json','.jsonl','.yaml','.txt','.log'):take(p)
for name in ['BATCH_CHECKPOINT.json','BATCH_STOPPED.json','ARCHIVE_RECEIVER.json']:take(task/name)
snapshots=[]
for p in (task/'fixed_state/snapshots').rglob('*'):
 if p.is_file():
  snapshots.append(dict(path=str(p),bytes=p.stat().st_size,mtime=p.stat().st_mtime))
  if p.suffix in ('.json','.jsonl'):take(p)
terminals=[]
for p in sorted((task/'execution_ledger').glob('*/TERMINAL.json')):
 terminals.append(dict(path=str(p),parent_symlink=p.parent.is_symlink(),value=json.loads(p.read_text())))
print(json.dumps(dict(as_of_unix=time.time(),files=files,snapshots=snapshots,terminals=terminals,
 processes=subprocess.check_output(['ps','-eo','pid,ppid,etime,args'],text=True))))
'''

def main():
    value=json.loads(remote(CODE, timeout=90))
    folder=BASE/'evidence'/('R10_STOP_'+str(time.time_ns()))
    folder.mkdir(parents=True,exist_ok=False)
    for row in value['files']:
        rel=Path(row['path'])
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe path')
        data=base64.b64decode(row.pop('data_b64'),validate=True)
        if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Transport mismatch')
        path=folder/rel;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    atomic(folder/'CAPTURE.json',value)
    atomic(BASE/'R10_STOP_CAPTURE.json',dict(path=str(folder),as_of_unix=value['as_of_unix']))
    for p in folder.rglob('*'):
        if p.name in ('TERMINAL.json','CHILD_EXCEPTION.json','CHILD_STAGE.json','stderr.txt','stdout.txt'):
            print(str(p));print(p.read_text(errors='replace')[-16000:])
    print('SNAPSHOT_FILES',json.dumps(value['snapshots']))
    print('RESEARCH_PROCESSES',[x for x in value['processes'].splitlines() if any(k in x for k in ['orchestrator','receiver_service','run_native_arm','tracking_child'])])
    print('EVIDENCE_DIRECTORY',folder)

if __name__=='__main__':main()
