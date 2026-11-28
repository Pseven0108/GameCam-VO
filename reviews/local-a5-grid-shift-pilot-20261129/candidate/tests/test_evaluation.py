"""Independent known-answer checks for the offline metric definitions; CPU only."""
import pathlib
import sys
import unittest

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'src'))
from evaluation import evaluate, fit_alignment, rpe


def trajectory():
    t = np.linspace(0, 1, 64)
    poses = np.repeat(np.eye(4)[None], 64, axis=0)
    poses[:, :3, 3] = np.stack([3*t, t*t, np.sin(3*t)], axis=1)
    return poses


class EvaluationKnownAnswers(unittest.TestCase):
    def test_identical_trajectory(self):
        poses = trajectory()
        scores, _ = evaluate(poses, poses, np.arange(1658, 1722))
        self.assertLess(scores['ate_sim3_rmse'], 1e-12)
        self.assertLess(scores['ate_se3_rmse'], 1e-12)
        self.assertLess(scores['rpe15_translation_rmse'], 1e-12)
        self.assertAlmostEqual(scores['raw_path_ratio'], 1.0)

    def test_sim3_removes_only_one_global_scale(self):
        truth = trajectory()
        pred = truth.copy()
        pred[:, :3, 3] *= 2.5
        scores, _ = evaluate(pred, truth, np.arange(64))
        self.assertLess(scores['ate_sim3_rmse'], 1e-12)
        self.assertGreater(scores['ate_se3_rmse'], 0.5)
        self.assertAlmostEqual(scores['global_sim3_scale'], 0.4)
        self.assertAlmostEqual(scores['raw_path_ratio'], 2.5)

    def test_global_rigid_transform(self):
        truth = trajectory()
        transform = np.eye(4)
        transform[:3, :3] = Rotation.from_euler('xyz', [20, -13, 42], degrees=True).as_matrix()
        transform[:3, 3] = [8, -2, 5]
        pred = transform @ truth
        scores, _ = evaluate(pred, truth, np.arange(64))
        self.assertLess(scores['ate_se3_rmse'], 1e-12)
        self.assertLess(scores['rpe1_rotation_rmse_deg'], 1e-11)

    def test_rpe_uses_actual_frame_ids(self):
        identity = np.repeat(np.eye(3)[None], 4, axis=0)
        positions = np.zeros((4, 3))
        ids = np.array([1, 2, 4, 7])
        self.assertEqual(rpe(positions, identity, positions, identity, ids, 1)['pairs'], 1)
        self.assertEqual(rpe(positions, identity, positions, identity, ids, 3)['pairs'], 2)

    def test_relative_translation_and_rotation(self):
        ids = np.arange(4)
        identity = np.repeat(np.eye(3)[None], 4, axis=0)
        gt_pos = np.stack([ids, np.zeros(4), np.zeros(4)], axis=1)
        pred_pos = 2 * gt_pos
        pred_rot = Rotation.from_euler('z', 5*ids, degrees=True).as_matrix()
        result = rpe(pred_pos, pred_rot, gt_pos, identity, ids, 1)
        expected = []
        for i in range(3):
            expected.append(pred_rot[i].T @ np.array([2., 0., 0.]) - np.array([1., 0., 0.]))
        self.assertAlmostEqual(result['translation_rmse'], np.sqrt(np.mean(np.sum(np.square(expected), axis=1))))
        self.assertAlmostEqual(result['rotation_rmse_deg'], 5.0)

    def test_nonconstant_scale_is_not_removed(self):
        truth = trajectory()
        pred = truth.copy()
        pred[:, :3, 3] *= np.linspace(1, 3, 64)[:, None]
        scores, _ = evaluate(pred, truth, np.arange(64))
        self.assertGreater(scores['ate_sim3_rmse'], 0.01)

    def test_invalid_rotation_rejected(self):
        truth = trajectory()
        invalid = truth.copy()
        invalid[0, 0, 0] = -1
        with self.assertRaises(ValueError):
            evaluate(invalid, truth, np.arange(64))

    def test_degenerate_alignment_rejected(self):
        with self.assertRaises(ValueError):
            fit_alignment(np.zeros((64, 3)), np.zeros((64, 3)), True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
