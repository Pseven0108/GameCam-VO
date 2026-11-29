"""Append-only resumption authorization and evidence, preserving the sealed study."""
import datetime
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TASK = ROOT / "candidate"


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


def main():
    for name in ["reports", "diagnostics", "evaluation", "tests", "deliveries"]:
        (HERE / name).mkdir(exist_ok=True)
    paths = {}
    for name in ["PROTECTED_BEFORE.json", "RUN_INPUT_FREEZE_v2.json"]:
        for e in json.loads((TASK / "reports" / name).read_text())["files"]:
            path = Path(e["path"])
            if not path.is_file() or path.stat().st_size != e["bytes"] or sha(path) != e["sha256"]:
                raise RuntimeError("Historical input drift: " + str(path))
            paths[str(path)] = e
    for folder in [TASK, ROOT / "upstream"]:
        for path in folder.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                paths[str(path)] = dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path))
    for path in ROOT.glob("*.py"):
        paths[str(path)] = dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path))
    put(HERE / "reports/PRESERVATION_BEFORE.json", dict(files=list(paths.values()), count=len(paths)))
    p = TASK / "configs/PROTOCOL.json"
    old = json.loads(p.read_text())
    complete = []
    for row in old["schedule"][:4]:
        out = TASK / "outputs" / row["run_id"]
        receipt = json.loads((out / "COMPLETE.json").read_text())
        assert receipt["status"] == "COMPLETE" and receipt["frames"] == 64
        assert sha(out / "trajectory.npz") == receipt["trajectory_sha256"]
        complete.append(dict(**row, trajectory_sha256=receipt["trajectory_sha256"]))
    schedule = []
    for row in old["schedule"][4:]:
        row = row.copy()
        if row["sequence"] == 5:
            row["attempt"] = "002"
            row["replaces_failed_attempt"] = row["run_id"]
            row["run_id"] = f'{row["arm"]}_seed{row["seed"]}_002'
        assert not (TASK / "outputs" / row["run_id"]).exists()
        schedule.append(row)
    put(HERE / "RESUME_PROTOCOL.json", dict(
        created=datetime.datetime.now().astimezone().isoformat(),
        authorization="User: 查明失败原因，然后继续未启动和失败的实验",
        sealed_protocol_sha256=sha(p), frozen_protocol_unchanged=True,
        keep_completed=complete, schedule=schedule, additional_run_budget=8,
        failed_original_retained="A5_HI_GRID_JDSA_seed44_001",
        stop="First new run failure stops the resumed schedule. No automatic retries or skipped conditions.",
        algorithm_changes=False, new_seeds=False, new_windows=False,
        server_connections=0, driver_changes=False, cuda_rebuild=False,
        note="All new resumption bookkeeping is append-only; no sealed historical receipt is replaced."))
    print(json.dumps(dict(protected_files=len(paths), additional_runs=8, already_complete=4)))


if __name__ == "__main__":
    main()
