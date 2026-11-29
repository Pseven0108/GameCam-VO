"""User-authorized eight-attempt continuation; never overwrite or retry on error."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TASK = ROOT / "candidate"
sys.path.insert(0, str(ROOT))
from run_wsl import command


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024**2), b""):
            h.update(block)
    return h.hexdigest()


def put(path, value):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def validate_complete(spec):
    out = TASK / "outputs" / spec["run_id"]
    e = json.loads((out / "COMPLETE.json").read_text(encoding="utf-8"))
    if (e["status"], e["arm"], e["seed"], e["frames"]) != ("COMPLETE", spec["arm"], spec["seed"], 64):
        raise RuntimeError("Invalid completion identity: " + spec["run_id"])
    if e["trajectory_sha256"] != sha(out / "trajectory.npz"):
        raise RuntimeError("Trajectory SHA drift: " + spec["run_id"])
    return e


def planned_command(row):
    cmd = command(HERE.name + "/run_observed.py", ["--arm", row["arm"], "--seed", str(row["seed"]), "--attempt", row["attempt"]])
    cmd.insert(cmd.index("/usr/bin/env") + 1, "TORCH_SHOW_CPP_STACKTRACES=1")
    return cmd


def main():
    p = json.loads((HERE / "RESUME_PROTOCOL.json").read_text(encoding="utf-8"))
    if sha(TASK / "configs/PROTOCOL.json") != p["sealed_protocol_sha256"]:
        raise RuntimeError("Original frozen protocol changed")
    admission = json.loads((HERE / "reports/CPU_TEST_RESULTS.json").read_text(encoding="utf-8"))
    if not admission["successful"] or admission["cuda_initialized"]:
        raise RuntimeError("Resumption CPU admission incomplete")
    probe = json.loads((HERE / "diagnostics/expandable_true_001/RESULT.json").read_text(encoding="utf-8"))
    if probe["status"] != "PASS" or probe["allocator"] != "expandable_segments:True":
        raise RuntimeError("Unchanged allocator diagnostic not passed")
    for row in p["keep_completed"]:
        validate_complete(row)
    # Receipt is exclusive: invoking this schedule again cannot repeat successes.
    put(HERE / "reports/SCHEDULER_START.json", dict(start=datetime.datetime.now().astimezone().isoformat(),
         protocol_sha256=sha(HERE / "RESUME_PROTOCOL.json"), budget=8, previously_complete=4,
         allocator_unchanged=True, explicit_failed_attempt_reexecution_authorized=True))
    complete = []
    for row in p["schedule"]:
        log = HERE / "reports" / ("RUN_" + row["run_id"] + ".log")
        target = TASK / "outputs" / row["run_id"]
        if target.exists() or log.exists():
            raise RuntimeError("Existing attempt cannot be overwritten: " + row["run_id"])
        print("START", row["sequence"], row["run_id"], flush=True)
        put(HERE / "reports" / f'SLOT_{row["sequence"]:02d}_START.json',
            dict(run=row, completed=len(complete), started=datetime.datetime.now().astimezone().isoformat()))
        started = time.monotonic()
        with log.open("x", encoding="utf-8") as f:
            result = subprocess.run(planned_command(row), stdout=f, stderr=subprocess.STDOUT)
        if result.returncode:
            put(HERE / "reports/SCHEDULE_FAILED.json", dict(run=row, exit_code=result.returncode,
                 completed=complete, newly_attempted=len(complete)+1, seconds=time.monotonic()-started,
                 stopped_entire_schedule=True, automatic_retries=0, log=str(log)))
            print("STOP_FAILURE", row["run_id"], result.returncode, flush=True)
            raise SystemExit(result.returncode)
        e = validate_complete(row)
        entry = dict(**row, wall_seconds=time.monotonic()-started, trajectory_sha256=e["trajectory_sha256"])
        complete.append(entry)
        put(HERE / "reports" / f'SLOT_{row["sequence"]:02d}_COMPLETE.json', entry)
        print("DONE", len(complete), "OF_8", row["run_id"], round(entry["wall_seconds"], 2), flush=True)
    effective = p["keep_completed"] + complete
    put(HERE / "reports/SCHEDULE_COMPLETE.json", dict(status="ALL_12_CONDITIONS_COMPLETE", runs=effective,
         additional_complete=8, total_successful_conditions=12, lifetime_attempts=13,
         historical_failed_attempts=1, user_authorized_reexecutions=1, automatic_retries=0))
    print("ALL_12_CONDITIONS_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
