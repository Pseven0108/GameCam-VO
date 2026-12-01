#!/usr/bin/env python3
"""Run exactly one serialized DROID-W canary attempt and record resources."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml


EXP = Path("/mnt/d/aaa/GameCam-VO/experiments/REALWORLD_7SEQ_CANARY_20261201_R1")
ROOT = Path("/mnt/d/aaa/GameCam-VO")
UPSTREAM = ROOT / "baselines/droid_w/upstream"
PYTHON = Path("/home/lsuser/.local/share/gamecam-vo/envs/droid-w/bin/python")
WEIGHTS = ROOT / "data/sota_assets/DROID_W/weights/droid.pth"
TORCH_HOME = ROOT / "data/sota_assets/DROID_W/torch_home"

SEQUENCES = {
    "downtown1": {
        "dataset": "droidw",
        "official_config": "configs/Dynamic/DROIDW/downtown1.yaml",
        "input": EXP / "data_attempt02/DROID-W/downtown1",
        "expected_rgb": 1427,
        "default_buffer": 560,
    },
    "downtown3": {
        "dataset": "droidw",
        "official_config": "configs/Dynamic/DROIDW/downtown3.yaml",
        "input": EXP / "data_attempt02/DROID-W/downtown3",
        "expected_rgb": 1438,
        "default_buffer": 560,
    },
    "walking_xyz": {
        "dataset": "tumrgbd",
        "scene": "rgbd_dataset_freiburg3_walking_xyz",
        "official_config": "configs/Dynamic/TUM_RGBD/freiburg3_walking_xyz.yaml",
        "input": EXP / "data_attempt02/TUM_RGBD/rgbd_dataset_freiburg3_walking_xyz",
        "expected_rgb": 858,
        "default_buffer": 350,
    },
    "walking_halfsphere": {
        "dataset": "tumrgbd",
        "scene": "rgbd_dataset_freiburg3_walking_halfsphere",
        "official_config": "configs/Dynamic/TUM_RGBD/freiburg3_walking_halfsphere.yaml",
        "input": EXP / "data_attempt02/TUM_RGBD/rgbd_dataset_freiburg3_walking_halfsphere",
        "expected_rgb": 1065,
        "default_buffer": 350,
    },
    "sitting_static": {
        "dataset": "tumrgbd",
        "scene": "rgbd_dataset_freiburg3_sitting_static",
        "official_config": "configs/Dynamic/TUM_RGBD/freiburg3_sitting_halfsphere_static.yaml",
        "input": EXP / "data_attempt02/TUM_RGBD/rgbd_dataset_freiburg3_sitting_static",
        "expected_rgb": 705,
        "default_buffer": 350,
    },
    "bonn_crowd": {
        "dataset": "bonn_dynamic",
        "scene": "rgbd_bonn_crowd",
        "official_config": "configs/Dynamic/Bonn/bonn_crowd.yaml",
        "input": EXP / "data_attempt02/Bonn/rgbd_bonn_crowd",
        "expected_rgb": 928,
        "default_buffer": 350,
    },
    "bonn_balloon": {
        "dataset": "bonn_dynamic",
        "scene": "rgbd_bonn_balloon",
        "official_config": "configs/Dynamic/Bonn/bonn_balloon.yaml",
        "input": ROOT / "datasets/Bonn/rgbd_bonn_balloon",
        "expected_rgb": 439,
        "default_buffer": 350,
    },
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def gpu_sample() -> dict[str, object]:
    out = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=timestamp,memory.total,memory.used,memory.free,utilization.gpu",
            "--format=csv,noheader,nounits",
        ],
        text=True,
        stderr=subprocess.STDOUT,
        timeout=5,
    ).strip()
    rows = [x.strip() for x in out.splitlines() if x.strip()]
    if len(rows) != 1:
        raise RuntimeError(f"Expected one nvidia-smi row, received: {out}")
    parts = [x.strip() for x in rows[0].split(",")]
    return {
        "timestamp": parts[0],
        "total_mib": int(parts[1]),
        "used_mib": int(parts[2]),
        "free_mib": int(parts[3]),
        "gpu_util_percent": int(parts[4]),
    }


def parse_video_artifacts(output_scene: Path, expected_rgb: int) -> dict[str, object]:
    import numpy as np

    video_npz = output_scene / "video.npz"
    full_traj = output_scene / "traj/est_poses_full.txt"
    required = [video_npz, full_traj]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        return {"artifacts_ok": False, "missing": missing}
    with np.load(video_npz, allow_pickle=False) as v:
        keys = sorted(v.files)
        frame_count = int(len(v["timestamps"])) if "timestamps" in v.files else None
        kf_count = int(len(v["poses"])) if "poses" in v.files else None
        timestamps = v["timestamps"].astype(float) if "timestamps" in v.files else None
        poses_shape = list(v["poses"].shape) if "poses" in v.files else None
    traj = np.loadtxt(full_traj, ndmin=2)
    trajectory_rows = int(traj.shape[0])
    finite_pose_rows = int(np.isfinite(traj[:, 1:8]).all(axis=1).sum()) if traj.shape[1] >= 8 else 0
    return {
        "artifacts_ok": trajectory_rows == expected_rgb and finite_pose_rows == expected_rgb,
        "video_npz_keys": keys,
        "video_npz_keyframes": frame_count,
        "video_npz_poses_shape": poses_shape,
        "full_trajectory_rows": trajectory_rows,
        "full_trajectory_finite_rows": finite_pose_rows,
        "expected_rgb_count": expected_rgb,
        "timestamps_monotonic": bool(np.all(np.diff(timestamps) > 0)) if timestamps is not None and len(timestamps) > 1 else None,
        "gt_poses_exists": (output_scene / "gt_poses.txt").is_file(),
        "input_timestamps_exists": (output_scene / "timestamps.txt").is_file(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sequence", choices=sorted(SEQUENCES), required=True)
    parser.add_argument("--group", choices=("native", "geometry"), required=True)
    parser.add_argument("--buffer", type=int, required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--dry-run", action="store_true", help="Generate and validate config without initializing CUDA or starting DROID-W")
    args = parser.parse_args()

    seq = SEQUENCES[args.sequence]
    if not PYTHON.is_file() or Path(sys.prefix).resolve() != PYTHON.parent.parent.resolve():
        raise RuntimeError(f"Run this script inside the approved WSL environment: {PYTHON}")
    if not (seq["input"]).is_dir():
        raise RuntimeError(f"Validated input directory is missing: {seq['input']}")
    if not (UPSTREAM / seq["official_config"]).is_file():
        raise RuntimeError(f"Official config is missing: {seq['official_config']}")
    if args.buffer < 1:
        raise ValueError("buffer must be a positive integer")

    runs = EXP / "runs"
    attempt_dir = runs / args.attempt_id
    if attempt_dir.exists():
        raise FileExistsError(f"Attempt directory already exists; refusing to overwrite: {attempt_dir}")
    attempt_dir.mkdir(parents=True, exist_ok=False)
    (attempt_dir / "logs").mkdir()
    (attempt_dir / "outputs").mkdir()

    disk_free = shutil.disk_usage(EXP).free
    safety_floor = 10 * 1024**3
    if disk_free < safety_floor:
        raise RuntimeError(f"Storage guard: only {disk_free} bytes free (<10 GiB)")

    scene = str(seq.get("scene", args.sequence))
    official = (UPSTREAM / str(seq["official_config"])).resolve()
    output_root = attempt_dir / "outputs"
    config_path = attempt_dir / "config.yaml"
    config = {
        "inherit_from": str(official),
        "scene": scene,
        "dataset": seq["dataset"],
        "stride": 1,
        "max_frames": -1,
        "setup_seed": 43,
        "device": "cuda:0",
        "fast_mode": True,
        "debug": False,
        "gui": False,
        "droidvis": False,
        "save_gt_poses": True,
        "data": {
            "input_folder": str(seq["input"]),
            "output": str(output_root),
        },
        "mono_prior": {
            "save_depth": False,
            "save_feature": False,
        },
        "traj_filler": {"use_dino_features": False},
        "mapping": {
            "enable": False,
            "online_plotting": False,
            "eval_before_final_ba": False,
        },
        "tracking": {
            "buffer": args.buffer,
            "pretrained": str(WEIGHTS),
            "frontend": {"enable_opt_dyn_mask": args.group == "native"},
            "backend": {
                "final_ba": True,
                "metric_depth_reg": args.group == "native",
            },
            "uncertainty_params": {"activate": True, "visualize": False},
        },
    }
    if args.group == "geometry":
        config["run_arm"] = "D0_W0_U0_GEOMETRY_CONTROL_WITH_NATIVE_TENSOR_PLUMBING"
    else:
        config["run_arm"] = "E1_D0_FRONTEND_MAIN_LOOP_W1_U1"
    config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")

    os.chdir(UPSTREAM)
    sys.path.insert(0, str(UPSTREAM))
    from src.config import load_config

    resolved = load_config(str(config_path))
    expected_depth = args.group == "native"
    expected_uncertainty = args.group == "native"
    resolved_summary = {
        "scene": resolved["scene"],
        "dataset": resolved["dataset"],
        "stride": resolved["stride"],
        "buffer": resolved["tracking"]["buffer"],
        "input_folder": resolved["data"]["input_folder"],
        "output": resolved["data"]["output"],
        "metric_depth_reg": resolved["tracking"]["backend"]["metric_depth_reg"],
        "uncertainty_activate": resolved["tracking"]["uncertainty_params"]["activate"],
        "enable_opt_dyn_mask": resolved["tracking"]["frontend"]["enable_opt_dyn_mask"],
        "uncertainty_visualize": resolved["tracking"]["uncertainty_params"]["visualize"],
        "mapping_enable": resolved["mapping"]["enable"],
        "final_ba": resolved["tracking"]["backend"]["final_ba"],
        "save_gt_poses": resolved["save_gt_poses"],
    }
    assertions = {
        "scene": resolved["scene"] == scene,
        "dataset": resolved["dataset"] == seq["dataset"],
        "stride": resolved["stride"] == 1,
        "buffer": resolved["tracking"]["buffer"] == args.buffer,
        "metric_depth_reg": resolved_summary["metric_depth_reg"] == expected_depth,
        "uncertainty_plumbing_active": resolved_summary["uncertainty_activate"] is True,
        "uba_switch": resolved_summary["enable_opt_dyn_mask"] == expected_uncertainty,
        "visualization_disabled": resolved_summary["uncertainty_visualize"] is False,
        "mapping_disabled": resolved_summary["mapping_enable"] is False,
        "final_ba_preserved": resolved_summary["final_ba"] is True,
        "save_gt_enabled": resolved_summary["save_gt_poses"] is True,
    }
    if not all(assertions.values()):
        raise RuntimeError(f"Resolved config contract failed: {assertions}; config={resolved_summary}")

    env = os.environ.copy()
    env.update(
        {
            "CUDA_VISIBLE_DEVICES": "0",
            "TORCH_HOME": str(TORCH_HOME),
            "GAMECAM_METRIC3D_REPO": str(ROOT / "baselines/droid_w/prior_sources/Metric3D"),
            "GAMECAM_FIT3D_REPO": str(ROOT / "baselines/droid_w/prior_sources/FiT3D"),
            "GAMECAM_DROIDW_UPSTREAM": str(UPSTREAM),
            "GAMECAM_SINGLE_PROCESS_TRACKING": "1",
            "GAMECAM_XFORMERS_DISABLE_FA3": "0",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "PYTHONHASHSEED": "43",
        }
    )
    launcher = EXP / "scripts/launch_droidw.py"
    args_cmd = [str(PYTHON), str(launcher), "--mode", args.group, "--config", str(config_path)]
    record: dict[str, object] = {
        "attempt_id": args.attempt_id,
        "sequence": args.sequence,
        "scene": scene,
        "group": "e1",
        "buffer": args.buffer,
        "seed": 43,
        "expected_input_frames": int(seq["expected_rgb"]),
        "command": args_cmd,
        "cwd": str(UPSTREAM),
        "config_path": str(config_path),
        "config_sha256": sha256(config_path),
        "source_commit": "43c1425b7ea02633f87d70ed0d5fdf420b89a59e",
        "source_semantic_diff_relevant": "CRLF/whitespace-only for the audited source/config set; preserved pre-existing worktree state",
        "resolved_config": resolved_summary,
        "config_contract_assertions": assertions,
        "droid_checkpoint_sha256_before": sha256(WEIGHTS),
        "start_time_local": datetime.now().astimezone().isoformat(),
        "disk_free_before_bytes": disk_free,
        "remote_connections_attempted": True,
        "downloads_allowed": False,
        "single_process_tracking_compatibility_mode": True,
        "single_process_mode_source_comment": "Same isolated single-worker execution mode as the local canary; no CUDA IPC transfer.",
        "status": "STARTING",
    }
    record_path = attempt_dir / "attempt.json"
    record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    if args.dry_run:
        record["status"] = "DRY_RUN_CONFIG_VALIDATED"
        record["config_contract_pass"] = True
        record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        print(json.dumps(record, indent=2))
        print(f"DRY_RUN_ATTEMPT_DIR {attempt_dir}")
        return 0
    log_path = attempt_dir / "logs/stdout.log"
    telemetry_path = attempt_dir / "logs/gpu_samples.jsonl"

    try:
        compute_processes = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
            text=True,
            stderr=subprocess.STDOUT,
            timeout=5,
        ).strip()
        if compute_processes:
            raise RuntimeError(f"Other CUDA compute process is present; refusing to share or terminate it: {compute_processes}")
        before = gpu_sample()
    except Exception as exc:
        record["status"] = "PREFLIGHT_FAILED"
        record["preflight_error"] = repr(exc)
        record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        raise

    record["gpu_before"] = before
    record["status"] = "RUNNING"
    started = time.monotonic()
    record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    peak_used = int(before["used_mib"])
    min_free = int(before["free_mib"])
    sample_count = 0
    proc = None

    try:
        with log_path.open("w", encoding="utf-8", buffering=1) as log:
            proc = subprocess.Popen(args_cmd, cwd=UPSTREAM, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            record["pid"] = proc.pid
            record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
            while proc.poll() is None:
                sample = gpu_sample()
                sample["elapsed_s"] = round(time.monotonic() - started, 3)
                with telemetry_path.open("a", encoding="utf-8") as tf:
                    tf.write(json.dumps(sample) + "\n")
                peak_used = max(peak_used, int(sample["used_mib"]))
                min_free = min(min_free, int(sample["free_mib"]))
                sample_count += 1
                time.sleep(1)
            return_code = proc.wait()
    except KeyboardInterrupt:
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid, signal.SIGINT)
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGTERM)
        return_code = proc.returncode if proc is not None else 130
        record["interrupted_by_operator"] = True
    except Exception as exc:
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=30)
        record["monitor_error"] = repr(exc)
        return_code = proc.returncode if proc is not None else 1

    elapsed = time.monotonic() - started
    try:
        after = gpu_sample()
    except Exception as exc:
        after = {"error": repr(exc)}
    record.update(
        {
            "exit_code": return_code,
            "elapsed_seconds": round(elapsed, 3),
            "gpu_after": after,
            "gpu_peak_used_mib": peak_used,
            "gpu_min_free_mib": min_free,
            "gpu_sample_count": sample_count,
            "disk_free_after_bytes": shutil.disk_usage(EXP).free,
            "droid_checkpoint_sha256_after": sha256(WEIGHTS),
            "end_time_local": datetime.now().astimezone().isoformat(),
        }
    )
    record["status"] = "PROCESS_EXITED" if return_code == 0 else "FAILED"
    if return_code == 0:
        artifacts = parse_video_artifacts(output_root / scene, int(seq["expected_rgb"]))
        record["artifacts"] = artifacts
        if not artifacts["artifacts_ok"]:
            record["status"] = "ARTIFACT_VALIDATION_FAILED"
    near_limit = min_free < 1024
    record["preflight_memory_near_limit"] = near_limit
    if return_code == 0 and record["status"] == "PROCESS_EXITED":
        record["status"] = "COMPLETE_NEAR_LIMIT" if near_limit else "COMPLETE"
    record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
    print(f"ATTEMPT_DIR {attempt_dir}")
    print(f"LOG {log_path}")
    return 0 if return_code == 0 and record["status"] in ("COMPLETE", "COMPLETE_NEAR_LIMIT") else 1


if __name__ == "__main__":
    raise SystemExit(main())
