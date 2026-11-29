"""Continue only after diagnosed VMM-residency failure; algorithm stays sealed."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TASK = ROOT / "candidate"
sys.path.insert(0, str(HERE))
from resume_schedule import put, sha, validate_complete, planned_command as original_command


def fixed_command(row):
    cmd = original_command(row)
    return [x.replace("PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True",
                      "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False") for x in cmd]


def prepare():
    old = json.loads((HERE / "RESUME_PROTOCOL.json").read_text(encoding="utf-8"))
    failed = json.loads((HERE / "reports/SCHEDULE_FAILED.json").read_text(encoding="utf-8"))
    assert failed["run"]["run_id"] == "A5_HI_GRID_JDSA_seed44_002" and not failed["completed"]
    witness = HERE / "diagnostics/A5_HI_GRID_JDSA_seed44_002"
    error = json.loads((witness / "OBSERVER_RECEIPT.json").read_text(encoding="utf-8"))
    assert "ExpandableSegment" in error["error"] and "setAccess" in error["error"]
    assert "dxgkio_make_resident: Ioctl failed: -12" in (witness / "DMESG_AFTER.txt").read_text(encoding="utf-8")
    rows = [dict(r) for r in old["schedule"]]
    rows[0].update(attempt="003", run_id="A5_HI_GRID_JDSA_seed44_003",
                   replaces_failed_attempts=["A5_HI_GRID_JDSA_seed44_001", "A5_HI_GRID_JDSA_seed44_002"])
    rows[0].pop("replaces_failed_attempt", None)
    put(HERE / "ALLOCATOR_FIX_PROTOCOL.json", dict(
        authorization=old["authorization"], sealed_protocol_sha256=old["sealed_protocol_sha256"],
        keep_completed=old["keep_completed"], schedule=rows, additional_successful_conditions=8,
        diagnosis="cuMemSetAccess in expandable-segment allocator failed; same failure-time dxgkio_make_resident returned -12 (ENOMEM)",
        fix="Per-process PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False; no permanent or driver changes",
        algorithm_parameters_unchanged=True, code_extensions_unchanged=True, precision_unchanged=True,
        source_run_command_unchanged=True, allocator_only_execution_deviation=True,
        historical_failures_retained=2, no_completed_run_reexecution=True,
        stop="Any failure in this repaired schedule stops all remaining runs; no loop retry or skipping.",
        inference_limit="Seed43 used expandable segments; Seeds44/45 use the standard native allocator. All four arms within each seed share the same allocator. No bitwise equivalence claimed."))
    print("ALLOCATOR_FIX_PROTOCOL_PREPARED", flush=True)


def main():
    p = json.loads((HERE / "ALLOCATOR_FIX_PROTOCOL.json").read_text(encoding="utf-8"))
    if sha(TASK / "configs/PROTOCOL.json") != p["sealed_protocol_sha256"]:
        raise RuntimeError("Frozen original protocol drift")
    test = json.loads((HERE / "reports/CPU_TEST_RESULTS_ALLOCATOR_FIX.json").read_text(encoding="utf-8"))
    if not test["successful"] or test["cuda_initialized"]:
        raise RuntimeError("Allocator fix continuation tests incomplete")
    probe = json.loads((HERE / "diagnostics/expandable_false_001/RESULT.json").read_text(encoding="utf-8"))
    if probe["status"] != "PASS" or probe["allocator"] != "expandable_segments:False":
        raise RuntimeError("Fixed allocator probe incomplete")
    for row in p["keep_completed"]:
        validate_complete(row)
    put(HERE / "reports/ALLOCATOR_FIX_SCHEDULER_START.json", dict(
        time=datetime.datetime.now().astimezone().isoformat(), protocol_sha256=sha(HERE / "ALLOCATOR_FIX_PROTOCOL.json"),
        original_user_recovery_authorization=True, allocator="expandable_segments:False", additional_conditions=8))
    complete = []
    for row in p["schedule"]:
        log = HERE / "reports" / ("RUN_" + row["run_id"] + ".log")
        if log.exists() or (TASK / "outputs" / row["run_id"]).exists():
            raise RuntimeError("Existing attempt must not be overwritten")
        print("START_FIXED_ALLOCATOR", row["sequence"], row["run_id"], flush=True)
        put(HERE / "reports" / f'FIX_SLOT_{row["sequence"]:02d}_START.json', dict(
            run=row, completed=len(complete), time=datetime.datetime.now().astimezone().isoformat()))
        started = time.monotonic()
        with log.open("x", encoding="utf-8") as f:
            result = subprocess.run(fixed_command(row), stdout=f, stderr=subprocess.STDOUT)
        if result.returncode:
            put(HERE / "reports/ALLOCATOR_FIX_SCHEDULE_FAILED.json", dict(
                run=row, exit_code=result.returncode, completed=complete, automatic_retries=0,
                stopped_entire_schedule=True, log=str(log)))
            print("STOP_FAILURE_AFTER_FIX", row["run_id"], result.returncode, flush=True)
            raise SystemExit(result.returncode)
        e = validate_complete(row)
        entry = dict(**row, wall_seconds=time.monotonic()-started, trajectory_sha256=e["trajectory_sha256"])
        complete.append(entry)
        put(HERE / "reports" / f'FIX_SLOT_{row["sequence"]:02d}_COMPLETE.json', entry)
        print("DONE_FIXED_ALLOCATOR", len(complete), "OF_8", row["run_id"], round(entry["wall_seconds"],2), flush=True)
    put(HERE / "reports/ALLOCATOR_FIX_SCHEDULE_COMPLETE.json", dict(
        status="ALL_12_CONDITIONS_COMPLETE", runs=p["keep_completed"]+complete,
        newly_completed=8, previous_complete_reused=4, lifetime_attempts=14,
        successful_conditions=12, failed_attempts_preserved=2, automatic_retries=0,
        recovery_reexecutions_under_user_authorization=2, allocator_deviation=p["inference_limit"]))
    print("ALL_12_CONDITIONS_COMPLETE", flush=True)


if __name__ == "__main__":
    prepare() if sys.argv[1:] == ["prepare"] else main()
