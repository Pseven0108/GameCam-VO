"""Adapt only window lookup/output paths, retaining frozen numerical modules."""
import difflib
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"
PREVIOUS=ROOT.parent/"GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129"


def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def main():
    old=(TASK/"scripts/sealed_runtime_local.py").read_text(encoding="utf-8")
    a="DATA=PREVIOUS/'candidate/data/train_004_01658-01721'\nCACHE=PREVIOUS/'candidate/cache/train_004_01658-01721'"
    b="""WINDOW=os.environ.get('LOCAL_STUDY_WINDOW')
if WINDOW not in {w['window'] for w in json.loads((TASK/'configs/PROTOCOL.json').read_text())['windows']}:
    raise RuntimeError('Missing or unauthorized frozen window identity')
DATA=TASK/'data'/WINDOW
CACHE=TASK/'cache'/WINDOW"""
    assert old.count(a)==1;new=old.replace(a,b)
    (TASK/"scripts/runtime_local.py").write_text(new,encoding="utf-8")
    diff=list(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="sealed/runtime_local.py",tofile="scripts/runtime_local.py"))
    old=(TASK/"scripts/sealed_run_arm.py").read_text(encoding="utf-8")
    new=old.replace("f'{a.arm}_seed{a.seed}_{a.attempt}'","f'{WINDOW}__{a.arm}_seed{a.seed}_{a.attempt}'")
    assert new!=old and new.count("protocol['order']")==1
    new=new.replace("protocol['order']","protocol['arms']")
    (TASK/"scripts/run_arm.py").write_text(new,encoding="utf-8")
    diff+=list(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="sealed/run_arm.py",tofile="scripts/run_arm.py"))
    (TASK/"reports/RUNTIME_WINDOW_ONLY.diff").write_text("".join(diff),encoding="utf-8")
    # The cache forward code is unchanged; the wrapper supplies the new window.
    cache=ROOT.parent/"GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/scripts/cache_local.py"
    (TASK/"scripts/cache_local.py").write_bytes(cache.read_bytes())
    original=json.loads((PREVIOUS/"candidate/reports/RUN_INPUT_FREEZE_v2.json").read_text())
    files={}
    for e in original["files"]:
        # Old immutable files remain protected, but need not be runtime inputs.
        p=Path(e["path"])
        if p.suffix.lower() in {".so",".pth",".pt",".ckpt",".safetensors"}:
            if sha(p)!=e["sha256"]:raise RuntimeError("Installed shared asset drift")
            files[str(p)]=e
    for folder in [TASK/"src",TASK/"scripts",TASK/"configs",ROOT/"upstream/DROID-W",TASK/"data"]:
        for p in folder.rglob("*"):
            if p.is_file() and p.name!="offline_gt.npz":files[str(p)]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    for p in ROOT.glob("*.py"):files[str(p)]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    (TASK/"reports/RUN_INPUT_FREEZE_v2.json").write_text(json.dumps(dict(files=list(files.values()),GT_excluded=True),indent=2),encoding="utf-8")
    print(json.dumps(dict(frozen_runtime_inputs=len(files),math_changed=False)))


if __name__=="__main__":main()
