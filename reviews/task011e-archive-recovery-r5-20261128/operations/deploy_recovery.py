"""Deploy a new IO-only attempt; never mutate or relaunch the R4 failure."""
import hashlib,io,json,pathlib,tarfile
from transport import BASE,R4,remote,atomic
TASK=BASE/'repo/experiments/TASK011E'
def main():
    prep=json.loads((BASE/'PREPARATION.json').read_text());root=prep['remote_root'];files=[];buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w:gz') as tar:
        for p in sorted(TASK.rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:continue
            b=p.read_bytes();files.append(dict(path=p.relative_to(TASK).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest()));tar.add(p,arcname=p.relative_to(TASK).as_posix(),recursive=False)
    payload=buf.getvalue();spec=dict(files=files,bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest())
    code=r'''import hashlib,io,json,pathlib,shutil,sys,tarfile,time
root=pathlib.Path(ROOT);old=pathlib.Path(OLD);task=root/'repo/experiments/TASK011E';spec=SPEC
assert not root.exists(),'Never overwrite a recovery attempt'
assert (old/'BATCH_STOPPED.json').is_file()
assert shutil.disk_usage(old).free>10*1024**3
data=sys.stdin.buffer.read();assert len(data)==spec['bytes'] and hashlib.sha256(data).hexdigest()==spec['sha256']
task.mkdir(parents=True)
with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
 for m in tar.getmembers():
  p=task/m.name;assert m.isfile() and p.resolve().is_relative_to(task.resolve())
  p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('xb') as f:f.write(tar.extractfile(m).read())
for r in spec['files']:
 p=task/r['path'];assert p.stat().st_size==r['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
for n in ('cache','private'):(task/n).symlink_to(old/n,target_is_directory=True)
for n in ('TASK011B','TASK011C'):(task.parent/n).symlink_to(old.parent/n,target_is_directory=True)
registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text())
for r in registry['reused_jobs']:
 for n in ('run_relative','ledger_relative'):
  p=task/r[n];p.parent.mkdir(parents=True,exist_ok=True);p.symlink_to(pathlib.Path(r['source_stage'])/r[n],target_is_directory=True)
result=dict(status='DEPLOYED_NO_MODEL_STARTED',root=str(root),task=str(task),files=len(spec['files']),reused_jobs=35,when_unix=time.time(),source_failure_preserved=True,shutdown=False)
(root/'DEPLOYMENT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
'''.replace('pathlib.Path(ROOT)','pathlib.Path('+repr(root)+')').replace('pathlib.Path(OLD)','pathlib.Path('+repr(R4)+')').replace('spec=SPEC','spec='+repr(spec))
    result=json.loads(remote(code,payload,timeout=150));atomic(BASE/'DEPLOYMENT.json',result);atomic(BASE/'DEPLOYMENT_FILES.json',spec)
    ident=json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text())
    archive='D:/aaa/GameCam-VO/server_backups/TASK011E_R4_'+ident['attempt_id'];path=pathlib.Path(archive);path.mkdir(parents=True,exist_ok=False)
    atomic(path/'ARCHIVE_IDENTITY.json',dict(attempt_id=ident['attempt_id'],remote=root,canonical_copy=True,do_not_delete_as_review_zip=True))
    target=dict(label='R5',receiver_id='r5-'+ident['attempt_id'][3:],attempt_id=ident['attempt_id'],remote_task=result['task'],local_archive=archive)
    atomic(BASE/'targets/R5.json',target);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
