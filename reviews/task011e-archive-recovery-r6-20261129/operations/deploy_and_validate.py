"""Independent R6 deployment and CPU checks, with no research model launch."""
import hashlib
import io
import json
import pathlib
import shutil
import tarfile

from transport import BASE, PYTHON, atomic, remote

TASK = BASE / 'repo/experiments/TASK011E'


def main():
    prep = json.loads((BASE / 'PREPARATION.json').read_text())
    if (BASE / 'DEPLOYMENT.json').exists():
        raise FileExistsError('Never overwrite an R6 deployment')
    files = []
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as tar:
        for p in sorted(TASK.rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:
                continue
            raw = p.read_bytes()
            files.append(dict(path=p.relative_to(TASK).as_posix(), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
            tar.add(p, arcname=p.relative_to(TASK).as_posix(), recursive=False)
    payload = data.getvalue()
    spec = dict(files=files, bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
    code = r'''
import pathlib,sys,tarfile,io,json,hashlib,shutil,time
prep=__PREP__;spec=__SPEC__;root=pathlib.Path(prep['remote_root']);old=pathlib.Path(prep['source_task']);task=root/'repo/experiments/TASK011E'
assert not root.exists(),'Preserve existing attempts'
assert (old/'BATCH_STOPPED.json').is_file()
assert shutil.disk_usage(old).free>=10*1024**3+512*1024**2
raw=sys.stdin.buffer.read();assert len(raw)==spec['bytes'] and hashlib.sha256(raw).hexdigest()==spec['sha256']
task.mkdir(parents=True)
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
 for item in tar.getmembers():
  p=task/item.name;assert item.isfile() and p.resolve().is_relative_to(task.resolve())
  p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('xb') as f:f.write(tar.extractfile(item).read())
for row in spec['files']:
 p=task/row['path'];assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
for n in ('cache','private'):(task/n).symlink_to(old/n,target_is_directory=True)
for n in ('TASK011B','TASK011C'):(task.parent/n).symlink_to(old.parent/n,target_is_directory=True)
registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text())
for row in registry['reused_jobs']:
 for key in ('run_relative','ledger_relative'):
  p=task/row[key];p.parent.mkdir(parents=True,exist_ok=True)
  p.symlink_to(pathlib.Path(row['source_stage'])/row[key],target_is_directory=True)
value=dict(status='DEPLOYED_NO_MODEL_STARTED',root=str(root),task=str(task),files=len(spec['files']),reused_jobs=50,when_unix=time.time(),old_failures_preserved=True,shutdown=False)
(root/'DEPLOYMENT.json').write_text(json.dumps(value,indent=2)+'\n');print(json.dumps(value))
'''.replace('__PREP__', repr(prep)).replace('__SPEC__', repr(spec))
    deployed = json.loads(remote(code, payload, timeout=120))
    atomic(BASE / 'DEPLOYMENT.json', deployed)
    atomic(BASE / 'DEPLOYMENT_FILES.json', spec)
    archive = pathlib.Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_' + prep['attempt_id'])
    archive.mkdir(exist_ok=False)
    atomic(archive / 'ARCHIVE_IDENTITY.json', dict(attempt_id=prep['attempt_id'], remote=prep['remote_root'],
        canonical_copy=True, do_not_delete_as_review_zip=True))
    atomic(BASE / 'targets/R6.json', dict(label='R6', receiver_id='r6-' + prep['attempt_id'][3:],
        attempt_id=prep['attempt_id'], remote_task=deployed['task'], local_archive=archive.as_posix()))
    print(json.dumps(deployed, indent=2))


if __name__ == '__main__':
    main()
