"""Serial bounded caching and 36 frozen Tracker conditions; stop on engineering failure."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import sys
import time
import numpy as np

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"
from run_wsl import command


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def put(path,value):
    with Path(path).open("x",encoding="utf-8") as f:json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def cache_admission(window,mode):
    folder=TASK/"cache"/window
    receipt=json.loads((folder/f"{mode}_RECEIPT_064.json").read_text(encoding="utf-8"))
    if receipt["frames"]!=64 or receipt["status"]!="COMPLETE":raise RuntimeError("Incomplete prior cache")
    manifest=json.loads((TASK/"data"/window/"INPUT_MANIFEST.json").read_text(encoding="utf-8"))
    for i,record in enumerate(receipt["records"]):
        path=folder/mode/f"{i:05d}.npz"
        if record["index"]!=i or record["rgb_id"]!=manifest["frames"][i]["rgb_id"] or sha(path)!=record["sha256"]:
            raise RuntimeError("Prior cache identity mismatch")
        with np.load(path,allow_pickle=False) as z:
            if any(not np.isfinite(z[k]).all() for k in z.files):raise RuntimeError("Nonfinite cache")
            if mode=="depth":
                if set(z.files)!={"native_depth","native_confidence","flip_depth","flip_confidence","tta_valid"}:
                    raise RuntimeError("Unexpected depth cache schema")
                if any(z[k].shape!=(360,640) for k in z.files) or z["tta_valid"].dtype!=np.bool_:
                    raise RuntimeError("Unexpected cache shape or mask dtype")
            elif set(z.files)!={"feature"}:raise RuntimeError("Unexpected FiT3D cache schema")
    return dict(window=window,mode=mode,frames=64,receipt_sha256=sha(folder/f"{mode}_RECEIPT_064.json"),
                seconds=receipt["seconds"],peak_allocated=receipt["peak_allocated"],peak_reserved=receipt["peak_reserved"])


def main():
    protocol=json.loads((TASK/"configs/PROTOCOL.json").read_text(encoding="utf-8"))
    cpu=json.loads((TASK/"reports/CPU_TEST_RESULTS.json").read_text(encoding="utf-8"))
    if not cpu["successful"] or cpu["cuda_initialized"]:raise RuntimeError("CPU admission incomplete")
    put(TASK/"reports/SCHEDULER_START.json",dict(time=datetime.datetime.now().astimezone().isoformat(),
        protocol_sha256=sha(TASK/"configs/PROTOCOL.json"),tracking_budget=36,caching_windows=3,automatic_retries=0))
    cache_checks=[]
    for w in protocol["windows"]:
        for mode in ["depth","features"]:
            if shutil.disk_usage(ROOT).free<11*1024**3:raise RuntimeError("Cache job disk safety margin")
            log=TASK/"reports"/f'CACHE_{w["window"]}_{mode}.log'
            print("CACHE_START",w["window"],mode,flush=True)
            with log.open("x",encoding="utf-8") as f:
                r=subprocess.run(command("observed_entry.py",["--window",w["window"],"--mode",mode]),stdout=f,stderr=subprocess.STDOUT)
            if r.returncode:
                put(TASK/"reports/STOPPED.json",dict(stage="CACHE",window=w["window"],mode=mode,exit_code=r.returncode,
                    successful_caches=cache_checks,tracking_attempts=0,automatic_retries=0))
                print("STOP_CACHE_ERROR",w["window"],mode,flush=True);raise SystemExit(r.returncode)
            cache_checks.append(cache_admission(w["window"],mode))
            print("CACHE_COMPLETE",w["window"],mode,flush=True)
    put(TASK/"reports/ALL_CACHES_ADMITTED.json",dict(checks=cache_checks,all_frames=192,model_forwards=576))
    completed=[]
    for spec in protocol["schedule"]:
        rid=spec["run_id"];out=TASK/"outputs"/rid;log=TASK/"reports"/("RUN_"+rid+".log")
        if out.exists() or log.exists():raise RuntimeError("Existing attempt never overwritten")
        for identity in [x for x in cache_checks if x["window"]==spec["window"]]:
            if sha(TASK/"cache"/spec["window"]/(identity["mode"]+"_RECEIPT_064.json"))!=identity["receipt_sha256"]:
                raise RuntimeError("Admitted shared cache receipt changed")
        put(TASK/"reports"/f'SLOT_{spec["sequence"]:02d}_START.json',dict(run=spec,time=datetime.datetime.now().astimezone().isoformat()))
        print("TRACK_START",spec["sequence"],"OF_36",rid,flush=True)
        start=time.monotonic()
        args=["--window",spec["window"],"--mode","track","--arm",spec["arm"],"--seed",str(spec["seed"]),"--attempt",spec["attempt"]]
        with log.open("x",encoding="utf-8") as f:r=subprocess.run(command("observed_entry.py",args),stdout=f,stderr=subprocess.STDOUT)
        if r.returncode:
            text=log.read_text(encoding="utf-8",errors="replace")
            native_failure=out/"ALGORITHM_FAILURE.json"
            if native_failure.exists() and "RuntimeError: Native Tracker did not initialize" in text and not any(x in text for x in ["CUDA error:","CUDA driver error:","out of memory"]):
                entry=dict(**spec,status="INITIALIZATION_NOT_COMPLETED",frames_scored=0,wall_seconds=time.monotonic()-start,
                           failure=json.loads(native_failure.read_text(encoding="utf-8")))
            else:
                put(TASK/"reports/STOPPED.json",dict(stage="TRACK",run=spec,exit_code=r.returncode,
                     completed=completed,attempted=len(completed)+1,unstarted=36-len(completed)-1,automatic_retries=0))
                print("STOP_ENGINEERING_FAILURE",rid,r.returncode,flush=True);raise SystemExit(r.returncode)
        else:
            e=json.loads((out/"COMPLETE.json").read_text(encoding="utf-8"))
            if (e["arm"],e["seed"],e["frames"],e["status"])!=(spec["arm"],spec["seed"],64,"COMPLETE") or sha(out/"trajectory.npz")!=e["trajectory_sha256"]:
                raise RuntimeError("Invalid full trajectory completion")
            entry=dict(**spec,status="COMPLETE",frames_scored=64,wall_seconds=time.monotonic()-start,trajectory_sha256=e["trajectory_sha256"])
        completed.append(entry)
        put(TASK/"reports"/f'SLOT_{spec["sequence"]:02d}_TERMINAL.json',entry)
        print("TRACK_TERMINAL",len(completed),"OF_36",entry["status"],rid,flush=True)
    put(TASK/"reports/SCHEDULE_COMPLETE.json",dict(status="ALL_36_CONDITIONS_TERMINAL",runs=completed,
        success=sum(x["status"]=="COMPLETE" for x in completed),algorithm_failure=sum(x["status"]!="COMPLETE" for x in completed),
        attempted=36,unstarted=0,automatic_retries=0,server_connections=0))
    print("ALL_36_CONDITIONS_TERMINAL",flush=True)


if __name__=="__main__":main()
