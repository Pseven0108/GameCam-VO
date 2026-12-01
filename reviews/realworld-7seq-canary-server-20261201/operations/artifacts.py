"""Task-scoped data staging and lossless result reception.

No historical path is eligible for cleanup. A cleanup requires the original
local source or an independently verified received copy, and a stopped task.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import atomic, command, remote, sha

ROOT = json.loads((HERE / 'MIGRATION_PREPARATION.json').read_text())['remote_root']
FLOOR = 10 * 1024**3


def stage(sequence: str):
    entries = json.loads((HERE / 'LOCAL_DATA_TRANSFER_MANIFEST.json').read_text())[sequence]
    for row in entries:
        path = Path(row['local_path'])
        if not path.is_file() or path.stat().st_size != row['bytes'] or sha(path) != row['sha256']:
            raise RuntimeError('Local data identity changed: ' + str(path))
    data_bytes = sum(x['bytes'] for x in entries)
    # A sequence must leave a further 384 MiB for compressed result writing.
    request = {'root': ROOT, 'sequence': sequence, 'bytes': data_bytes, 'reserve': 384 * 1024**2}
    admitted = json.loads(remote(r'''
import json,pathlib,shutil,sys
r=json.loads(sys.stdin.buffer.read());root=pathlib.Path(r['root']);p=root/'staging'/r['sequence']
if p.exists():raise RuntimeError('Staging destination exists; inspect before reuse')
free=shutil.disk_usage(root).free
if free < 10*1024**3+r['bytes']+r['reserve']:raise RuntimeError('STORAGE_BLOCKED: stage + result allowance + 10GiB')
print(json.dumps({'free_before':free,'uncompressed_bytes':r['bytes'],'reserved_result_bytes':r['reserve']}))
''', json.dumps(request).encode()))
    code = r'''
import hashlib,json,pathlib,shutil,sys,tarfile
root=pathlib.Path(__ROOT__);name=__NAME__;dest=root/'staging'/name
if dest.exists():raise RuntimeError('No overwriting staging data')
entries=json.loads((root/'manifests'/f'{name}.json').read_text());expected={r['relative_path']:r for r in entries};seen=set()
dest.mkdir()
for member in tarfile.open(fileobj=sys.stdin.buffer,mode='r|'):
 rel=member.name;p=dest/rel
 if rel not in expected or not member.isfile() or not p.resolve().is_relative_to(dest.resolve()) or rel in seen:raise RuntimeError('Invalid data member '+rel)
 row=expected[rel]
 if member.size!=row['bytes']:raise RuntimeError('Size mismatch '+rel)
 if shutil.disk_usage(root).free < 10*1024**3+member.size:raise RuntimeError('STORAGE_BLOCKED during staging')
 p.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256();copied=0
 with p.open('xb') as out:
  stream=member.isfile() and None
  source=__ARCHIVE__.extractfile(member)
  while True:
   b=source.read(1024**2)
   if not b:break
   out.write(b);h.update(b);copied+=len(b)
 if copied!=row['bytes'] or h.hexdigest()!=row['sha256']:raise RuntimeError('Data hash mismatch '+rel)
 seen.add(rel)
if seen!=set(expected):raise RuntimeError('Incomplete data stream')
receipt={'sequence':name,'verified_files':len(seen),'bytes':sum(x['bytes'] for x in entries),'destination':str(dest),'disk_free_after':shutil.disk_usage(root).free,'source':'EXISTING_LOCAL_ONLY'}
(root/'evidence'/f'{name}.stage.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
'''.replace('__ROOT__', repr(ROOT)).replace('__NAME__', repr(sequence))
    # Keep one TarFile object alive for streaming extraction.
    code = code.replace("for member in tarfile.open(fileobj=sys.stdin.buffer,mode='r|'):", "archive=tarfile.open(fileobj=sys.stdin.buffer,mode='r|')\nfor member in archive:").replace('__ARCHIVE__', 'archive')
    stderr_path = HERE / f'{sequence}.stage.stderr.log'
    with stderr_path.open('wb') as err:
        proc = subprocess.Popen(command(code), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with tarfile.open(fileobj=proc.stdin, mode='w|') as archive:
                for row in entries:
                    archive.add(row['local_path'], arcname=row['relative_path'], recursive=False)
            proc.stdin.close()
            output = proc.stdout.read()
            proc.wait(timeout=60)
        except BaseException:
            proc.kill();proc.wait();raise
    if proc.returncode:
        raise RuntimeError(stderr_path.read_text(errors='replace')[-3000:])
    result = json.loads(output)
    result['preflight'] = admitted
    atomic(HERE / f'{sequence}.stage.json', result)
    return result


def receive(attempt: str):
    request = {'root': ROOT, 'attempt': attempt}
    inventory = json.loads(remote(r'''
import hashlib,json,pathlib,sys
r=json.loads(sys.stdin.buffer.read());root=pathlib.Path(r['root']);d=root/'runs'/r['attempt']
if d.parent!=root/'runs' or not d.is_dir():raise RuntimeError('Invalid attempt')
record=json.loads((d/'attempt.json').read_text())
if record['status'] in ('STARTING','RUNNING'):raise RuntimeError('Cannot seal a running attempt')
rows=[]
for p in sorted(d.rglob('*')):
 if p.is_symlink():raise RuntimeError('Unexpected result symlink')
 if p.is_file():
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
  s=p.stat();rows.append({'relative_path':p.relative_to(d).as_posix(),'bytes':s.st_size,'sha256':h.hexdigest(),'mtime_ns':s.st_mtime_ns,'inode':s.st_ino})
print(json.dumps({'attempt':r['attempt'],'record':record,'files':rows,'total_bytes':sum(x['bytes'] for x in rows)}))
''', json.dumps(request).encode(), timeout=120))
    dest = HERE / 'received' / attempt
    if dest.exists():
        marker = dest / 'LOCAL_RECEIPT.json'
        if marker.is_file():
            previous = json.loads(marker.read_text())
            if previous['files'] == inventory['files']:
                for row in previous['files']:
                    p = dest / row['relative_path']
                    if not p.is_file() or sha(p) != row['sha256']:raise RuntimeError('Received copy changed')
                return previous
        raise RuntimeError('Receive directory already exists; preserve and inspect')
    if __import__('shutil').disk_usage(HERE).free < inventory['total_bytes'] * 2 + 1024**3:
        raise RuntimeError('LOCAL_STORAGE_BLOCKED')
    atomic(HERE / f'{attempt}.remote_inventory.json', inventory)
    archive_path = HERE / f'{attempt}.transfer.{time.time_ns()}.tar.gz'
    code = r'''
import gzip,pathlib,sys,tarfile
d=pathlib.Path(__ROOT__)/'runs'/__ATTEMPT__
with gzip.GzipFile(fileobj=sys.stdout.buffer,mode='wb',compresslevel=1) as compressed:
 with tarfile.open(fileobj=compressed,mode='w|') as archive:
  for p in sorted(d.rglob('*')):
   if p.is_symlink():raise RuntimeError('Unexpected result link')
   if p.is_file():archive.add(p,arcname=p.relative_to(d).as_posix(),recursive=False)
'''.replace('__ROOT__',repr(ROOT)).replace('__ATTEMPT__',repr(attempt))
    stderr = HERE / f'{attempt}.receive.stderr.log'
    with archive_path.open('xb') as out, stderr.open('wb') as err:
        proc = subprocess.Popen(command(code), stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
        proc.wait(timeout=1200)
    if proc.returncode:raise RuntimeError(stderr.read_text(errors='replace')[-3000:])
    expected = {x['relative_path']: x for x in inventory['files']}
    dest.mkdir(parents=True, exist_ok=False)
    seen = set()
    with tarfile.open(archive_path,'r:gz') as archive:
        for member in archive:
            path = dest / member.name
            if member.name not in expected or not member.isfile() or member.name in seen or not path.resolve().is_relative_to(dest.resolve()):raise RuntimeError('Invalid result member')
            path.parent.mkdir(parents=True,exist_ok=True)
            with archive.extractfile(member) as source, path.open('xb') as out:
                __import__('shutil').copyfileobj(source,out,1024**2)
            row=expected[member.name]
            if path.stat().st_size!=row['bytes'] or sha(path)!=row['sha256']:raise RuntimeError('Received hash mismatch '+member.name)
            seen.add(member.name)
    if seen!=set(expected):raise RuntimeError('Incomplete result archive')
    result = {'attempt':attempt,'files':inventory['files'],'file_count':len(seen),'archive_path':str(archive_path),'archive_sha256':sha(archive_path),'archive_bytes':archive_path.stat().st_size,'total_bytes':inventory['total_bytes'],'all_sha256_pass':True,'record':inventory['record'],'received_unix':time.time()}
    atomic(dest/'LOCAL_RECEIPT.json',result)
    return result


def cleanup(kind: str, name: str):
    if kind == 'result':
        receipt_path = HERE/'received'/name/'LOCAL_RECEIPT.json'
        r = json.loads(receipt_path.read_text())
        for row in r['files']:
            p=receipt_path.parent/row['relative_path']
            if not p.is_file() or p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise RuntimeError('Local protected copy changed')
        # Keep small metadata/logs remotely; only reclaim the received NPZ payload.
        rows = [x for x in r['files'] if x['relative_path'].endswith('.npz')]
        relative = 'runs/'+name
    else:
        rows = json.loads((HERE/'LOCAL_DATA_TRANSFER_MANIFEST.json').read_text())[name]
        for row in rows:
            p=Path(row['local_path'])
            if not p.is_file() or p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise RuntimeError('Original local data changed')
        relative = 'staging/'+name
    request={'root':ROOT,'relative':relative,'files':rows,'kind':kind,'name':name}
    result=json.loads(remote(r'''
import hashlib,json,os,pathlib,shutil,sys,time
r=json.loads(sys.stdin.buffer.read());root=pathlib.Path(r['root']);d=root/r['relative']
if not d.resolve().is_relative_to(root.resolve()) or d.is_symlink():raise RuntimeError('Cleanup escaped own workspace')
targets=[]
for row in r['files']:
 p=d/row['relative_path']
 if not p.resolve().is_relative_to(d.resolve()) or p.is_symlink() or not p.is_file():raise RuntimeError('Invalid cleanup target')
 s=p.stat();h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
 if s.st_size!=row['bytes'] or h.hexdigest()!=row['sha256']:raise RuntimeError('Remote identity changed')
 targets.append((p,s))
protected={str(p.resolve()) for p,s in targets}
for proc in pathlib.Path('/proc').iterdir():
 if not proc.name.isdigit():continue
 try:
  for fd in (proc/'fd').iterdir():
   try:
    if os.readlink(fd) in protected:raise RuntimeError('Target has an open file descriptor')
   except FileNotFoundError:pass
  maps=(proc/'maps').read_text(errors='replace')
  if any(str(d.resolve())+'/' in line for line in maps.splitlines()):raise RuntimeError('Target directory is actively mapped')
 except (PermissionError,FileNotFoundError,ProcessLookupError):pass
for p,s in targets:
 now=p.stat()
 if (now.st_ino,now.st_size,now.st_mtime_ns)!=(s.st_ino,s.st_size,s.st_mtime_ns):raise RuntimeError('Cleanup race')
 p.unlink()
if r['kind']=='stage':
 for p in sorted(d.rglob('*'),key=lambda p:len(p.parts),reverse=True):
  if p.is_dir():p.rmdir()
 d.rmdir()
record={'kind':r['kind'],'name':r['name'],'removed_files':len(targets),'released_bytes':sum(s.st_size for p,s in targets),'only_this_task_temporary_copies':True,'verified_local_copies':True,'disk_free_after':shutil.disk_usage(root).free,'time':time.time()}
(root/'evidence'/f"{r['name']}.{r['kind']}.cleanup.json").write_text(json.dumps(record,indent=2));print(json.dumps(record))
''',json.dumps(request).encode(),timeout=180))
    atomic(HERE/f'{name}.{kind}.cleanup.json',result)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('stage','receive','cleanup-stage','cleanup-result'));p.add_argument('name');a=p.parse_args()
    if a.action=='stage':r=stage(a.name)
    elif a.action=='receive':r=receive(a.name)
    else:r=cleanup(a.action.split('-')[1],a.name)
    print(json.dumps({k:v for k,v in r.items() if k not in ('files','record')},indent=2))

if __name__=='__main__':main()
