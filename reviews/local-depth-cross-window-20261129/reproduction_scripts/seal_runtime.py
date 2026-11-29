"""Final pre-run freeze, including the launcher and data admission checks."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"


def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


old=TASK/"reports/RUN_INPUT_FREEZE_v2.json"
shutil.copyfile(old,TASK/"reports/RUN_INPUT_FREEZE_PRE_FINAL.json")
files={e["path"]:e for e in json.loads(old.read_text(encoding="utf-8"))["files"]}
for p in ROOT.glob("*.py"):files[str(p)]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
old.write_text(json.dumps(dict(files=list(files.values()),GT_excluded=True,
    protocol_sha256=sha(TASK/"configs/PROTOCOL.json"),final_pre_run_freeze=True),indent=2),encoding="utf-8")
print(json.dumps(dict(frozen_inputs=len(files),free_disk=shutil.disk_usage(ROOT).free)))
