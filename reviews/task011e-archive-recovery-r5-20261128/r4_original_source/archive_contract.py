"""R4-only archival receipts and exact, inactive temporary-file reclamation."""
import contextlib
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import stat
import time
from stream_snapshot_io import MINIMUM_FREE,file_sha


def identity(task):return json.loads((Path(task)/'configs/ATTEMPT_IDENTITY.json').read_text())
def ack_path(task,rel):return Path(task)/'archive_receipts'/(hashlib.sha256(rel.encode()).hexdigest()+'.json')


@contextlib.contextmanager
def archive_lock(task):
    import fcntl
    path=Path(task)/'ARCHIVE_STORAGE.lock'
    with path.open('a+b') as handle:
        fcntl.flock(handle.fileno(),fcntl.LOCK_EX)
        try:yield
        finally:fcntl.flock(handle.fileno(),fcntl.LOCK_UN)


def safe_source(task,rel):
    task=Path(task).resolve();parts=PurePosixPath(rel)
    if parts.is_absolute() or '..' in parts.parts:raise ValueError('Unsafe archive relative path')
    path=task.joinpath(*parts.parts)
    if not path.resolve().is_relative_to(task):raise ValueError('Never reclaim a historical/symlinked source')
    if path.is_symlink():raise ValueError('Never reclaim a linked source')
    stage=identity(task)
    allowed=rel.startswith(stage['snapshot_relative_root']+'/') or (rel.startswith('runs/') and path.name=='video.npz')
    if not allowed:raise ValueError('Only current R4 snapshots/native-video temporaries may be archived')
    if path.name.endswith('.partial'):raise ValueError('Never reclaim an incomplete snapshot')
    return path


def verify_reference(task,record):
    path=Path(task)/record['path']
    if path.is_file():
        if path.stat().st_size!=record['bytes'] or file_sha(path)!=record['sha256']:
            raise ValueError('Live artifact identity mismatch')
        return 'REMOTE_PRESENT'
    ack=ack_path(task,record['path'])
    if not ack.is_file():raise ValueError('Missing file and verified local archive receipt')
    value=json.loads(ack.read_text())
    if not(value['status']=='VERIFIED_LOCAL_CANONICAL_ARCHIVE'
           and value['path']==record['path'] and value['bytes']==record['bytes']
           and value['sha256']==record['sha256'] and value['local_full_read_verified'] is True
           and value['attempt_id']==identity(task)['attempt_id']):
        raise ValueError('Archived artifact receipt mismatch')
    return 'VERIFIED_LOCAL_ARCHIVE'


def pending_candidates(task,limit=4):
    task=Path(task);stage=identity(task);rows=[]
    for index in sorted((task/stage['snapshot_relative_root']).rglob('SNAPSHOT_INDEX.jsonl')):
        text=index.read_text()
        for line in text.splitlines():
            item=json.loads(line);path=index.parent/item['path'];rel=path.relative_to(task).as_posix()
            if not path.exists():continue
            if not item.get('full_restore_verified'):raise ValueError('Snapshot not fully restored before archive')
            rows.append(dict(path=rel,bytes=item['bytes'],sha256=item['sha256'],raw_sha256=item['raw_sha256'],kind='snapshot'))
            if len(rows)>=limit:return rows
    for terminal in sorted((task/'execution_ledger').glob('*/TERMINAL.json')):
        if terminal.parent.is_symlink():continue
        value=json.loads(terminal.read_text())
        if value['status']!='COMPLETE':continue
        for item in value['artifacts']:
            if not item['path'].endswith('/native/video.npz'):continue
            path=safe_source(task,item['path'])
            if path.is_file():
                rows.append(dict(path=item['path'],bytes=item['bytes'],sha256=item['sha256'],kind='native_video'))
                if len(rows)>=limit:return rows
    return rows


def _live_mapping(path):
    target=path.stat();pid=os.getpid()
    for process in Path('/proc').glob('[0-9]*'):
        if int(process.name)==pid:continue
        try:
            for descriptor in process.joinpath('fd').iterdir():
                try:info=descriptor.stat()
                except (FileNotFoundError,ProcessLookupError):continue
                if (info.st_dev,info.st_ino)==(target.st_dev,target.st_ino):return True
            for line in process.joinpath('maps').read_text().splitlines():
                parts=line.split(maxsplit=5)
                if len(parts)>4 and parts[4].isdigit() and int(parts[4])==target.st_ino:
                    major,minor=(int(x,16) for x in parts[3].split(':'))
                    if os.makedev(major,minor)==target.st_dev:return True
        except (FileNotFoundError,ProcessLookupError):continue
    return False


def reclaim_verified(task,request):
    task=Path(task);path=safe_source(task,request['path']);stage=identity(task)
    if request['attempt_id']!=stage['attempt_id'] or request.get('local_full_read_verified') is not True:
        raise ValueError('Unverified or foreign archive acknowledgement')
    if not str(request['local_manifest']).startswith('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_'):
        raise ValueError('Unexpected local archive destination')
    with archive_lock(task):
        if request['path'].startswith(stage['snapshot_relative_root']+'/'):
            index=path.parent/'SNAPSHOT_INDEX.jsonl'
            registered=[json.loads(line) for line in index.read_text().splitlines() if line]
            matches=[row for row in registered if row['path']==path.name and row.get('full_restore_verified')]
        else:
            parts=PurePosixPath(request['path']).parts
            key='s'+parts[1]+'_'+parts[2]+'_'+parts[3]
            terminal=json.loads((task/'execution_ledger'/key/'TERMINAL.json').read_text())
            if terminal['status']!='COMPLETE':raise ValueError('Never reclaim an unfinished native output')
            matches=[row for row in terminal['artifacts'] if row['path']==request['path']]
        if len(matches)!=1 or matches[0]['sha256']!=request['sha256'] or matches[0]['bytes']!=request['bytes']:
            raise ValueError('Current R4 complete-output registration mismatch')
        if not path.exists():
            verify_reference(task,request);return dict(status='ALREADY_ARCHIVED',path=request['path'])
        current=path.stat()
        if not stat.S_ISREG(current.st_mode) or current.st_nlink!=1:raise ValueError('Preserve linked/nonregular source')
        if current.st_size!=request['bytes'] or file_sha(path)!=request['sha256']:
            raise ValueError('Source changed during verified transfer')
        if _live_mapping(path):return dict(status='BUSY_PRESERVED',path=request['path'])
        flags=os.O_RDONLY|os.O_NOFOLLOW
        with os.fdopen(os.open(path,flags),'rb') as reader:
            checked=os.fstat(reader.fileno());digest=hashlib.sha256()
            for block in iter(lambda:reader.read(4*1024**2),b''):digest.update(block)
            after=os.fstat(reader.fileno())
        fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_mode,s.st_nlink)
        if fields(current)!=fields(checked) or fields(checked)!=fields(after) or fields(path.stat())!=fields(after):
            raise ValueError('Source identity changed before reclamation')
        if digest.hexdigest()!=request['sha256']:raise ValueError('Source full SHA changed')
        receipt=dict(request,status='VERIFIED_LOCAL_CANONICAL_ARCHIVE',
            source_device=current.st_dev,source_inode=current.st_ino,source_mtime_ns=current.st_mtime_ns,
            reclaimed_unix=time.time(),historical_R1_R2_R3_modified=False)
        destination=ack_path(task,request['path']);destination.parent.mkdir(exist_ok=True)
        if destination.exists():
            existing=json.loads(destination.read_text())
            if existing['sha256']!=request['sha256']:raise ValueError('Conflicting existing archive receipt')
        else:
            with destination.open('x') as output:
                json.dump(receipt,output,indent=2);output.write('\n');output.flush();os.fsync(output.fileno())
        path.unlink()  # Exact inactive R4 temporary, complete verified local copy retained.
        return dict(status='ARCHIVED_AND_TEMPORARY_RECLAIMED',path=request['path'],bytes=request['bytes'])


def wait_for_archive_space(task,required,maximum_seconds=120):
    import shutil
    task=Path(task);start=time.monotonic();heartbeat=task/'ARCHIVE_RECEIVER.json'
    while shutil.disk_usage(task).free<required:
        if not heartbeat.is_file():raise RuntimeError('Archive receiver unavailable; no unsafe write')
        value=json.loads(heartbeat.read_text())
        if value['attempt_id']!=identity(task)['attempt_id'] or time.time()-value['when_unix']>90:
            raise RuntimeError('Archive receiver stale; no unsafe write')
        if time.monotonic()-start>maximum_seconds:raise RuntimeError('Archive backpressure timeout; preserve partial')
        time.sleep(1)
    return time.monotonic()-start
