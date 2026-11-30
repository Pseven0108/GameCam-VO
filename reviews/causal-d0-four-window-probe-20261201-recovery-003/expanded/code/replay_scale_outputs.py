"""Prepare causal scale replays and seal outputs before any GT access.

This script reads only frozen D0/D1 run outputs, observations, source/data
manifests, and cached UniDepth predictions. It never opens offline_gt.npz.
"""
from __future__ import annotations
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np

ROOT = Path(r"D:\aaa\GameCam-VO-CAUSAL-D0-PROBE-20261201-RECOVERY-003")
R3 = Path(r"D:\aaa\GameCam-VO-ONLINE-LOCAL-SCALE-20261130-R3")
PHASE1 = Path(r"D:\aaa\GameCam-VO-CAUSAL-FIXED-SCALE-20261130")
GEOM_PATH = Path(r"D:\aaa\GameCam-VO-FIXED-SHAPE-SCALE-20261129\scale_math.py")
ANALYSIS = ROOT / "analysis_cpu"
OUT = ANALYSIS / "outputs"
METHODS = (
    "CAUSAL_RAW_MEDIAN",
    "CAUSAL_DAMPED_GATED_INIT_MAD",
    "CAUSAL_DAMPED_GATED_INIT_MAD_HALF",
)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def save_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise RuntimeError("Refusing to write empty CSV: " + str(path))
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def load_npz(path: Path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k].copy() for k in z.files}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot import frozen module " + str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def assert_sha_entries(rows, base: Path | None = None, expected_subset=None):
    allowed = set(expected_subset) if expected_subset is not None else None
    for row in rows:
        raw = Path(row["path"])
        if allowed is not None and str(raw) not in allowed:
            continue
        path = raw if raw.is_absolute() else (base / raw)
        if not path.is_file():
            raise FileNotFoundError(str(path))
        if "bytes" in row and path.stat().st_size != int(row["bytes"]):
            raise RuntimeError("Locked size mismatch: " + str(path))
        if sha(path) != row["sha256"]:
            raise RuntimeError("Locked SHA-256 mismatch: " + str(path))


def validate_run_status():
    status = read_json(ROOT / "RUN_STATUS.json")
    if (status.get("status") != "COMPLETE" or status.get("runs_authorized") != 4
            or status.get("runs_started") != 4 or status.get("runs_completed") != 4
            or status.get("runs_failed") != 0 or status.get("active_window") is not None):
        raise RuntimeError("Four-window run is not cleanly complete")
    expected_logs = {x["log_sha256"] for x in status["schedule"]}
    actual_logs = {sha(p) for p in (ROOT / "logs").glob("*") if p.is_file()}
    for row in status["schedule"]:
        if row["status"] != "COMPLETE" or row["exit_code"] != 0:
            raise RuntimeError("Attempt did not complete: " + row["attempt_id"])
        if row["log_sha256"] not in actual_logs:
            raise RuntimeError("Missing or changed execution log: " + row["attempt_id"])
        attempt_dir = next((p for p in (ROOT / "outputs").iterdir()
                            if p.is_dir() and read_json(p / "COMPLETE.json").get("attempt_id") == row["attempt_id"]), None)
        if attempt_dir is None:
            raise RuntimeError("Missing completed attempt directory: " + row["attempt_id"])
        if sha(attempt_dir / "COMPLETE.json") != row["complete_sha256"]:
            raise RuntimeError("Completion receipt hash mismatch: " + row["attempt_id"])
        complete = read_json(attempt_dir / "COMPLETE.json")
        seal = read_json(attempt_dir / "ONLINE_SEAL.json")
        if complete.get("status") != "COMPLETE" or complete.get("frames") != 64:
            raise RuntimeError("Bad completion receipt: " + row["attempt_id"])
        if complete.get("GT_read") is not False or complete.get("remote_connections") != 0:
            raise RuntimeError("Unexpected GT or remote access in completed attempt")
        if complete.get("trajectory_sha256") != sha(attempt_dir / "trajectory.npz"):
            raise RuntimeError("Trajectory hash mismatch")
        if seal.get("causal_emissions_sha256") != sha(attempt_dir / "causal_emissions.npz"):
            raise RuntimeError("Online emission hash mismatch")
        if seal.get("frontend_state_sha256") != sha(attempt_dir / "frontend_state.npz"):
            raise RuntimeError("Frontend state hash mismatch")
        trajectory = load_npz(attempt_dir / "trajectory.npz")
        ids = trajectory["rgb_ids"].astype(int)
        c2w = trajectory["c2w"]
        if len(ids) != 64 or not np.array_equal(ids, np.arange(ids[0], ids[0] + 64)):
            raise RuntimeError("RGB IDs are not 64 contiguous frames")
        if c2w.shape != (64, 4, 4) or not np.isfinite(c2w).all():
            raise RuntimeError("Invalid final trajectory array")
        if int(complete["keyframes"]) != len(load_npz(attempt_dir / "keyframe_state.npz")["timestamps"]):
            raise RuntimeError("Keyframe state count mismatch")
        calls = [json.loads(x) for x in (attempt_dir / "BA_CALLS.jsonl").read_text(encoding="utf-8").splitlines() if x]
        interventions = [x for x in calls if x["d0_intervention_active"]]
        if not interventions or any(x["stage"] != "FRONTEND_MAIN_LOOP_LOCAL_BA" for x in interventions):
            raise RuntimeError("D=0 escaped the approved frontend phase")
        if any(x["metric_depth_reg"] for x in interventions):
            raise RuntimeError("D=0 call retained Metric3D regularization")
        expected_metric_by_stage = {
            "INITIALIZATION": True,
            "INITIALIZATION_SECOND_STAGE": True,
            "FRONTEND_MAIN_LOOP_LOCAL_BA": False,
            "FINAL_GLOBAL_BA": False,
            "TRAJECTORY_FILLER": True,
        }
        if set(x["stage"] for x in calls) != set(expected_metric_by_stage):
            raise RuntimeError("Unexpected BA stage in native execution log")
        if any(x["metric_depth_reg"] != expected_metric_by_stage[x["stage"]] for x in calls):
            raise RuntimeError("Metric3D regularization stage policy drift")
        if any(x["d0_intervention_active"] != (x["stage"] == "FRONTEND_MAIN_LOOP_LOCAL_BA") for x in calls):
            raise RuntimeError("D0 intervention flag escaped/omitted from its target stage")
        audit = [json.loads(x) for x in (attempt_dir / "D0_STAGE_AUDIT.jsonl").read_text(encoding="utf-8").splitlines() if x]
        input_interventions = [x for x in audit if x["d0_intervention"]]
        if len(input_interventions) != complete["d0_frontend_calls"]:
            raise RuntimeError("Per-input D0 audit count mismatch")
        if any(x["stage"] != "FRONTEND_MAIN_LOOP_LOCAL_BA" or not x["frontend_initialized"]
               or x["value_during_frontend_call"] or not x["restored_after"] for x in input_interventions):
            raise RuntimeError("Invalid D0 stage audit event")
        events = [read_json(p) for p in sorted((attempt_dir / "observations").glob("*.json"))]
        if len(events) != complete["observer_events"]:
            raise RuntimeError("Observer event count mismatch")
        for event in events:
            if not event["excluded_current_candidate"]:
                raise RuntimeError("Observer included current candidate frame")
            if event["maximum_observed_timestamp"] >= event["input_timestamp"]:
                raise RuntimeError("Observer used current/future frame")
            if event["settled_timestamps"] != sorted(set(event["settled_timestamps"])):
                raise RuntimeError("Observer timestamps not strictly ordered")
        if complete["target_ba_calls"] != 0:
            raise RuntimeError("D0-only probe unexpectedly applied a scale target to BA")
    return status


def event_pass(event, settings, require_mad, require_half):
    obs = event["observation"]
    min_kf = int(settings["minimum_admitted_keyframes"])
    support = (obs.get("status") == "ESTIMATED" and int(obs.get("admitted_frames", 0)) >= min_kf)
    if not support:
        return False, "HOLD_INSUFFICIENT_SUPPORT"
    if require_mad:
        mad = obs.get("between_frame_log_mad")
        if mad is None or not math.isfinite(float(mad)) or float(mad) > float(settings["maximum_between_frame_log_mad"]):
            return False, "HOLD_BETWEEN_FRAME_MAD"
    if require_half:
        first = int(obs.get("first_half_frames", 0))
        second = int(obs.get("second_half_frames", 0))
        half = obs.get("half_log_difference")
        if first < min_kf or second < min_kf or half is None or not math.isfinite(float(half)):
            return False, "HOLD_HALF_SPLIT_UNAVAILABLE"
        if abs(float(half)) > float(settings["maximum_between_frame_log_mad"]):
            return False, "HOLD_HALF_SPLIT_DISAGREEMENT"
    return True, "PASS"


class OutputChain:
    def __init__(self):
        self.raw = []
        self.output = []

    def append_initial(self, poses, scale):
        origin = np.asarray(poses[0], dtype=float)[:3, 3]
        for pose in poses:
            pose = np.asarray(pose, dtype=float).copy()
            out = pose.copy()
            out[:3, 3] = origin + scale * (pose[:3, 3] - origin)
            self.raw.append(pose)
            self.output.append(out)

    def append(self, pose, scale):
        pose = np.asarray(pose, dtype=float).copy()
        out = pose.copy()
        delta = pose[:3, 3] - self.raw[-1][:3, 3]
        out[:3, 3] = self.output[-1][:3, 3] + scale * delta
        self.raw.append(pose)
        self.output.append(out)


def replay(events, emissions, method, settings):
    require_mad = method != "CAUSAL_RAW_MEDIAN"
    require_half = method == "CAUSAL_DAMPED_GATED_INIT_MAD_HALF"
    events = list(events)
    by_time = {int(e["input_timestamp"]): e for e in events}
    if len(by_time) != len(events):
        raise RuntimeError("Duplicate observer input timestamp")
    times = np.asarray(emissions["timestamps"], dtype=int)
    available = np.asarray(emissions["emitted_at"], dtype=int)
    poses = np.asarray(emissions["c2w"], dtype=float)
    if poses.shape != (len(times), 4, 4) or np.any(np.diff(times) <= 0):
        raise RuntimeError("Invalid online emission identity/order")
    if np.any(available < 0) or np.any(available >= 64) or np.any(np.diff(available) < 0):
        raise RuntimeError("Invalid online emission time order")
    state_log = None
    first_admitted = {}
    last_time = -1
    state_rows, scale_rows = [], []
    chain = OutputChain()
    cursor = 0
    emitted_at, step_scale = [], []
    bounds = tuple(float(x) for x in settings["log_bounds"])
    max_mad = float(settings["maximum_between_frame_log_mad"])
    for now in range(64):
        event = by_time.get(now)
        action = "NO_OBSERVATION"
        before = state_log
        if event is not None:
            if now <= last_time:
                raise RuntimeError("Repeated/unordered observation")
            last_time = now
            settled = np.asarray(event["settled_timestamps"], dtype=int)
            if len(settled) == 0 or settled.max() >= now or not event["excluded_current_candidate"]:
                raise RuntimeError("Noncausal event")
            obs = event["observation"]
            support = obs.get("status") == "ESTIMATED" and int(obs.get("admitted_frames", 0)) >= int(settings["minimum_admitted_keyframes"])
            # Preserve the already specified first-admission cache for raw median.
            if support:
                for item in event["per_keyframe"]:
                    stamp = int(item["index"])
                    if stamp not in set(settled):
                        raise RuntimeError("Per-keyframe entry outside settled support")
                    if item["admitted"] and stamp not in first_admitted:
                        first_admitted[stamp] = float(item["log_scale"])
            passed, reason = event_pass(event, settings, require_mad, require_half)
            if method == "CAUSAL_RAW_MEDIAN":
                if support:
                    target = float(obs["log_scale"]) if state_log is None else float(np.median(list(first_admitted.values())))
                    state_log = float(np.clip(target, *bounds))
                    action = "INITIALIZE_SUPPORT_ONLY" if before is None else "RUNNING_FIRST_ADMISSION_FRAME_MEDIAN"
                else:
                    action = reason
            elif passed:
                target = float(obs["log_scale"])
                if state_log is None:
                    state_log = float(np.clip(target, *bounds))
                    action = "INITIALIZE_MAD_GATED" + ("_HALF_GATED" if require_half else "")
                else:
                    step = float(settings["eta"]) * (target - state_log)
                    step = float(np.clip(step, -float(settings["delta_step"]), float(settings["delta_step"])))
                    state_log = float(np.clip(state_log + step, *bounds))
                    action = "DAMPED_UPDATE"
            else:
                action = reason
            state_rows.append(dict(input_timestamp=now, method=method, action=action,
                                   support_status=obs.get("status"), admitted_frames=obs.get("admitted_frames"),
                                   between_frame_log_mad=obs.get("between_frame_log_mad"),
                                   first_half_frames=obs.get("first_half_frames"),
                                   second_half_frames=obs.get("second_half_frames"),
                                   half_log_difference=obs.get("half_log_difference"),
                                   accepted=(state_log is not None and action not in (
                                       "HOLD_INSUFFICIENT_SUPPORT", "HOLD_BETWEEN_FRAME_MAD",
                                       "HOLD_HALF_SPLIT_UNAVAILABLE", "HOLD_HALF_SPLIT_DISAGREEMENT")),
                                   initialized=state_log is not None,
                                   log_scale=state_log, scale=1.0 if state_log is None else float(np.exp(state_log)),
                                   unique_admitted_keyframes=len(first_admitted)))
        scale = 1.0 if state_log is None else float(np.exp(state_log))
        ready = int(np.searchsorted(available, now, side="right"))
        if state_log is not None and ready > cursor:
            if not chain.output:
                chain.append_initial(poses[:ready], scale)
            else:
                for pose in poses[cursor:ready]:
                    chain.append(pose, scale)
            emitted_at.extend([now] * (ready - cursor))
            step_scale.extend([scale] * (ready - cursor))
            cursor = ready
        scale_rows.append(dict(input_timestamp=now, initialized=state_log is not None, scale=scale))
    if state_log is None:
        # Explicit end-of-window raw fallback; no retroactive application.
        if len(poses):
            chain.append_initial(poses, 1.0)
            emitted_at = [63] * len(poses)
            step_scale = [1.0] * len(poses)
            cursor = len(poses)
    if cursor != len(poses):
        raise RuntimeError("Causal replay failed to account for every originally emitted pose")
    online = dict(timestamps=times.copy(), c2w=np.asarray(chain.output, dtype=float).reshape(-1, 4, 4),
                  raw_emitted_at=available.copy(), emitted_at=np.asarray(emitted_at, dtype=int),
                  scale=np.asarray(step_scale, dtype=float))
    original_available = int(np.sum(available <= 63))
    summary = dict(method=method, status="ESTIMATED" if state_log is not None else "INSUFFICIENT_SUPPORT",
                   initialized_at=next((r["input_timestamp"] for r in state_rows if r["action"].startswith("INITIALIZE")), None),
                   terminal_scale=1.0 if state_log is None else float(np.exp(state_log)),
                   output_points=len(online["timestamps"]), original_points_available=original_available,
                   pending_not_emitted=original_available-len(online["timestamps"]),
                   delayed_points=int(np.sum(online["emitted_at"] > online["raw_emitted_at"])),
                   maximum_added_latency_frames=int(np.max(online["emitted_at"]-online["raw_emitted_at"])) if len(times) else 0,
                   mad_holds=sum(r["action"] == "HOLD_BETWEEN_FRAME_MAD" for r in state_rows),
                   half_unavailable_holds=sum(r["action"] == "HOLD_HALF_SPLIT_UNAVAILABLE" for r in state_rows),
                   half_disagreement_holds=sum(r["action"] == "HOLD_HALF_SPLIT_DISAGREEMENT" for r in state_rows),
                   damped_updates=sum(r["action"] == "DAMPED_UPDATE" for r in state_rows),
                   initial_mad_gated=(method != "CAUSAL_RAW_MEDIAN"),
                   frontend_half_dispersion_gate=require_half,
                   GT_read=False, final_map_read=False, native_state_written=False)
    return online, state_rows, scale_rows, summary


def scaled_trajectory(c2w, scale):
    out = np.asarray(c2w, dtype=np.float64).copy()
    origin = out[0, :3, 3].copy()
    out[:, :3, 3] = origin + float(scale) * (out[:, :3, 3] - origin)
    return out


def compute_offline_scale(window, run_dir, protocol, geom):
    state = load_npz(run_dir / "keyframe_state.npz")
    stamps = state["timestamps"].astype(int)
    w = next(x for x in protocol["windows"] if x["window"] == window)
    priors = []
    prior_hashes = []
    for stamp in stamps:
        path = Path(w["unidepth_files"][str(int(stamp))])
        if not path.is_file():
            raise FileNotFoundError("Missing frozen cached prior: " + str(path))
        with np.load(path, allow_pickle=False) as z:
            depth = z["depth"].astype(np.float64)
        if depth.shape != (360, 640):
            raise RuntimeError("Cached prior resolution mismatch: " + str(path))
        priors.append(depth[3::8, 3::8])
        prior_hashes.append(dict(path=str(path), sha256=sha(path)))
    manifest = read_json(Path(w["data"]) / "INPUT_MANIFEST.json")
    k = np.asarray(manifest["K_640x360"], dtype=np.float64) / 8.0
    support, support_counts = geom.geometric_support(state["disps"], state["poses_w2c"], k, protocol["geometry_support"])
    estimate, rows, _, valid = geom.estimate_scale(state["disps"], np.asarray(priors), support, stamps, protocol["geometry_support"])
    scale = float(estimate["scale"]) if estimate.get("status") == "ESTIMATED" else 1.0
    return scale, dict(observation=estimate, per_keyframe=rows,
                       supporting_pixels=int(support.sum()), valid_pixels=int(valid.sum()),
                       support_count_max=int(support_counts.max()) if support_counts.size else 0,
                       GT_read=False, final_map_read=True, guaranteed_upper_bound=False), prior_hashes


def main():
    if (ANALYSIS / "SCALE_OUTPUTS_SEAL.json").exists():
        raise RuntimeError("Scale output seal already exists; refusing overwrite")
    status = validate_run_status()
    d0_protocol = read_json(ROOT / "PROTOCOL.json")
    phase_protocol = read_json(PHASE1 / "PROTOCOL.json")
    settings = phase_protocol["scale"]
    # Verify the exact source/inputs referenced by the frozen D0 execution.
    input_lock = read_json(ROOT / "INPUT_LOCK.json")
    if input_lock.get("protocol_sha256") != d0_protocol.get("source_r3_protocol_sha256"):
        raise RuntimeError("D0 input lock does not match the declared R3 source protocol")
    code_lock_check = read_json(ROOT / "EXECUTION_CODE_LOCK.json")
    if code_lock_check.get("protocol_sha256") != sha(ROOT / "PROTOCOL.json"):
        raise RuntimeError("D0 execution code lock/protocol mismatch")
    if code_lock_check.get("input_lock_sha256") != sha(ROOT / "INPUT_LOCK.json"):
        raise RuntimeError("D0 execution code lock/input lock mismatch")
    if code_lock_check.get("baseline_reference_lock_sha256") != sha(ROOT / "BASELINE_REFERENCE_LOCK.json"):
        raise RuntimeError("D0 execution code lock/baseline reference lock mismatch")
    lock_map = {str(Path(x["path"])): x for x in input_lock["files"]}
    chosen_prior_paths = {str(Path(v)) for w in d0_protocol["windows"] for v in w["unidepth_files"].values()}
    chosen_manifest_paths = {str(Path(w["data"]) / "INPUT_MANIFEST.json") for w in d0_protocol["windows"]}
    selected = chosen_prior_paths | chosen_manifest_paths
    missing_locks = selected - set(lock_map)
    if missing_locks:
        raise RuntimeError("Input lock lacks used cache/manifest entries: " + str(sorted(missing_locks)[:3]))
    assert_sha_entries([lock_map[x] for x in sorted(selected)])
    base_lock = read_json(ROOT / "BASELINE_REFERENCE_LOCK.json")
    assert_sha_entries(base_lock["files"])
    code_lock = read_json(ROOT / "EXECUTION_CODE_LOCK.json")
    assert_sha_entries(code_lock["files"], ROOT)
    geom = load_module("frozen_geom_d0_scale_replay", GEOM_PATH)
    output_files = []
    summary_rows, event_rows, offline_rows = [], [], []
    window_rows = []
    for w in d0_protocol["windows"]:
        name = w["window"]
        run_dir = next(p for p in (ROOT / "outputs").iterdir()
                       if p.is_dir() and read_json(p / "COMPLETE.json").get("window") == name)
        d1_dir = next(p for p in (R3 / "outputs").iterdir()
                      if p.is_dir() and read_json(p / "COMPLETE.json").get("window") == name
                      and read_json(p / "COMPLETE.json").get("arm") == "BASE")
        d0_emissions = load_npz(run_dir / "causal_emissions.npz")
        d1_emissions = load_npz(d1_dir / "causal_emissions.npz")
        d0_events = [read_json(p) for p in sorted((run_dir / "observations").glob("*.json"))]
        d1_events = [read_json(p) for p in sorted((d1_dir / "observations").glob("*.json"))]
        d0_traj = load_npz(run_dir / "trajectory.npz")
        d1_traj = load_npz(d1_dir / "trajectory.npz")
        if not np.array_equal(d0_traj["rgb_ids"], d1_traj["rgb_ids"]):
            raise RuntimeError("D0/D1 window RGB identities differ")
        outdir = OUT / name
        outdir.mkdir(parents=True, exist_ok=False)
        sets = [
            ("D1", d1_dir, d1_emissions, d1_events, d1_traj),
            ("D0", run_dir, d0_emissions, d0_events, d0_traj),
        ]
        for arm, source_dir, emissions, events, traj in sets:
            base_final = np.asarray(traj["c2w"], dtype=np.float64)
            raw_online = dict(timestamps=emissions["timestamps"].copy(), c2w=emissions["c2w"].astype(np.float64).copy(),
                             raw_emitted_at=emissions["emitted_at"].copy(), emitted_at=emissions["emitted_at"].copy(),
                             scale=np.ones(len(emissions["timestamps"]), dtype=np.float64))
            raw_out = outdir / (arm + "_RAW_final64.npz")
            np.savez(raw_out, c2w=base_final, timestamps=np.arange(64), scale=np.float64(1.0),
                     rgb_ids=traj["rgb_ids"])
            output_files.append(raw_out)
            raw_on = outdir / (arm + "_RAW_online.npz")
            np.savez(raw_on, **raw_online)
            output_files.append(raw_on)
            for method in METHODS:
                online, trace, per_input, summary = replay(events, emissions, method, settings)
                final = scaled_trajectory(base_final, summary["terminal_scale"])
                np.savez(outdir / (arm + "_" + method + "_online.npz"), **online)
                final_path = outdir / (arm + "_" + method + "_final64.npz")
                np.savez(final_path, c2w=final, timestamps=np.arange(64),
                         scale=np.float64(summary["terminal_scale"]), rgb_ids=traj["rgb_ids"])
                write_json(outdir / (arm + "_" + method + "_summary.json"), summary)
                save_csv(outdir / (arm + "_" + method + "_event_trace.csv"), trace)
                save_csv(outdir / (arm + "_" + method + "_input_scale.csv"), per_input)
                output_files.extend([outdir / (arm + "_" + method + "_online.npz"), final_path,
                                     outdir / (arm + "_" + method + "_summary.json"),
                                     outdir / (arm + "_" + method + "_event_trace.csv"),
                                     outdir / (arm + "_" + method + "_input_scale.csv")])
                summary_rows.append(dict(window=name, environment=w["environment"], arm=arm, **summary))
                for row in trace:
                    event_rows.append(dict(window=name, environment=w["environment"], arm=arm, **row))
            offline_scale, offline, prior_hashes = compute_offline_scale(name, source_dir, d0_protocol, geom)
            offline_path = outdir / (arm + "_OFFLINE_GLOBAL_SCALE_final64.npz")
            np.savez(offline_path, c2w=scaled_trajectory(base_final, offline_scale),
                     timestamps=np.arange(64), scale=np.float64(offline_scale), rgb_ids=traj["rgb_ids"])
            write_json(outdir / (arm + "_OFFLINE_GLOBAL_SCALE_estimate.json"),
                       dict(scale=offline_scale, **offline, prior_hashes=prior_hashes))
            output_files.extend([offline_path, outdir / (arm + "_OFFLINE_GLOBAL_SCALE_estimate.json")])
            offline_rows.append(dict(window=name, environment=w["environment"], arm=arm, scale=offline_scale,
                                     status=offline["observation"].get("status"),
                                     admitted_frames=offline["observation"].get("admitted_frames"),
                                     between_frame_log_mad=offline["observation"].get("between_frame_log_mad"),
                                     supporting_pixels=offline["supporting_pixels"],
                                     GT_read=False, final_map_read=True))
        window_rows.append(dict(window=name, environment=w["environment"],
                                D0_attempt_id=read_json(run_dir / "COMPLETE.json")["attempt_id"],
                                D0_frames=64, D0_keyframes=read_json(run_dir / "COMPLETE.json")["keyframes"],
                                D0_d0_input_calls=read_json(run_dir / "COMPLETE.json")["d0_frontend_calls"],
                                D0_observer_events=read_json(run_dir / "COMPLETE.json")["observer_events"],
                                D0_target_ba_calls=read_json(run_dir / "COMPLETE.json")["target_ba_calls"],
                                D1_keyframes=read_json(d1_dir / "COMPLETE.json")["keyframes"],
                                D1_target_ba_calls=read_json(d1_dir / "COMPLETE.json")["target_ba_calls"]))
    save_csv(ANALYSIS / "CAUSAL_REPLAY_SUMMARY.csv", summary_rows)
    save_csv(ANALYSIS / "CAUSAL_EVENT_TRACE.csv", event_rows)
    save_csv(ANALYSIS / "OFFLINE_GLOBAL_SCALE_SUMMARY.csv", offline_rows)
    save_csv(ANALYSIS / "RUN_VALIDATION_SUMMARY.csv", window_rows)
    output_files.extend([ANALYSIS / "CAUSAL_REPLAY_SUMMARY.csv", ANALYSIS / "CAUSAL_EVENT_TRACE.csv",
                         ANALYSIS / "OFFLINE_GLOBAL_SCALE_SUMMARY.csv", ANALYSIS / "RUN_VALIDATION_SUMMARY.csv"])
    # Preserve immutable source/input identity alongside the pre-GT outputs.
    seal = dict(status="SEALED_PRE_GT", utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                parameter_source=str(PHASE1 / "PROTOCOL.json"),
                phase1_protocol_sha256=sha(PHASE1 / "PROTOCOL.json"),
                d0_protocol_sha256=sha(ROOT / "PROTOCOL.json"),
                d0_run_status_sha256=sha(ROOT / "RUN_STATUS.json"),
                input_lock_sha256=sha(ROOT / "INPUT_LOCK.json"),
                baseline_reference_lock_sha256=sha(ROOT / "BASELINE_REFERENCE_LOCK.json"),
                execution_code_lock_sha256=sha(ROOT / "EXECUTION_CODE_LOCK.json"),
                gate_definition=dict(raw_median="support only; original first-admission median",
                    damped="between_frame_log_mad gate applies to initialization AND updates",
                    half="damped gate plus both half-window supports >= 5 and abs(half_log_difference) <= frozen maximum_between_frame_log_mad",
                    threshold=float(settings["maximum_between_frame_log_mad"]),
                    eta=float(settings["eta"]), delta_step=float(settings["delta_step"]),
                    log_bounds=settings["log_bounds"]),
                methods=list(METHODS), all_windows=4, arms=["D1_BASE_REFERENCE", "D0_E1"],
                all_GT_read=False, GPU_runs=0, remote_connections=0,
                output_files=[dict(path=str(p.relative_to(ANALYSIS)), bytes=p.stat().st_size, sha256=sha(p))
                              for p in sorted(set(output_files))])
    write_json(ANALYSIS / "SCALE_OUTPUTS_SEAL.json", seal)
    print(json.dumps(dict(status="SEALED_PRE_GT", windows=4, arms=2, methods=list(METHODS),
                          files=len(output_files), GT_read=False, GPU_runs=0,
                          run_status=status["status"]), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()


