"""Capture bounded current receipts, and verify unique full-read archive manifests."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic,sha

def main():
    prep=json.loads((BASE/'R12_PREPARATION.json').read_text(encoding='utf-8'))
    sealed=json.loads((BASE/'R11_SEALED_FAILURE_AND_PREFIX.json').read_text(encoding='utf-8'))
    code=r'''
import base64,hashlib,json,pathlib,time
root=pathlib.Path(__ROOT__);task=root/'repo/experiments/TASK011E'
run=task/'runs/44/val_038_00448-00511/A0';ledger=task/'execution_ledger/s44_val_038_00448-00511_A0'
files=[]
def take(p):
 if not p.is_file():return
 if p.stat().st_size>12*1024**2:raise ValueError('Bounded evidence cap exceeded')
 data=p.read_bytes();files.append(dict(path=p.relative_to(root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),data_b64=base64.b64encode(data).decode()))
for name in ('BATCH_CHECKPOINT.json','BATCH_STOPPED.json','BATCH_TERMINAL.json','ARCHIVE_RECEIVER.json',
             'R12_FINAL_PREFLIGHT.json','R12_REUSED_PREFIX_VERIFICATION.json'):take(task/name)
take(root/'SERVICE_START.json');take(root/'SERVICE.log')
for folder in (run,ledger):
 for p in folder.glob('*'):
  if p.suffix in ('.json','.jsonl','.txt','.log','.yaml'):take(p)
for p in (task/'fixed_state/snapshots').rglob('*.jsonl'):take(p)
partial=__PARTIAL__;p=pathlib.Path(partial['path']);h=hashlib.sha256()
with p.open('rb') as f:
 for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
assert p.stat().st_size==partial['bytes'] and p.stat().st_mtime_ns==partial['mtime_ns'] and h.hexdigest()==partial['sha256']
old_terminal=pathlib.Path(__OLD_TASK__)/'execution_ledger/s44_val_038_00448-00511_A0/TERMINAL.json'
assert hashlib.sha256(old_terminal.read_bytes()).hexdigest()==__OLD_TERMINAL_SHA__
print(json.dumps(dict(as_of_unix=time.time(),files=files,sealed_R11_failure_unchanged=True)))
'''.replace('__ROOT__',repr(prep['remote_root'])).replace('__PARTIAL__',repr(sealed['partial'])).replace('__OLD_TASK__',repr(prep['previous_remote_root']+'/repo/experiments/TASK011E')).replace('__OLD_TERMINAL_SHA__',repr(sealed['failure_sha256']))
    value=json.loads(remote(code,timeout=90));folder=BASE/'evidence'/('R12_RUNTIME_'+str(time.time_ns()));folder.mkdir(exist_ok=False)
    for row in value['files']:
        rel=Path(row['path'])
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe evidence path')
        raw=base64.b64decode(row.pop('data_b64'),validate=True)
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Evidence transport hash differs')
        out=folder/rel;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)
    archive=Path(prep['local_archive']);receipts=archive/'ARCHIVE_RECEIPTS.jsonl';unique={}
    if receipts.exists():
        lines=receipts.read_text(encoding='utf-8').splitlines()
        for i,line in enumerate(lines):
            try:row=json.loads(line)
            except json.JSONDecodeError:
                if i==len(lines)-1 and not receipts.read_bytes().endswith(b'\n'):continue
                raise
            p=Path(row['local_manifest'])
            if not p.is_relative_to(archive) or sha(p)!=row['local_manifest_sha256'] or row.get('local_full_read_verified') is not True:
                raise ValueError('Local canonical archive proof differs')
            if row['server_result']['status'] in ('ARCHIVED_AND_TEMPORARY_RECLAIMED','ALREADY_ARCHIVED'):unique[row['path']]=row
    atomic(folder/'UNIQUE_VERIFIED_ARCHIVES.json',list(unique.values()))
    summary=dict(status='RUNTIME_EVIDENCE_CAPTURED',as_of_unix=value['as_of_unix'],evidence_directory=str(folder),
        files=value['files'],verified_unique_archives=len(unique),sealed_R11_failure_unchanged=True,
        research_processes_modified=False,CUDA_initialized=False)
    atomic(folder/'CAPTURE_SUMMARY.json',summary);atomic(BASE/'R12_REAL_RUNTIME_EVIDENCE.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='files'},indent=2))

if __name__=='__main__':main()
