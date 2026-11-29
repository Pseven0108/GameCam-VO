"""Close and verify R12 code/config/authorization hashes before deployment."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
TASK = BASE / "repo/experiments/TASK011E"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")


def main() -> None:
    lock_path = TASK / "configs/IMPLEMENTATION_LOCK.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    rows = {row["path"]: row for row in lock["files"]}
    for name, row in rows.items():
        path = TASK / name
        row.update(bytes=path.stat().st_size, sha256=sha(path))
    for name in (
        "sealed_terminal_reuse.py", "test_sealed_terminal_reuse.py", "observer_fields.py", "test_observer_fields.py", "collect_snapshots.py",
        "native_driver.py", "graphagg_observer.py", "test_graphagg_observer.py",
        "r12_orchestrator.py", "resume_support.py", "test_recovery_prefix.py", "test_capacity_observation.py",
        "test_startup_and_supervision.py",
        "test_graphagg_explicit_size.py",
    ):
        path = TASK / name
        if not path.is_file():
            raise FileNotFoundError(path)
        rows[name] = dict(path=name, bytes=path.stat().st_size, sha256=sha(path))
    lock["files"] = sorted(rows.values(), key=lambda row: row["path"])
    lock.update(
        attempt_id=json.loads((TASK / "configs/ATTEMPT_IDENTITY.json").read_text(encoding="utf-8"))["attempt_id"],
        observer_only_GraphAgg_diagnostics=False,
        explicit_native_scatter_output_dim_size=True,
        tensor_values_or_scatter_math_changed=False,
        frozen_DROID_W_source_changed=False,
        frozen_CUDA_extension_changed=False,
        BA_math_changed=False,
        valid_scatter_outputs_are_returned_unchanged=True,
        additional_retry_attempts=1,
    )
    write(lock_path, lock)

    protocol_path = TASK / "configs/FROZEN_EXPERIMENT_PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    protocol["files"] = [
        dict(row, sha256=sha(TASK / row["path"]))
        if row["path"] in {
            "configs/IMPLEMENTATION_LOCK.json",
            "configs/ATTEMPT_IDENTITY.json",
            "configs/RESUME_REGISTRY.json",
        }
        else row
        for row in protocol["files"]
    ]
    write(protocol_path, protocol)

    auth_path = TASK / "RUNTIME_AUTHORIZATION.json"
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    auth.update(
        user_authorization_sha256=sha(TASK / "intake/USER_AUTHORIZATION.txt"),
        retry_authorization_sha256=sha(TASK / "intake/RETRY_AUTHORIZATION.txt"),
        attempt_identity_sha256=sha(TASK / "configs/ATTEMPT_IDENTITY.json"),
        resume_registry_sha256=sha(TASK / "configs/RESUME_REGISTRY.json"),
        protocol_sha256=sha(protocol_path),
        attempt_id=json.loads((TASK / "configs/ATTEMPT_IDENTITY.json").read_text(encoding="utf-8"))["attempt_id"],
        approved_job_keys=[row["job_key"] for row in __import__("csv").DictReader(
            (TASK / "configs/EXECUTION_ORDER.csv").open(encoding="utf-8"))][139:],
        additional_retry_attempts=1,
        automatic_retry=False,
        successful_jobs_recomputed=0,
        r6_failed_job=json.loads((TASK / "configs/RESUME_REGISTRY.json").read_text(encoding="utf-8"))["r6_failed_job"],
        r6_failed_terminal_sha256=json.loads((TASK / "configs/RESUME_REGISTRY.json").read_text(encoding="utf-8"))["r6_failed_terminal_sha256"],
        shutdown=False,
    )
    write(auth_path, auth)

    # Re-read every closed object after writing, catching accidental stale hashes.
    for row in protocol["files"]:
        if sha(TASK / row["path"]) != row["sha256"]:
            raise RuntimeError("Protocol closure mismatch: " + row["path"])
    for row in lock["files"]:
        if sha(TASK / row["path"]) != row["sha256"]:
            raise RuntimeError("Implementation closure mismatch: " + row["path"])
    if auth["protocol_sha256"] != sha(protocol_path):
        raise RuntimeError("Authorization does not bind frozen protocol")
    report = dict(status="PASS", attempt_id=auth["attempt_id"],
                  reuse_prefix=139, approved_new_jobs=len(auth["approved_job_keys"]),
                  protocol_files=len(protocol["files"]), implementation_files=len(lock["files"]),
                  protocol_sha256=sha(protocol_path), implementation_lock_sha256=sha(lock_path),
                  authorization_sha256=sha(auth_path), shutdown=False)
    write(BASE / "R12_PREDEPLOY_HASH_CLOSURE.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
