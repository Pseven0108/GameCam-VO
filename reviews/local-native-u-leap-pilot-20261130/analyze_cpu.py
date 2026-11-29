"""Post-run CPU scoring and an independent audit of recorded interventions.

This file is not imported by prediction, tracking or the one-shot scheduler.
Ground truth is first opened only after all four GPU conditions complete.
"""
import csv
import datetime
import importlib.util
import json
import pathlib
import sys
from collections import Counter

import numpy as np
from scipy.spatial.transform import Rotation

from pilot_utils import ROOT, DATA, plan, sha, verify_lock, write

sys.path.insert(0, str(ROOT / 'candidate/src'))
from evaluation import evaluate, fit_alignment, rpe

FROZEN_SCORER = pathlib.Path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py')


def table(path, rows):
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def audit_arm(arm, settings):
    folder = ROOT / 'candidate/outputs' / arm
    complete = read(folder / 'COMPLETE.json')
    assert complete['status'] == 'COMPLETE' and complete['frames'] == 64
    assert complete['trajectory_sha256'] == sha(folder / 'trajectory.npz')
    calls = [json.loads(s) for s in (folder / 'BA_CALLS.jsonl').read_text().splitlines()]
    assert [c['call'] for c in calls] == list(range(1, len(calls) + 1))
    phases = dict(Counter(c['stage'] for c in calls))
    controlled = [c for c in calls if c['controlled']]
    assert all(c['stage'] == settings['motion_scope'].replace('_ONLY', '') for c in controlled)
    assert all(c['native_iterations'] == 2 and c['source_UBA'] and not c['bidirectional_UBA'] for c in controlled)
    assert not any(c['controlled'] for c in calls if c['stage'] != 'FRONTEND_MAIN_LOOP_LOCAL_BA')
    assert all(c['gamma_depth'] == settings['gamma_depth'] for c in calls)
    assert (not controlled) if arm == 'BASE_U' else bool(controlled)
    assert phases.get('FINAL_GLOBAL_BA') == 19
    assert not any(c['update_uncertainty'] for c in calls if c['stage'] == 'FINAL_GLOBAL_BA')
    with np.load(folder / 'frontend_state.npz') as a, np.load(folder / 'keyframe_state.npz') as b:
        assert np.array_equal(a['timestamps'], b['timestamps'])
        assert np.array_equal(a['U'], b['U']), 'Final BA unexpectedly changed native U'
        assert np.isfinite(b['poses_w2c']).all() and np.isfinite(b['disps']).all() and np.isfinite(b['U']).all()
        disparity_min = float(b['disps'].min())
        u_min, u_max = float(b['U'].min()), float(b['U'].max())
    all_matches = [m for c in controlled for m in c['same_state_matching']]
    assert all(m['error'] <= m['tolerance'] for m in all_matches)
    samples = []
    for path in sorted((folder / 'gate_samples').glob('*.npz')):
        with np.load(path, allow_pickle=False) as z:
            # Independent NumPy FP32 implementation of the recorded source-U factor.
            denominator = np.maximum(np.float32(45) * z['source_U'] - np.float32(35), np.float32(.1))
            uba = np.clip(np.float32(1) / denominator, np.float32(0), np.float32(1))
            expected = z['original_weight'].astype(np.float64) * uba[:, None].astype(np.float64) * z['entry_Z_valid'][:, None]
            mass_error = float(np.max(np.abs(expected - z['entry_mass'])))
            assert np.allclose(expected, z['entry_mass'], atol=2e-7, rtol=2e-6)
            assert np.all((z['applied_gate'] > 0) & (z['applied_gate'] <= 1))
            matching_relative_errors = []
            for source in np.unique(z['ii']):
                selected = z['ii'] == source
                base = expected[selected].sum()
                spatial = (expected[selected] * z['spatial_gate'][selected, None]).sum()
                uniform = (expected[selected] * z['uniform_gate'][selected, None]).sum()
                coefficient = spatial / base if base else 1.
                assert np.allclose(z['uniform_gate'][selected], coefficient, atol=1e-7, rtol=2e-6)
                relative = float(abs(uniform - spatial) / max(spatial, 1.))
                assert relative <= settings['mass_relative_tolerance']
                matching_relative_errors.append(relative)
            desired = z['uniform_gate'] if arm == 'UNIFORM_U' else z['spatial_gate']
            assert np.array_equal(z['applied_gate'], desired)
            if arm in ('LEAP_U', 'UNIFORM_U'):
                assert set(np.unique(z['spatial_gate']).tolist()) <= {.5, 1.}
                # Cross-chunk edges must be exactly neutral in the spatial field.
                source_times = z['timestamps'][z['ii']].astype(int)
                target_times = z['timestamps'][z['jj']].astype(int)
                cross = source_times // 16 != target_times // 16
                assert np.all(z['spatial_gate'][cross] == 1.)
            samples.append(dict(path=str(path.relative_to(ROOT)), sha256=sha(path), mass_max_abs_error=mass_error,
                                matching_max_relative_error=max(matching_relative_errors, default=0.)))
    total_visits = sum(c.get('edge_pixel_visits', 0) for c in controlled)
    lowered_visits = sum(c.get('spatial_attenuated_pixel_visits', 0) for c in controlled)
    base_mass = sum(c.get('entry_base_mass', 0) for c in controlled)
    applied_mass = sum(c.get('entry_applied_mass', 0) for c in controlled)
    matching_max = max((m['error'] / max(m['spatial_mass'], 1.) for m in all_matches), default=0.)
    row = dict(complete, arm=arm, total_native_ba_calls=len(calls), controlled_calls=len(controlled),
               phase_counts=phases, nonidentity_calls=sum(not c['identity_fastpath'] for c in controlled),
               spatial_attenuated_pixel_visits=lowered_visits, total_edge_pixel_visits=total_visits,
               spatial_attenuated_visit_percent=100 * lowered_visits / total_visits if total_visits else 0.,
               entry_mass_removed_percent=100 * (1 - applied_mass / base_mass) if base_mass else 0.,
               entry_base_mass_sum=base_mass, entry_applied_mass_sum=applied_mass,
               matching_source_groups=len(all_matches), matching_max_relative_error=matching_max,
               cross_chunk_neutral_edge_visits=sum(c.get('unsupported_cross_chunk_edges', 0) for c in controlled),
               motion_edge_visits=sum(len(c.get('motion_evidence', [])) for c in controlled),
               preclamp_negative_disparity_visit_sum=sum(c['negative_before_clamp'] for c in calls),
               final_min_disparity=disparity_min, final_U_min=u_min, final_U_max=u_max,
               final_BA_U_exactly_unchanged=True, sample_count=len(samples), samples=samples,
               adapter_seconds_sum=sum(c['adapter_seconds'] for c in calls))
    return row


def main():
    assert read(ROOT / 'SCHEDULE_COMPLETE.json')['status'] == 'COMPLETE', 'No scoring before the GPU schedule ends'
    settings = plan()
    assert not (ROOT / 'SCHEDULE_STOPPED.json').exists()
    verify_lock()
    execution = read(ROOT / 'EXECUTION_CODE_LOCK.json')
    assert execution['protocol_sha256'] == sha(ROOT / 'PROTOCOL.json')
    assert all(sha(ROOT / r['path']) == r['sha256'] for r in execution['files'])
    output = ROOT / 'results/scoring'
    output.mkdir(exist_ok=False)
    gt_path = DATA / 'offline_gt.npz'
    gt_sha = sha(gt_path)
    write(output / 'OFFLINE_SCORING_START.json', dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
          ground_truth_sha256=gt_sha, schedule_complete_sha256=sha(ROOT / 'SCHEDULE_COMPLETE.json'),
          scoring_only_after_GPU_complete=True, remote_connections=0))
    with np.load(gt_path, allow_pickle=False) as truth:
        ids = truth['rgb_ids'].copy()
        gt = truth['gt_c2w'].astype(np.float64)
    assert np.array_equal(ids, np.arange(1658, 1722)) and gt.shape == (64, 4, 4)
    # Use the existing remote-protocol scorer locally as a second code path.
    sys.path.insert(0, str(FROZEN_SCORER.parent))
    spec = importlib.util.spec_from_file_location('frozen_reference_offline_eval', FROZEN_SCORER)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    scores, diagnostics, crosschecks, interval_rows = [], [], [], []
    for arm in settings['order']:
        folder = ROOT / 'candidate/outputs' / arm
        audit = audit_arm(arm, settings)
        diagnostics.append(audit)
        with np.load(folder / 'trajectory.npz', allow_pickle=False) as trajectory:
            assert np.array_equal(trajectory['rgb_ids'], ids)
            pred = trajectory['c2w'].astype(np.float64)
        metrics, arrays = evaluate(pred, gt, ids)
        q, t, scale, rank = fit_alignment(pred[:, :3, 3], gt[:, :3, 3], True)
        for offset in [1, 15, 60]:
            for aligned, ep, er in [(True, arrays['aligned_positions'], q @ pred[:, :3, :3]),
                                    (False, pred[:, :3, 3], pred[:, :3, :3])]:
                value = rpe(ep, er, gt[:, :3, 3], gt[:, :3, :3], ids, offset)
                interval_rows.append(dict(arm=arm, alignment='global_sim3' if aligned else 'raw', offset_rgb=offset, **value))
                if aligned:
                    metrics.update({f'rpe{offset}_' + k: v for k, v in value.items()})
        xyzw = np.column_stack([pred[:, :3, 3], Rotation.from_matrix(pred[:, :3, :3]).as_quat()])
        ref_metrics, ref_intervals = reference.pose_metrics(xyzw, gt, ids, 1)
        pairs = [('ate_sim3_rmse', 'ate_sim3_rmse'), ('ate_se3_rmse', 'ate_se3_rmse'),
                 ('global_sim3_scale', 'scale_est_to_gt')]
        errors = {a: abs(metrics[a] - ref_metrics[b]) for a, b in pairs}
        assert all(v < 1e-9 for v in errors.values()), errors
        for off in [1, 15, 60]:
            ref = reference.rpe(arrays['aligned_positions'], q @ pred[:, :3, :3], gt[:, :3, 3], gt[:, :3, :3], ids, off)
            for key in ['translation_rmse', 'rotation_rmse_deg']:
                assert abs(metrics[f'rpe{off}_{key}'] - ref[key]) < 1e-9
        crosschecks.append(dict(arm=arm, primary_metric_absolute_differences=errors,
                               rpe_offsets_checked=[1, 15, 60], tolerance=1e-9, status='PASS'))
        scores.append(dict(arm=arm, frames=64, seed=43, keyframes=audit['keyframes'],
                           tracking_seconds=audit['seconds'], peak_allocated_MiB=audit['peak_allocated_bytes'] / 1024**2,
                           peak_reserved_MiB=audit['peak_reserved_bytes'] / 1024**2, **metrics))
        np.savez_compressed(output / f'{arm}_errors.npz', rgb_ids=ids,
                            aligned_positions=arrays['aligned_positions'], position_errors=arrays['position_errors'])
    base = scores[0]['ate_sim3_rmse']
    for row in scores:
        row['ate_change_percent_vs_BASE'] = 100 * (row['ate_sim3_rmse'] / base - 1)
    table(output / 'scores.csv', scores)
    table(output / 'relative_pose_errors.csv', interval_rows)
    table(output / 'intervention_summary.csv', [{k: v for k, v in r.items() if k not in ['samples', 'phase_counts']} for r in diagnostics])
    write(output / 'scores.json', dict(window=settings['window'], seed=43, units='VIPER game units; not asserted metres',
          alignment='one Sim3 fit over all 64 frames; same scale for RPE', scores=scores))
    write(output / 'INTERVENTION_AUDIT.json', dict(status='PASS', rows=diagnostics))
    write(output / 'EVALUATOR_CROSSCHECK.json', dict(status='PASS', reference_path=str(FROZEN_SCORER),
          reference_sha256=sha(FROZEN_SCORER), rows=crosschecks))
    import torch
    assert not torch.cuda.is_initialized()
    write(output / 'COMPLETE.json', dict(status='PASS', scored=4, input_lock_sha256=sha(ROOT / 'INPUT_LOCK.json'),
          execution_code_lock_sha256=sha(ROOT / 'EXECUTION_CODE_LOCK.json'),
          ground_truth_sha256=gt_sha, CUDA_initialized=False, remote_connections=0,
          utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print(json.dumps(dict(scores=scores, interventions=[{k: r[k] for k in ['arm', 'controlled_calls', 'nonidentity_calls',
          'spatial_attenuated_visit_percent', 'entry_mass_removed_percent', 'matching_max_relative_error']} for r in diagnostics]), indent=2))


if __name__ == '__main__':
    main()
