"""Seal all fifteen attempts and recovery evidence; never alter the earlier review."""
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TASK=ROOT/"candidate"
NAME="GAMECAM_LOCAL_DEPTH_CANDIDATE_RECOVERY_REVIEW.zip"


def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def copytree(a,b):
    shutil.copytree(a,b,ignore=shutil.ignore_patterns("__pycache__","*.pyc",".git","*.jpg","*.jpeg"))


def main():
    done=json.loads((HERE/"reports/FINAL_SCHEDULE_COMPLETE.json").read_text(encoding="utf-8"))
    validation=json.loads((HERE/"reports/INDEPENDENT_VALIDATION.json").read_text(encoding="utf-8"))
    assert done["successes"]==12 and done["lifetime_attempts"]==15 and validation["all_pass"]
    assert validation["protected_unchanged"]==1245
    if shutil.disk_usage(HERE).free<12*1024**3:raise RuntimeError("Packaging safety margin")
    delivery=HERE/"deliveries";stage=delivery/"expanded";stage.mkdir(exist_ok=False)
    shutil.copyfile(HERE/"FINAL_REVIEW.md",stage/"FINAL_REVIEW.md")
    shutil.copyfile(HERE/"FAILURE_CAUSE_FINAL.md",stage/"FAILURE_CAUSE_FINAL.md")
    for name in ["reports","diagnostics","evaluation","tests"]:copytree(HERE/name,stage/name)
    for p in HERE.glob("*.json"):shutil.copyfile(p,stage/p.name)
    scripts=stage/"recovery_scripts";scripts.mkdir()
    for p in HERE.glob("*.py"):shutil.copyfile(p,scripts/p.name)
    for name in ["scripts","src","tests","configs","reports","outputs","evaluation"]:
        copytree(TASK/name,stage/"candidate"/name)
    shutil.copyfile(TASK/"FINAL_REVIEW.md",stage/"candidate/HISTORICAL_PARTIAL_REVIEW.md")
    copytree(ROOT/"upstream/DROID-W",stage/"frozen_droid_w_source")
    original=stage/"sealed_original_orchestration";original.mkdir()
    for p in ROOT.glob("*.py"):shutil.copyfile(p,original/p.name)
    # Include immutable source dependencies required to understand this candidate,
    # excluding built extensions and their binary dependencies.
    copytree(ROOT.parent/"GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/native",stage/"reference_native_extension_source")
    controller=ROOT.parent/"GameCam-VO-TASK011B/experiments/TASK011B/CADP_DR_EXPERIMENTAL_BRANCH/controller.py"
    shutil.copyfile(controller,stage/"reference_a5_controller.py")
    (stage/"PACKAGE_CONTENTS.md").write_text(
        "# Review entry point\n\nStart at FINAL_REVIEW.md and FAILURE_CAUSE_FINAL.md. "
        "This package includes12 completed64-frame trajectories, all3 preserved failed attempts, "
        "all auxiliary NPZ proposals, native frontend/keyframe states, scalar events, source, configurations, "
        "seeds, root-cause C++ traces, allocator snapshots, dmesg, CPU tests and independently recalculated metrics.\n\n"
        "candidate/reports and candidate/evaluation contain the unmodified historical stopped-stage records. "
        "Those records describe the historical4-success/1-failure state only. "
        "The authoritative resumed status is reports/FINAL_SCHEDULE_COMPLETE.json and evaluation/full/RESULTS.json. "
        "An unexecuted earlier evaluator adaptation is retained for audit history; final scoring used recovery_scripts/evaluate_final.py.\n\n"
        "Raw RGB/GT, cached network predictions, weights, compiled extensions, environment binaries and credentials are excluded. "
        "Memory snapshots are allocator metadata, not model state or tensor values. "
        "Input identities are preserved in the freeze manifests. GPU cache-residency controls are disclosed as execution deviations.\n",
        encoding="utf-8")
    patterns=[re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})"),
              re.compile(rb"-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----"),
              re.compile(rb"[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+",re.I)]
    forbidden={".pth",".pt",".ckpt",".safetensors",".so",".dll",".exe",".whl",".jpg",".jpeg"}
    text={".py",".md",".json",".jsonl",".csv",".txt",".log",".yaml",".yml",".cu",".cuh",".cpp",".h",".sh",".diff"}
    rows=[];scanned=0
    for p in sorted(stage.rglob("*")):
        if not p.is_file():continue
        if p.suffix.lower() in forbidden:raise RuntimeError("Disallowed raw/binary asset: "+str(p))
        if p.suffix.lower() in text:
            scanned+=1
            if any(x.search(p.read_bytes()) for x in patterns):raise RuntimeError("Credential scan blocked "+str(p.relative_to(stage)))
        rows.append(dict(path=p.relative_to(stage).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    with (stage/"SHA256_MANIFEST.csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["path","bytes","sha256"]);w.writeheader();w.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for p in sorted(stage.rglob("*")):
            if p.is_file():z.write(p,p.relative_to(stage).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise RuntimeError("ZIP CRC mismatch")
        for r in rows:
            b=z.read(r["path"])
            if len(b)!=r["bytes"] or hashlib.sha256(b).hexdigest()!=r["sha256"]:raise RuntimeError("Internal SHA mismatch")
        members=len(z.namelist())
    record=dict(archive=NAME,bytes=archive.stat().st_size,sha256=sha(archive),members=members,
                internal_sha256_pass=len(rows),crc_pass=True,text_files_scanned=scanned,credential_matches=0,
                complete_conditions=12,lifetime_attempts=15,preserved_failed=3,previous_successes_reused=4,
                new_successes=8,server_connections=0,production_edits=0,allocator_deviation_disclosed=True)
    (delivery/"PACKAGE_VERIFICATION.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    (delivery/(NAME+".sha256")).write_text(record["sha256"]+"  "+NAME+"\n",encoding="ascii")
    print(json.dumps(record),flush=True)


if __name__=="__main__":main()
