"""Move one exact inactive historical viewer recording to a verified local copy.

Uses the user's standing request to move expendable server data to the local
computer. Never touches current runs, prior failed snapshots, trajectories,
weights, source, datasets, or experiment parameters.
"""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,command,atomic,sha

SOURCE='/root/rivermind-data/DROID_W_TASK004B_CONFIRMATORY_20261123T124144277Z/results/seed45/E6/attempt_001_0dc81e49fbd2/native_rerun.rrd'
DEST=Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R12_STORAGE_OFFLOAD_20261130/Task004B_seed45_E6_native_rerun.rrd')

def main():
 if (BASE/'reports/VIEWER_OFFLOAD_COMPLETED.json').exists():raise FileExistsError('Exact offload already completed')
 prep=json.loads((BASE/'R12_PREPARATION.json').read_text(encoding='utf-8'))
 inspect=r'''
import hashlib,json,os,pathlib,stat,sys,shutil,time
p=pathlib.Path(__SOURCE_LITERAL__);sys.path.insert(0,__TASK_LITERAL__)
from archive_contract import _live_mapping
assert p.is_file() and not p.is_symlink() and str(p.resolve())==__SOURCE_LITERAL__
s=p.stat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
assert not _live_mapping(p),'Viewer recording is still in use; preserve it'
h=hashlib.sha256()
with p.open('rb') as f:
 for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
after=p.stat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
print(json.dumps(dict(path=str(p),bytes=s.st_size,sha256=h.hexdigest(),device=s.st_dev,inode=s.st_ino,
 mtime_ns=s.st_mtime_ns,mode=s.st_mode,nlink=s.st_nlink,allocated_bytes=s.st_blocks*512,
 free_bytes=shutil.disk_usage(p).free,in_use=False,checked_unix=time.time())))
'''.replace('__SOURCE_LITERAL__',repr(SOURCE)).replace('__TASK_LITERAL__',repr(prep['remote_task']))
 meta=json.loads(remote(inspect,timeout=90));atomic(BASE/'reports/VIEWER_OFFLOAD_PLAN.json',dict(source=meta,local_destination=DEST.as_posix(),
  scope='one inactive old visualization recording only; all historical scientific bytes retained',shutdown=False))
 DEST.parent.mkdir(exist_ok=True);partial=DEST.with_name(DEST.name+'.partial')
 if DEST.exists() or partial.exists():raise FileExistsError('Preserve previous transfer attempt')
 read=r'''
import hashlib,pathlib,signal,sys
signal.alarm(900)
p=pathlib.Path(SOURCE);s=p.stat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==IDENTITY
with p.open('rb') as f:
 for b in iter(lambda:f.read(1024**2),b''):sys.stdout.buffer.write(b)
sys.stdout.buffer.flush()
'''.replace('SOURCE',repr(SOURCE)).replace('IDENTITY',repr((meta['device'],meta['inode'],meta['bytes'],meta['mtime_ns'])))
 print('Transferring one preserved viewer recording:',meta['bytes'],'bytes',flush=True)
 with partial.open('xb') as out,(BASE/'reports/VIEWER_OFFLOAD_TRANSFER.stderr.log').open('xb') as err:
  proc=subprocess.run(command(read),stdout=out,stderr=err,stdin=subprocess.DEVNULL,timeout=900,creationflags=subprocess.CREATE_NO_WINDOW)
  out.flush();os.fsync(out.fileno())
 if proc.returncode!=0:raise RuntimeError('Viewer backup transfer failed; remote source retained')
 if partial.stat().st_size!=meta['bytes'] or sha(partial)!=meta['sha256']:raise ValueError('Viewer backup SHA/size mismatch; remote source retained')
 os.replace(partial,DEST)
 if sha(DEST)!=meta['sha256']:raise ValueError('Durable local full-read verification failed')
 receipt=dict(status='VERIFIED_LOCAL_FULL_COPY',source=meta,local_path=DEST.as_posix(),local_sha256=meta['sha256'],
  local_full_read_verified=True,local_bytes=DEST.stat().st_size,verified_unix=time.time())
 atomic(BASE/'reports/VIEWER_OFFLOAD_LOCAL_VERIFICATION.json',receipt)
 # Recheck exact identity, full hash and activity immediately before releasing
 # only this server copy. A sidecar records where the complete bytes now live.
 release=r'''
import hashlib,json,os,pathlib,stat,sys,shutil,time
request=json.load(sys.stdin);p=pathlib.Path(request['source']['path']);m=request['source']
assert str(p)==__SOURCE_LITERAL__ and p.is_file() and not p.is_symlink() and str(p.resolve())==__SOURCE_LITERAL__
assert request['local_full_read_verified'] is True and request['local_sha256']==m['sha256']
assert request['local_bytes']==m['bytes'] and request['local_path'].startswith('D:/aaa/GameCam-VO/server_backups/TASK011E_R12_STORAGE_OFFLOAD_20261130/')
sys.path.insert(0,__TASK_LITERAL__)
from archive_contract import _live_mapping
assert not _live_mapping(p),'File in use; preserve remote source'
s=p.stat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_mode,s.st_nlink)==(m['device'],m['inode'],m['bytes'],m['mtime_ns'],m['mode'],m['nlink'])
h=hashlib.sha256()
with p.open('rb') as f:
 for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
assert h.hexdigest()==m['sha256']
assert not _live_mapping(p),'File acquired by a process; preserve remote source'
after=p.stat();assert (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)==(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
side=p.with_name(p.name+'.ARCHIVED_LOCAL.json');before=shutil.disk_usage(p).free
with side.open('x') as f:json.dump(dict(request,remote_copy_released_unix=time.time()),f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
p.unlink()
print(json.dumps(dict(status='ONE_INACTIVE_VIEWER_COPY_MOVED_TO_LOCAL',source=str(p),local_path=request['local_path'],
 sha256=m['sha256'],bytes=m['bytes'],free_before=before,free_after=shutil.disk_usage(p.parent).free,
 historical_bytes_preserved_locally=True,failed_attempt_files_touched=0,scientific_outputs_changed=0,
 source_sidecar=str(side),when_unix=time.time(),shutdown=False)))
'''.replace('__SOURCE_LITERAL__',repr(SOURCE)).replace('__TASK_LITERAL__',repr(prep['remote_task']))
 result=json.loads(remote(release,json.dumps(receipt).encode('utf-8'),timeout=90));atomic(BASE/'reports/VIEWER_OFFLOAD_COMPLETED.json',result)
 print(json.dumps(result,indent=2))

if __name__=='__main__':main()
