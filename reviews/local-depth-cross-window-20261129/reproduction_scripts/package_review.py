"""Complete derived-evidence bundle; exclude raw input and shared prior binaries."""
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"
NAME="GAMECAM_LOCAL_DEPTH_CROSS_WINDOW_REVIEW.zip"


def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def cp(a,b):shutil.copytree(a,b,ignore=shutil.ignore_patterns("__pycache__","*.pyc",".git","*.jpg","*.jpeg"))


def main():
    r=json.loads((TASK/"reports/FINAL_DECISION.json").read_text(encoding="utf-8"))
    v=json.loads((TASK/"reports/INDEPENDENT_METRIC_VALIDATION.json").read_text(encoding="utf-8"))
    assert r["planned"]==36 and v["all_pass"]
    if shutil.disk_usage(ROOT).free<12*1024**3:raise RuntimeError("Packaging storage safety margin")
    delivery=ROOT/"deliveries";delivery.mkdir(exist_ok=False);stage=delivery/"expanded";stage.mkdir()
    shutil.copyfile(ROOT/"FINAL_REVIEW.md",stage/"FINAL_REVIEW.md")
    for name in ["src","scripts","tests","configs","reports","outputs","evaluation"]:cp(TASK/name,stage/"candidate"/name)
    for w in json.loads((TASK/"configs/PROTOCOL.json").read_text())["windows"]:
        target=stage/"input_manifests";target.mkdir(exist_ok=True)
        shutil.copyfile(TASK/"data"/w["window"]/"INPUT_MANIFEST.json",target/(w["window"]+".json"))
        target=stage/"prior_cache_receipts"/w["window"];target.mkdir(parents=True)
        for p in (TASK/"cache"/w["window"]).glob("*.json"):shutil.copyfile(p,target/p.name)
    cp(ROOT/"upstream/DROID-W",stage/"frozen_droid_w_source")
    cp(ROOT.parent/"GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/native",stage/"reference_native_extension_source")
    shutil.copyfile(ROOT.parent/"GameCam-VO-TASK011B/experiments/TASK011B/CADP_DR_EXPERIMENTAL_BRANCH/controller.py",stage/"reference_a5_controller.py")
    scripts=stage/"reproduction_scripts";scripts.mkdir()
    for p in ROOT.glob("*.py"):shutil.copyfile(p,scripts/p.name)
    (stage/"PACKAGE_CONTENTS.md").write_text(
        "# Cross-window review\n\nStart at FINAL_REVIEW.md, candidate/configs/PROTOCOL.json and candidate/evaluation/final/ALL_36_CONDITION_STATUS.csv. "
        "All36 planned conditions are accounted for, including initialization failures or unscorable exports if present. "
        "Includes every produced final trajectory, native keyframe/frontend state, raw BA log, auxiliary NPZ proposal, seed, configuration, "
        "diagnostic, cache receipt, source, CPU test and independent metric verification. "
        "The three windows are new to the two candidates; not claimed to be fully blind to all historical baselines. "
        "Excludes raw RGB/GT, model weights, feature/depth prior caches, compiled extensions, environment files and credentials. "
        "Their identities and coordinate contracts remain in the manifests. Original Day004 results and remote runs remain untouched.\n",
        encoding="utf-8")
    patterns=[re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})"),
              re.compile(rb"-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----"),
              re.compile(rb"[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+",re.I)]
    forbidden={".pth",".pt",".ckpt",".safetensors",".so",".dll",".exe",".whl",".jpg",".jpeg"}
    texts={".py",".md",".json",".jsonl",".csv",".txt",".log",".yaml",".yml",".cu",".cuh",".cpp",".h",".sh",".diff"}
    rows=[];scanned=0
    for p in sorted(stage.rglob("*")):
        if not p.is_file():continue
        if p.suffix.lower() in forbidden:raise RuntimeError("Disallowed raw/binary asset")
        if p.suffix.lower() in texts:
            scanned+=1
            if any(x.search(p.read_bytes()) for x in patterns):raise RuntimeError("Credential pattern in "+str(p.relative_to(stage)))
        rows.append(dict(path=p.relative_to(stage).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    with (stage/"SHA256_MANIFEST.csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["path","bytes","sha256"]);w.writeheader();w.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for p in sorted(stage.rglob("*")):
            if p.is_file():z.write(p,p.relative_to(stage).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise RuntimeError("ZIP CRC mismatch")
        for row in rows:
            data=z.read(row["path"])
            if len(data)!=row["bytes"] or hashlib.sha256(data).hexdigest()!=row["sha256"]:raise RuntimeError("Internal SHA mismatch")
    record=dict(archive=NAME,bytes=archive.stat().st_size,sha256=sha(archive),members=len(rows)+1,internal_sha256_pass=len(rows),
                crc_pass=True,scanned_text_files=scanned,credential_matches=0,planned=36,complete=r["complete"],scored=r["scored"],
                algorithm_failures=r["algorithm_failure"],uniform_runtime_policy=True,server_connections=0)
    (delivery/"PACKAGE_VERIFICATION.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
    (delivery/(NAME+".sha256")).write_text(record["sha256"]+"  "+NAME+"\n",encoding="ascii")
    print(json.dumps(record),flush=True)


if __name__=="__main__":main()
