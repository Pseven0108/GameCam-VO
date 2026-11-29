"""One file per fresh CPU process. Streaming <=4MiB blocks, no torch import."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,time,traceback
from transport import command,remote,atomic,sha
from archive_store import ArchivedFile,store_file
from stream_snapshot_io import StreamReader,MINIMUM_FREE

def execute(target,item,receipt_path):
    task=target['remote_task'];root=pathlib.Path(target['local_archive'])
    key=hashlib.sha256(item['path'].encode()).hexdigest();manifest=root/'manifests'/(key+'.archive.json')
    own_tmp=root/'transfer_tmp'/(key+'.r6_'+str(os.getpid())+'.download.partial')
    used=None
    if manifest.exists():
        with ArchivedFile(manifest) as f:
            if f.size!=item['bytes'] or f.verify_file()!=item['sha256']:raise ValueError('Existing archive identity mismatch')
            if item['kind']=='snapshot':
                f.seek(0)
                with StreamReader(f) as g:
                    if g.verify_all()['raw_sha256']!=item['raw_sha256']:raise ValueError('Existing raw SHA mismatch')
    else:
        previous=root/'transfer_tmp'/(key+'.download.partial')
        # Reuse a complete transferred file, but retain that original failure artifact.
        if previous.is_file() and previous.stat().st_size==item['bytes'] and sha(previous)==item['sha256']:used=previous
        if used is None:
            if shutil.disk_usage(root).free<MINIMUM_FREE+2*item['bytes']+1024**2:raise RuntimeError('LOCAL_ARCHIVE_STORAGE_BLOCKED')
            own_tmp.parent.mkdir(parents=True,exist_ok=True)
            code=r'''from pathlib import Path
import sys,signal
task=Path(TASK);sys.path.insert(0,str(task))
from archive_contract import safe_source
item=ITEM;path=safe_source(task,item['path']);before=path.stat()
assert before.st_size==item['bytes']
signal.alarm(900)  # Bound this read-only helper even if its SSH client vanishes.
with path.open('rb') as f:
 for b in iter(lambda:f.read(1024**2),b''):sys.stdout.buffer.write(b)
after=path.stat();assert (after.st_size,after.st_ino,after.st_mtime_ns)==(before.st_size,before.st_ino,before.st_mtime_ns)
signal.alarm(0)
'''.replace('Path(TASK)','Path('+repr(task)+')').replace('item=ITEM','item='+repr(item))
            err=receipt_path.with_suffix('.transfer.stderr.txt')
            with own_tmp.open('xb') as f,err.open('wb') as e:
                p=subprocess.run(command(code),stdout=f,stderr=e,timeout=900,creationflags=subprocess.CREATE_NO_WINDOW)
                f.flush();os.fsync(f.fileno())
            if p.returncode:raise RuntimeError('Transfer failed; partial and remote file preserved')
            if own_tmp.stat().st_size!=item['bytes'] or sha(own_tmp)!=item['sha256']:raise ValueError('Transferred bytes differ')
            used=own_tmp
        manifest=store_file(used,root,item['path'],item['sha256'],item['bytes'],snapshot=item['kind']=='snapshot')
    request=dict(item,attempt_id=target['attempt_id'],local_manifest=manifest.as_posix(),local_manifest_sha256=sha(manifest),local_full_read_verified=True)
    code=r'''from pathlib import Path
import json,sys
task=Path(TASK);sys.path.insert(0,str(task))
from archive_contract import reclaim_verified
print(json.dumps(reclaim_verified(task,json.load(sys.stdin))))
'''.replace('Path(TASK)','Path('+repr(task)+')')
    result=json.loads(remote(code,json.dumps(request).encode(),timeout=180))
    request.update(server_result=result,verified_unix=time.time(),fresh_worker_pid=os.getpid())
    with (root/'ARCHIVE_RECEIPTS.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps(request)+'\n');f.flush();os.fsync(f.fileno())
    if own_tmp.exists() and result['status'] in ('ARCHIVED_AND_TEMPORARY_RECLAIMED','ALREADY_ARCHIVED'):
        if own_tmp.resolve().parent!=(root/'transfer_tmp').resolve() or sha(own_tmp)!=item['sha256']:raise RuntimeError('Unsafe temporary cleanup')
        own_tmp.unlink()
    atomic(receipt_path,dict(status='PASS',result=result,manifest=str(manifest),source_preserved_as_verified_canonical_archive=True,original_failure_partial_retained=True,torch_imported='torch' in __import__('sys').modules))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--target',required=True);p.add_argument('--item',required=True);p.add_argument('--receipt',required=True);a=p.parse_args()
    try:execute(json.loads(pathlib.Path(a.target).read_text()),json.loads(pathlib.Path(a.item).read_text()),pathlib.Path(a.receipt))
    except BaseException as e:
        atomic(a.receipt,dict(status='FAIL',type=type(e).__name__,error=str(e),traceback=traceback.format_exc(),source_not_acknowledged=True));raise
