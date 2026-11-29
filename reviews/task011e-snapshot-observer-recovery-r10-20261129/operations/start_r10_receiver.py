"""Start the R10-local CPU archive receiver without touching the R6 service."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time

import psutil

BASE = pathlib.Path(__file__).resolve().parent
R6 = BASE.parent / "TASK011E_ARCHIVE_RECOVERY_R6_20261129"
RECEIVER = R6 / "receiver_service.py"


def main() -> None:
    target_path = BASE / "targets/R10.json"
    target = json.loads(target_path.read_text(encoding="utf-8"))
    deployment = json.loads((BASE / "DEPLOYMENT.json").read_text(encoding="utf-8"))
    identity = json.loads((BASE / "R10_PREPARATION.json").read_text(encoding="utf-8"))
    if deployment.get("status") != "DEPLOYED_NO_MODEL_STARTED":
        raise RuntimeError("R10 deployment is not ready")
    if target["attempt_id"] != identity["attempt_id"] or target["remote_task"] != deployment["task"]:
        raise RuntimeError("R10 receiver target identity mismatch")
    if (BASE / "R10_RECEIVER_START.json").exists():
        raise FileExistsError("R10 receiver already has a start receipt")
    if not RECEIVER.is_file() or not pathlib.Path(target["local_archive"]).is_dir():
        raise FileNotFoundError("R10 receiver executable or archive directory missing")
    for proc in psutil.process_iter(["cmdline"]):
        try:
            cmd = " ".join(proc.info.get("cmdline") or [])
            if str(RECEIVER) in cmd and str(target_path) in cmd:
                raise RuntimeError("An R10 receiver for this target is already running")
        except psutil.Error:
            continue

    stdout = BASE / "R10_RECEIVER.stdout.log"
    stderr = BASE / "R10_RECEIVER.stderr.log"
    with stdout.open("xb") as out, stderr.open("xb") as err:
        creationflags = 0
        if os.name == "nt":
            creationflags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        process = subprocess.Popen(
            [sys.executable, "-B", str(RECEIVER), "--target", str(target_path)],
            cwd=R6, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
            creationflags=creationflags,
        )
    value = dict(status="STARTED", pid=process.pid, started_unix=time.time(),
                 target=str(target_path), receiver_id=target["receiver_id"],
                 attempt_id=target["attempt_id"], GPU_jobs_started=0, shutdown=False)
    (BASE / "R10_RECEIVER_START.json").write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(value, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
