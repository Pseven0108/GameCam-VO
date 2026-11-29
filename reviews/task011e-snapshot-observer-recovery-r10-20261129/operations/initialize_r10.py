"""Create an isolated R10 candidate; never edit any previous Attempt."""
import hashlib
import json
from pathlib import Path
import shutil

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

if __name__=='__main__':
    source=OLD/'repo';target=BASE/'repo'
    if target.exists():raise FileExistsError('R10 candidate already initialized')
    rows=[dict(path=p.relative_to(source).as_posix(),bytes=p.stat().st_size,sha256=digest(p))
          for p in sorted(source.rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
    shutil.copytree(source,target,ignore=shutil.ignore_patterns('__pycache__'))
    for row in rows:
        if digest(target/row['path'])!=row['sha256']:raise RuntimeError(row['path'])
    for folder in ('reports','targets','progress','deliveries'): (BASE/folder).mkdir(exist_ok=True)
    (BASE/'R9_SOURCE_PRESERVATION.json').write_text(json.dumps(dict(status='PASS',source=str(source),
        files=rows,source_modified=False),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status='ISOLATED_R10_CANDIDATE_CREATED',files=len(rows))))
