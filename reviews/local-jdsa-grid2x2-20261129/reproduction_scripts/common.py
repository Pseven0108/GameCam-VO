"""Independent grid-complexity study utilities. No model imports."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASK = ROOT / 'candidate'
CROSS = ROOT.parent / 'GameCam-VO-DEPTH-CROSS-WINDOW-20261129'
REPEAT = ROOT.parent / 'GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129'

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()

def put(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)

def csvout(path, rows):
    if not rows:
        return
    with Path(path).open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)

def windows_path(value):
    return Path(str(value).replace('/mnt/d/', 'D:/').replace('D:\\', 'D:/'))

def linux_path(value):
    return str(value).replace('D:\\', '/mnt/d/').replace('D:/', '/mnt/d/').replace('\\', '/')
