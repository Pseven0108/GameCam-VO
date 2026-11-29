"""Fresh local WSL process for each bounded diagnostic; no permanent settings."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from run_wsl import command


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--allocator", choices=["true", "false"], required=True)
    ap.add_argument("--cycles", type=int, default=10)
    a = ap.parse_args()
    cmd = command(HERE.name + "/gpu_probe.py", ["--id", a.id, "--cycles", str(a.cycles)])
    cmd = [x.replace("expandable_segments:True", "expandable_segments:" + a.allocator.title()) for x in cmd]
    cmd.insert(cmd.index("/usr/bin/env") + 1, "TORCH_SHOW_CPP_STACKTRACES=1")
    cmd.insert(cmd.index("/usr/bin/env") + 1, "CUDA_MODULE_LOADING=LAZY")
    # LAZY is the installed default; explicitly record it for this diagnostic.
    log = HERE / "diagnostics" / (a.id + ".log")
    with log.open("x", encoding="utf-8") as f:
        result = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
    path = HERE / "diagnostics" / a.id / "RESULT.json"
    print(path.read_text() if path.exists() else "NO_RESULT_RECEIPT")
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
