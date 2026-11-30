import importlib.util
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("replay_scale_outputs_tested", ROOT / "replay_scale_outputs.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)
SETTINGS = dict(minimum_admitted_keyframes=5, maximum_between_frame_log_mad=0.1,
                eta=0.15, delta_step=float(np.log(1.05)), log_bounds=[-2.3025850929940455, 2.995732273553991])


def event(t, scale=1.2, mad=0.05, half=0.03, support=True):
    return dict(input_timestamp=t, settled_timestamps=list(range(t-5, t)),
                excluded_current_candidate=True,
                observation=dict(status="ESTIMATED" if support else "BLOCKED",
                                 admitted_frames=5 if support else 0,
                                 log_scale=float(np.log(scale)),
                                 between_frame_log_mad=mad,
                                 first_half_frames=5 if half is not None else 0,
                                 second_half_frames=5 if half is not None else 0,
                                 half_log_difference=half),
                per_keyframe=[dict(index=t-5+i, admitted=True, log_scale=float(np.log(scale))+i*0.001)
                              for i in range(5)])


def emissions():
    c2w = np.repeat(np.eye(4, dtype=float)[None], 3, axis=0)
    c2w[:, 0, 3] = [0., 1., 3.]
    return dict(timestamps=np.array([0, 1, 2]), emitted_at=np.array([0, 1, 2]), c2w=c2w)


class ReplayGateTests(unittest.TestCase):
    def test_initial_mad_gate_rejects_high_dispersion(self):
        passed, reason = MOD.event_pass(event(6, mad=0.3), SETTINGS, True, False)
        self.assertFalse(passed)
        self.assertEqual(reason, "HOLD_BETWEEN_FRAME_MAD")

    def test_initial_mad_gate_accepts_within_threshold(self):
        passed, reason = MOD.event_pass(event(6, mad=0.08), SETTINGS, True, False)
        self.assertTrue(passed)
        self.assertEqual(reason, "PASS")

    def test_half_gate_rejects_missing_half_support(self):
        e = event(6, mad=0.05, half=None)
        passed, reason = MOD.event_pass(e, SETTINGS, True, True)
        self.assertFalse(passed)
        self.assertEqual(reason, "HOLD_HALF_SPLIT_UNAVAILABLE")

    def test_half_gate_rejects_half_disagreement(self):
        passed, reason = MOD.event_pass(event(6, half=0.2), SETTINGS, True, True)
        self.assertFalse(passed)
        self.assertEqual(reason, "HOLD_HALF_SPLIT_DISAGREEMENT")

    def test_half_gate_accepts_supported_consistent_halves(self):
        passed, reason = MOD.event_pass(event(6, mad=0.05, half=0.08), SETTINGS, True, True)
        self.assertTrue(passed)
        self.assertEqual(reason, "PASS")

    def test_raw_median_keeps_support_only_initialization(self):
        online, trace, _, summary = MOD.replay(
            [event(6, scale=1.4, mad=0.3)], emissions(), "CAUSAL_RAW_MEDIAN", SETTINGS)
        self.assertEqual(summary["status"], "ESTIMATED")
        self.assertAlmostEqual(summary["terminal_scale"], 1.4, places=12)
        self.assertEqual(len(online["timestamps"]), 3)

    def test_damped_gate_rejects_bad_first_observation_then_initializes(self):
        online, trace, _, summary = MOD.replay(
            [event(6, scale=1.4, mad=0.3), event(7, scale=1.2, mad=0.05)],
            emissions(), "CAUSAL_DAMPED_GATED_INIT_MAD", SETTINGS)
        self.assertEqual(summary["initialized_at"], 7)
        self.assertEqual(trace[0]["action"], "HOLD_BETWEEN_FRAME_MAD")
        self.assertTrue(trace[1]["action"].startswith("INITIALIZE"))

    def test_damped_gate_delta_step_is_bounded(self):
        online, trace, _, summary = MOD.replay(
            [event(6, scale=1., mad=0.01), event(7, scale=4., mad=0.01)],
            emissions(), "CAUSAL_DAMPED_GATED_INIT_MAD", SETTINGS)
        self.assertEqual(summary["damped_updates"], 1)
        self.assertAlmostEqual(summary["terminal_scale"], 1.05, places=10)

    def test_no_admitted_support_falls_back_to_raw_at_window_end(self):
        online, trace, _, summary = MOD.replay(
            [event(6, support=False)], emissions(), "CAUSAL_DAMPED_GATED_INIT_MAD", SETTINGS)
        self.assertEqual(summary["status"], "INSUFFICIENT_SUPPORT")
        self.assertEqual(summary["terminal_scale"], 1.0)
        self.assertTrue(np.array_equal(online["c2w"], emissions()["c2w"]))

    def test_uniform_scale_preserves_rotation_and_origin(self):
        poses = emissions()["c2w"]
        out = MOD.scaled_trajectory(poses, 2.5)
        self.assertTrue(np.array_equal(out[:, :3, :3], poses[:, :3, :3]))
        self.assertTrue(np.array_equal(out[0, :3, 3], poses[0, :3, 3]))
        self.assertTrue(np.allclose(np.diff(out[:, :3, 3], axis=0), 2.5*np.diff(poses[:, :3, 3], axis=0)))

    def test_replay_uses_no_future_emissions(self):
        e = event(6, scale=1.1, mad=0.02)
        em = emissions()
        online, trace, states, summary = MOD.replay([e], em, "CAUSAL_RAW_MEDIAN", SETTINGS)
        self.assertTrue(np.all(online["emitted_at"] >= online["raw_emitted_at"]))
        self.assertEqual(summary["output_points"], 3)

    def test_output_rotation_is_unchanged_in_causal_chain(self):
        em = emissions()
        online, _, _, _ = MOD.replay([event(6, mad=0.01)], em, "CAUSAL_RAW_MEDIAN", SETTINGS)
        self.assertTrue(np.array_equal(online["c2w"][:, :3, :3], em["c2w"][:, :3, :3]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
