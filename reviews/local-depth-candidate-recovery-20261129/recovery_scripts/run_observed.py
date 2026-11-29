"""Invoke the sealed runner unchanged; collect external failure/memory evidence."""
import datetime
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--attempt", required=True)
    a = ap.parse_args()
    rid = f"{a.arm}_seed{a.seed}_{a.attempt}"
    out = HERE / "diagnostics" / rid
    out.mkdir(exist_ok=False)
    receipt = dict(run_id=rid, started=datetime.datetime.now().astimezone().isoformat(),
                   allocator=os.environ.get("PYTORCH_CUDA_ALLOC_CONF"),
                   runner_unchanged=True, no_tensor_value_or_execution_order_patch=True)
    def shell(name, cmd):
        p = subprocess.run(cmd, text=True, capture_output=True)
        (out / name).write_text(p.stdout + p.stderr)
    def put():
        (out / "OBSERVER_RECEIPT.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    shell("DMESG_BEFORE.txt", ["dmesg"])
    shell("NVIDIA_BEFORE.txt", ["/usr/lib/wsl/lib/nvidia-smi"])
    put()
    sys.path.insert(0, str(ROOT / "candidate/scripts"))
    import torch
    try:
        torch.cuda.memory._record_memory_history(max_entries=10000)
        sys.argv = [str(ROOT / "candidate/scripts/run_arm.py"), "--arm", a.arm,
                    "--seed", str(a.seed), "--attempt", a.attempt]
        runpy.run_path(sys.argv[0], run_name="__main__")
        receipt["status"] = "COMPLETE"
    except BaseException as e:
        receipt.update(status="FAILED", error=repr(e), traceback=traceback.format_exc())
        (out / "TRACEBACK.txt").write_text(receipt["traceback"])
        try:
            torch.cuda.memory._dump_snapshot(str(out / "ALLOCATOR_SNAPSHOT.pickle"))
        except BaseException as inner:
            receipt["snapshot_error"] = repr(inner)
        raise
    finally:
        receipt["finished"] = datetime.datetime.now().astimezone().isoformat()
        try:
            receipt.update(peak_allocated=torch.cuda.max_memory_allocated(),
                           peak_reserved=torch.cuda.max_memory_reserved(),
                           allocator_backend=torch.cuda.memory.get_allocator_backend())
            (out / "MEMORY_SUMMARY.txt").write_text(torch.cuda.memory_summary())
        except BaseException as inner:
            receipt["memory_summary_error"] = repr(inner)
        shell("DMESG_AFTER.txt", ["dmesg"])
        shell("NVIDIA_AFTER.txt", ["/usr/lib/wsl/lib/nvidia-smi"])
        put()


if __name__ == "__main__":
    main()
