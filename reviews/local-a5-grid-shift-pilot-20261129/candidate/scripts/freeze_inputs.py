"""Freeze the prospective candidate, unchanged controls and inference inputs."""
from pathlib import Path
import hashlib
import json
import shutil
ROOT=Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
BASE=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128'

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(8*1024**2),b''):h.update(block)
    return h.hexdigest()

def main():
    out=TASK/'reports/RUN_INPUT_FREEZE.json'
    if out.exists():raise FileExistsError(out)
    old=json.loads((BASE/'candidate/reports/RUN_INPUT_FREEZE_JDSA.json').read_text())
    paths={Path(e['path']) for e in old['files']}
    for e in old['files']:
        if sha(e['path'])!=e['sha256']:raise RuntimeError('Sealed input drift: '+e['path'])
    paths.update(p for folder in ['scripts','src','configs','tests'] for p in (TASK/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    paths.add(ROOT/'bootstrap_candidate.py')
    records=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(paths)]
    receipt=dict(protocol_sha256=sha(TASK/'configs/PROTOCOL.json'),files=records,
        new_run_budget=1,remote_connections=0,free_GiB=shutil.disk_usage(ROOT).free/1024**3,
        inherited_control_freeze=sha(BASE/'candidate/reports/RUN_INPUT_FREEZE_JDSA.json'))
    out.open('x').write(json.dumps(receipt,indent=2)+'\n')
    print('FREEZE_PASS',len(records),'FILES')
if __name__=='__main__':main()
