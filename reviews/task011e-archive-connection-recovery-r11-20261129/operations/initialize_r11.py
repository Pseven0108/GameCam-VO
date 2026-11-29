"""Create independent R11 code and transport candidates; never alter R10/R6."""
import hashlib
import json
from pathlib import Path
import shutil

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R10_20261129'
R6=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    target=BASE/'repo'
    if target.exists():raise FileExistsError('R11 candidate already exists')
    rows=[dict(path=p.relative_to(OLD/'repo').as_posix(),bytes=p.stat().st_size,sha256=digest(p))
          for p in sorted((OLD/'repo').rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
    shutil.copytree(OLD/'repo',target,ignore=shutil.ignore_patterns('__pycache__'))
    for row in rows:
        if digest(target/row['path'])!=row['sha256']:raise ValueError(row['path'])
    for name in ('reports','targets','progress','deliveries','receiver'):(BASE/name).mkdir(exist_ok=True)
    receiver_rows=[]
    for name in ('transport.py','archive_store.py','archive_worker.py','stream_snapshot_io.py',
                 'receiver_progress.py','heartbeat.py','receiver_service.py'):
        p=R6/name;shutil.copy2(p,BASE/'receiver'/name)
        receiver_rows.append(dict(path=str(p),sha256=digest(p)))
    (BASE/'R10_SOURCE_PRESERVATION.json').write_text(json.dumps(dict(status='PASS',files=rows,receiver_sources=receiver_rows),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status='ISOLATED_R11_CREATED',files=len(rows),receiver_files=len(receiver_rows))))

if __name__=='__main__':main()
