"""Uniform storage budget and read-only external diagnostics for every GPU job."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import traceback

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--window",required=True);ap.add_argument("--mode",choices=["depth","features","track"],required=True)
    ap.add_argument("--arm");ap.add_argument("--seed",type=int);ap.add_argument("--attempt",default="001");a=ap.parse_args()
    protocol=json.loads((TASK/"configs/PROTOCOL.json").read_text())
    if a.window not in {w["window"] for w in protocol["windows"]}:raise RuntimeError("Unapproved window")
    os.environ["LOCAL_STUDY_WINDOW"]=a.window
    name=(f"{a.window}__{a.arm}_seed{a.seed}_{a.attempt}" if a.mode=="track" else f"CACHE_{a.window}_{a.mode}_{a.attempt}")
    out=TASK/"reports/diagnostics"/name;out.mkdir(parents=True,exist_ok=False)
    def shell(label,cmd):
        r=subprocess.run(cmd,capture_output=True,text=True);(out/label).write_text(r.stdout+r.stderr)
    def put(): (out/"RECEIPT.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    receipt=dict(job=name,window=a.window,mode=a.mode,started=datetime.datetime.now().astimezone().isoformat(),
                 allocator=os.environ.get("PYTORCH_CUDA_ALLOC_CONF"),fraction=.8,source_parameters_unchanged=True)
    shell("DMESG_BEFORE.txt",["dmesg"]);shell("NVIDIA_BEFORE.txt",["/usr/lib/wsl/lib/nvidia-smi"]);put()
    if a.mode!="track":
        freeze=json.loads((TASK/"reports/RUN_INPUT_FREEZE_v2.json").read_text())
        for entry in freeze["files"]:
            path=Path(entry["path"].replace("D:\\","/mnt/d/").replace("D:/","/mnt/d/").replace("\\","/"))
            h=hashlib.sha256()
            with path.open("rb") as f:
                for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
            if h.hexdigest()!=entry["sha256"]:raise RuntimeError("Frozen cache input drift: "+str(path))
    import torch
    free,total=torch.cuda.mem_get_info()
    if free<5.7*1024**3:raise RuntimeError("Current local free VRAM below frozen admission; other apps untouched")
    torch.cuda.set_per_process_memory_fraction(.8)
    torch.cuda.memory._record_memory_history(max_entries=10000)
    sys.path.insert(0,str(TASK/"scripts"))
    if a.mode=="track":
        if a.arm not in protocol["arms"] or a.seed not in protocol["seeds"]:raise RuntimeError("Unapproved condition")
        script=TASK/"scripts/run_arm.py";sys.argv=[str(script),"--arm",a.arm,"--seed",str(a.seed),"--attempt",a.attempt]
    else:
        script=TASK/"scripts/cache_local.py";sys.argv=[str(script),"--mode",a.mode,"--limit","64"]
    try:
        runpy.run_path(str(script),run_name="__main__");receipt["status"]="COMPLETE"
    except BaseException as e:
        receipt.update(status="FAILED",error=repr(e),traceback=traceback.format_exc())
        try:torch.cuda.memory._dump_snapshot(str(out/"ALLOCATOR_SNAPSHOT.pickle"))
        except BaseException as inner:receipt["snapshot_error"]=repr(inner)
        raise
    finally:
        receipt.update(finished=datetime.datetime.now().astimezone().isoformat(),peak_allocated=torch.cuda.max_memory_allocated(),
                       peak_reserved=torch.cuda.max_memory_reserved(),gpu=torch.cuda.get_device_name(),torch=torch.__version__,cuda=torch.version.cuda)
        (out/"MEMORY_SUMMARY.txt").write_text(torch.cuda.memory_summary())
        shell("DMESG_AFTER.txt",["dmesg"]);shell("NVIDIA_AFTER.txt",["/usr/lib/wsl/lib/nvidia-smi"]);put()


if __name__=="__main__":main()
