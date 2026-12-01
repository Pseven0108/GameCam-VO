"""Supplementary CPU diagnostics; never calibrate or modify scoring poses.

A fixed right-hand sensor/camera basis changes full relative-pose error while
leaving relative rotation angle magnitudes invariant. The official downtown
evaluator establishes translation ATE, not that extra rotation convention.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent


def diagnostics(gt, predicted, world_rotation):
    result = {}
    for lag in (1, 15):
        if len(gt) <= lag:
            continue
        dg = np.swapaxes(gt[:-lag, :3, :3], 1, 2) @ gt[lag:, :3, :3]
        de = np.swapaxes(predicted[:-lag, :3, :3], 1, 2) @ predicted[lag:, :3, :3]
        ag = Rotation.from_matrix(dg).magnitude()
        ae = Rotation.from_matrix(de).magnitude()
        error = np.degrees(Rotation.from_matrix(np.swapaxes(dg, 1, 2) @ de).magnitude())
        magnitude_error = np.degrees(ae - ag)
        result[f'associated_lag_{lag}'] = {
            'pairs': len(error),
            'released_convention_rotation_rpe_rmse_deg': float(np.sqrt(np.mean(error**2))),
            'rotation_angle_magnitude_rmse_deg': float(np.sqrt(np.mean(magnitude_error**2))),
            'gt_angle_median_deg': float(np.degrees(np.median(ag))),
            'predicted_angle_median_deg': float(np.degrees(np.median(ae))),
            'angle_magnitude_is_not_full_rotation_rpe': True,
        }
    # This examines whether a basis mismatch is plausible. It does not derive
    # or apply an extrinsic calibration to either trajectory.
    aligned_rotations = world_rotation @ predicted[:, :3, :3]
    bases = np.swapaxes(aligned_rotations, 1, 2) @ gt[:, :3, :3]
    variation = np.degrees(Rotation.from_matrix(np.swapaxes(bases[:1], 1, 2) @ bases).magnitude())
    result['implied_basis_variation_from_first_deg'] = {
        'median': float(np.median(variation)), 'p95': float(np.quantile(variation, .95)),
        'not_an_independent_calibration': True,
    }
    return result


def selfcheck():
    n = 50
    prediction = np.repeat(np.eye(4)[None], n, axis=0)
    prediction[:, :3, :3] = Rotation.from_euler('xyz', np.column_stack((
        np.linspace(0, .6, n), np.linspace(0, .4, n)**2, np.linspace(0, -.3, n)))).as_matrix()
    left = Rotation.from_euler('xyz', [.2, -.3, .4]).as_matrix()
    right = Rotation.from_euler('xyz', [.6, .3, -.8]).as_matrix()
    gt = prediction.copy()
    gt[:, :3, :3] = left @ prediction[:, :3, :3] @ right
    value = diagnostics(gt, prediction, left)
    assert value['associated_lag_15']['released_convention_rotation_rpe_rmse_deg'] > 1
    assert value['associated_lag_15']['rotation_angle_magnitude_rmse_deg'] < 1e-12
    assert value['implied_basis_variation_from_first_deg']['p95'] < 1e-12
    return {'fixed_sensor_basis_confounds_full_rotation_rpe': True,
            'rotation_angle_magnitudes_invariant': True, 'no_input_pose_modification': True}


def main():
    rows = []
    for folder in sorted((HERE / 'evaluation').iterdir()):
        if not (folder / 'scoring_poses.npz').exists():
            continue
        summary = json.loads((folder / 'summary.json').read_text())
        alignment = json.loads((folder / 'alignment_details.json').read_text())
        a = alignment['alignments'].get('Sim3')
        if a is None:
            continue
        with np.load(folder / 'scoring_poses.npz', allow_pickle=False) as arrays:
            value = diagnostics(arrays['gt'], arrays['predicted_raw'], np.array(a['rotation']))
        rows.append({'attempt_id': summary['attempt_id'], 'sequence': summary['sequence'],
                     'group': summary['group'], **value})
    report = {
        'analytic_selfcheck': selfcheck(), 'runs_audited': len(rows), 'results': rows,
        'scoring_poses_changed': False, 'extrinsic_calibration_applied': False,
        'official_downtown_source': 'scripts_eval/evaluate_droidw.py:align_traj reads xyzw and evaluates translation APE; no camera/GT right-basis calibration or rotation RPE.',
        'limitation': 'Released downtown GT is used as supplied. A sensor/camera-frame ambiguity can affect raw translation and rotation RPE. Similar rotation magnitudes and a nearly constant implied basis support checking this ambiguity; they do not prove a calibrated extrinsic.',
    }
    path = HERE / 'evaluation' / 'POSE_CONVENTION_DIAGNOSTICS.json'
    path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'CPU_DIAGNOSTICS_COMPLETE', 'runs': len(rows), 'path': str(path)}))


if __name__ == '__main__':
    main()
