"""Bounded synthetic allocator/correlation-cat diagnostic, no model or native BA."""
import argparse
import datetime
import gc
import json
import os
from pathlib import Path
import subprocess
import time
import traceback


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--cycles", type=int, default=10)
    a = ap.parse_args()
    out = Path(__file__).resolve().parent / "diagnostics" / a.id
    out.mkdir(exist_ok=False)
    record = dict(start=datetime.datetime.now().astimezone().isoformat(),
                  allocator=os.environ.get("PYTORCH_CUDA_ALLOC_CONF"),
                  no_model=True, no_native_ba=True, seed_independent=True, cycles=[])
    def save():
        (out / "RESULT.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    def shell(name, command):
        r = subprocess.run(command, capture_output=True, text=True)
        (out / name).write_text(r.stdout + r.stderr)
    shell("DMESG_BEFORE.txt", ["dmesg"])
    shell("NVIDIA_BEFORE.txt", ["/usr/lib/wsl/lib/nvidia-smi"])
    started = time.perf_counter()
    try:
        import torch
        record.update(torch=torch.__version__, cuda=torch.version.cuda,
                      gpu=torch.cuda.get_device_name(), capability=torch.cuda.get_device_capability(),
                      initial_memory_free_total=list(torch.cuda.mem_get_info()))
        if record["initial_memory_free_total"][0] < 5.7 * 1024**3:
            raise RuntimeError("Preflight: less than frozen 5.7 GiB free; other apps untouched")
        torch.cuda.memory._record_memory_history(max_entries=10000)
        # Cat uses the native correlation dtype and exact per-edge volume shape.
        # Absolute live tensor cap is below the observed successful real-run peak.
        hold = [torch.full((128 * 1024**2,), i % 251, device="cuda", dtype=torch.uint8)
                for i in range(8)]
        for cycle in range(a.cycles):
            for edges in [40, 60, 70, 50, 76, 30, 68]:
                lhs = torch.full((edges, 45, 80, 45, 80), 0.25, device="cuda", dtype=torch.float16)
                rhs = torch.full((4, 45, 80, 45, 80), 0.5, device="cuda", dtype=torch.float16)
                joined = torch.cat((lhs, rhs), dim=0)
                torch.cuda.synchronize()
                assert bool((joined[-1] == 0.5).all())
                allocated = torch.cuda.memory_allocated()
                reserved = torch.cuda.memory_reserved()
                record["cycles"].append(dict(cycle=cycle, edges=edges, allocated=allocated,
                                             reserved=reserved, free_total=list(torch.cuda.mem_get_info())))
                print("CAT", cycle, edges, allocated, reserved, flush=True)
                if allocated > 5.31 * 1024**3:
                    raise RuntimeError("Synthetic live-memory cap exceeded")
                del lhs, rhs, joined
            save()
        del hold
        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.synchronize()
        record.update(status="PASS", peak_allocated=torch.cuda.max_memory_allocated(),
                      peak_reserved=torch.cuda.max_memory_reserved())
    except BaseException as e:
        record.update(status="FAILED", error=repr(e), traceback=traceback.format_exc())
        (out / "TRACEBACK.txt").write_text(record["traceback"])
        traceback.print_exc()
        try:
            torch.cuda.memory._dump_snapshot(str(out / "ALLOCATOR_SNAPSHOT.pickle"))
        except BaseException as inner:
            record["snapshot_error"] = repr(inner)
    finally:
        record["seconds"] = time.perf_counter() - started
        shell("DMESG_AFTER.txt", ["dmesg"])
        shell("NVIDIA_AFTER.txt", ["/usr/lib/wsl/lib/nvidia-smi"])
        save()
    print(json.dumps({k:v for k,v in record.items() if k not in {"cycles", "traceback"}}, indent=2), flush=True)
    return 0 if record["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
