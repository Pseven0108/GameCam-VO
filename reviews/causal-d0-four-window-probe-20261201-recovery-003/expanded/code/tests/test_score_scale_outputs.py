import importlib.util
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).with_name("score_scale_outputs.py")
SPEC = importlib.util.spec_from_file_location("score_scale_outputs_under_test", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


@pytest.mark.parametrize(
    "arm,expected",
    [("D0", [52, 23, 34, 20]), ("D1", [52, 28, 35, 20])],
)
def test_keyframe_counts_come_from_complete_run_receipts(arm, expected):
    protocol = MOD.read(MOD.ROOT / "PROTOCOL.json")
    actual = [MOD.read_json_keyframes(w["window"], arm) for w in protocol["windows"]]
    assert actual == expected


def test_unknown_arm_is_rejected():
    with pytest.raises(ValueError, match="Unknown arm"):
        MOD.read_json_keyframes("train_004_01658-01721", "D2")


def test_full_frame_export_is_not_used_as_keyframe_count():
    protocol = MOD.read(MOD.ROOT / "PROTOCOL.json")
    for w in protocol["windows"]:
        assert MOD.read_json_keyframes(w["window"], "D0") != 64


def test_uniform_scale_preserves_sim3_shape_and_rotation():
    evaluator = MOD.load_eval()
    t = np.linspace(0.0, 2.0, 64)
    poses = np.repeat(np.eye(4)[None, :, :], len(t), axis=0)
    poses[:, 0, 3] = t + 0.03 * np.sin(2.0 * t)
    poses[:, 1, 3] = 0.2 * np.sin(t)
    poses[:, 2, 3] = 0.1 * np.cos(t)
    gt = poses.copy()
    gt[:, :3, 3] *= 1.7
    scaled = poses.copy()
    scaled[:, :3, 3] *= 1.7
    ids = np.arange(64)
    raw = MOD.metrics(evaluator, poses, gt, ids)
    corrected = MOD.metrics(evaluator, scaled, gt, ids)
    assert abs(raw["ate_sim3_rmse"] - corrected["ate_sim3_rmse"]) < 1e-10
    assert abs(raw["raw_rpe1_rotation_rmse_deg"] - corrected["raw_rpe1_rotation_rmse_deg"]) < 1e-10
    assert corrected["raw_rpe1_translation_rmse"] < raw["raw_rpe1_translation_rmse"]


def test_adjacent_keyframe_rpe_uses_sequence_neighbors_not_rgb_gap_one():
    ids = np.array([0, 2, 5, 9, 14])
    est = np.repeat(np.eye(4)[None, :, :], len(ids), axis=0)
    est[:, 0, 3] = np.arange(len(ids), dtype=float)
    truth = est.copy()
    truth[:, 0, 3] *= 1.5
    got = MOD.adjacent_keyframe_rpe(est, truth, ids)
    assert got["adjacent_kf_pairs"] == 4
    assert got["adjacent_kf_translation_rmse"] == pytest.approx(0.5)
    assert got["adjacent_kf_rotation_rmse_deg"] == pytest.approx(0.0, abs=1e-12)
    assert got["median_adjacent_kf_rgb_gap"] == pytest.approx(3.5)
