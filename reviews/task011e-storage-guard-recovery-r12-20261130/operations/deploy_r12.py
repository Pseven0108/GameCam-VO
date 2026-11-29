"""Deploy the isolated R12 task and exact references to prior successes."""
from __future__ import annotations

import hashlib
import io
import json
import pathlib
import sys
import tarfile

BASE = pathlib.Path(__file__).resolve().parent
R6 = BASE.parent / "TASK011E_ARCHIVE_RECOVERY_R6_20261129"
sys.path.insert(0, str(R6))
from transport import PYTHON, atomic, remote  # noqa: E402

TASK = BASE / "repo/experiments/TASK011E"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    prep = json.loads((BASE / "R12_PREPARATION.json").read_text(encoding="utf-8"))
    target_path = BASE / "targets/R12.json"
    target = json.loads(target_path.read_text(encoding="utf-8"))
    if prep["status"] != "PACKAGE_PREPARED" or target["attempt_id"] != prep["attempt_id"]:
        raise RuntimeError("R12 preparation/target identity mismatch")
    if (BASE / "DEPLOYMENT.json").exists():
        raise FileExistsError("Never overwrite an R12 deployment receipt")

    rows = []
    payload_io = io.BytesIO()
    with tarfile.open(fileobj=payload_io, mode="w:gz") as archive:
        for path in sorted(TASK.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            data = path.read_bytes()
            rows.append(dict(path=path.relative_to(TASK).as_posix(),
                             bytes=len(data), sha256=sha(data)))
            archive.add(path, arcname=path.relative_to(TASK).as_posix(), recursive=False)
    payload = payload_io.getvalue()
    spec = dict(files=rows, bytes=len(payload), sha256=sha(payload))
    r6_root = prep['previous_remote_root']
    code = r'''
import hashlib,io,json,pathlib,shutil,sys,tarfile,time
prep=PREP;spec=SPEC;root=pathlib.Path(prep['remote_root']);old=pathlib.Path(R6ROOT)
task=root/'repo/experiments/TASK011E'
assert not root.exists(),'R12 remote root already exists; preserve it'
old_task=old/'repo/experiments/TASK011E'
assert old_task.is_dir(),'R6 source task missing'
stopped=json.loads((old_task/'BATCH_STOPPED.json').read_text())
checkpoint=json.loads((old_task/'BATCH_CHECKPOINT.json').read_text())
assert checkpoint['planned']==285 and checkpoint['terminal']==140 and checkpoint['checkpoint_after_order']==140
assert stopped['status']=='STOPPED'
assert shutil.disk_usage(old_task).free>=10*1024**3+512*1024**2,'R12 deployment would cross storage reserve'
raw=sys.stdin.buffer.read()
assert len(raw)==spec['bytes'] and hashlib.sha256(raw).hexdigest()==spec['sha256'],'R12 package transfer hash mismatch'
task.mkdir(parents=True)
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
 for item in archive.getmembers():
  rel=pathlib.PurePosixPath(item.name)
  assert item.isfile() and not rel.is_absolute() and '..' not in rel.parts,'unsafe R12 package member'
  path=task.joinpath(*rel.parts)
  assert path.resolve().is_relative_to(task.resolve()),'R12 member escaped target'
  path.parent.mkdir(parents=True,exist_ok=True)
  with path.open('xb') as output:output.write(archive.extractfile(item).read())
for row in spec['files']:
 path=task/row['path']
 assert path.is_file() and path.stat().st_size==row['bytes'] and hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'],row['path']
registry=json.loads((task/'configs/RESUME_REGISTRY.json').read_text())
plan=list(__import__('csv').DictReader((task/'configs/EXECUTION_ORDER.csv').open()))
assert len(plan)==285 and registry['approved_reuse_prefix']==139
assert [r['job_key'] for r in registry['reused_jobs']]==[j['job_key'] for j in plan[:139]]
for name in ('cache','private'):
 link=task/name;source=old_task/name
 assert source.exists() and not link.exists() and not link.is_symlink()
 link.symlink_to(source,target_is_directory=True)
for name in ('TASK011B','TASK011C'):
 link=task.parent/name;source=old_task.parent/name
 assert source.exists() and not link.exists() and not link.is_symlink()
 link.symlink_to(source,target_is_directory=True)
for row in registry['reused_jobs']:
 source=pathlib.Path(row['source_stage'])
 for key in ('run_relative','ledger_relative'):
  link=task/row[key];target=source/row[key]
  assert target.is_dir() and not link.exists() and not link.is_symlink(),row[key]
  link.parent.mkdir(parents=True,exist_ok=True)
  link.symlink_to(target,target_is_directory=True)
for name in ('execution_ledger','runs','archive_receipts'):(task/name).mkdir(parents=True,exist_ok=True)
attempt=json.loads((task/'configs/ATTEMPT_IDENTITY.json').read_text())
assert attempt['attempt_id']==prep['attempt_id'] and attempt['shutdown_after_stage'] is False
assert not (task/'execution_ledger'/plan[139]['job_key']).exists(),'R6 failure must not be linked into R12 output'
value=dict(status='DEPLOYED_NO_MODEL_STARTED',root=str(root),task=str(task),files=len(spec['files']),
 reused_jobs=139,reused_complete=134,reused_initialization_failed=5,retry_job=plan[139]['job_key'],R6_history_preserved=True,shutdown=False,when_unix=time.time())
(root/'DEPLOYMENT.json').write_text(json.dumps(value,indent=2)+'\n')
print(json.dumps(value))
'''.replace("PREP", repr(prep)).replace("SPEC", repr(spec)).replace("R6ROOT", repr(r6_root))
    result = json.loads(remote(code, payload, timeout=300, python=PYTHON).decode("utf-8"))
    atomic(BASE / "DEPLOYMENT_FILES.json", spec)
    atomic(BASE / "DEPLOYMENT.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
