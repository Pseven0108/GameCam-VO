"""Reconcile sealed terminal receipts and independently recompute final64 metrics on CPU."""
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

BASE = Path(__file__).resolve().parent
OPS = BASE.parent
GAMECAM = OPS.parent
TASK_R12 = OPS / 'TASK011E_ARCHIVE_RECOVERY_R12_20261130/repo/experiments/TASK011E'
SCORE_CACHE = OPS / 'TASK011E_TENSORBOARD_MULTI_METHOD_20261128'
R4 = Path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write_csv(path, rows):
    if not rows:
        raise ValueError(f'No rows for {path.name}')
    columns = list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def stats(rows, field):
    vals = [float(r[field]) for r in rows if r.get(field) is not None and math.isfinite(float(r[field]))]
    if not vals:
        return dict(n=0, mean=None, median=None, sd=None, min=None, max=None)
    return dict(n=len(vals), mean=float(np.mean(vals)), median=float(np.median(vals)),
                sd=float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0,
                min=min(vals), max=max(vals))


def load_comparison_math(config):
    path = SCORE_CACHE / 'comparison_math.py'
    # Execute the frozen scoring helper under a non-main module identity so
    # its CLI guard does not run during import-style loading.
    scope = dict(BASE=SCORE_CACHE, __name__='task011e_frozen_comparison_math', __file__=str(path))
    exec(compile(path.read_text(encoding='utf-8'), str(path), 'exec'), scope)
    # The scoring helper binds its own immutable frozen-scoring file hash.
    return scope


def main():
    out = BASE / 'results'
    out.mkdir(parents=True, exist_ok=True)
    captured = json.loads((BASE / 'evidence/R12_LATEST_TERMINALS.json').read_text(encoding='utf-8'))
    config = json.loads((SCORE_CACHE / 'CONFIG.json').read_text(encoding='utf-8'))
    gpu_inputs = json.loads((TASK_R12 / 'configs/GPU_INPUTS.json').read_text(encoding='utf-8'))
    protocol = json.loads((TASK_R12 / 'configs/END_TO_END_PROTOCOL.json').read_text(encoding='utf-8'))
    windows = {w['window_id']: w for w in gpu_inputs['windows']}
    if len(windows) != 19 or len(captured['rows']) != 285:
        raise ValueError('Frozen schedule or terminal count mismatch')

    gt_audit = []
    for wid, w in config['windows'].items():
        gt_path = Path(w['GT_path'])
        actual = sha(gt_path)
        if actual != w['GT_sha256']:
            raise ValueError(f'GT identity mismatch: {wid}')
        with np.load(gt_path, allow_pickle=False) as z:
            ids = z['rgb_ids'].copy()
            camera_ids = z['camera_ids'].copy()
            gt = z['gt_c2w'].copy()
        if ids.shape != (64,) or not np.array_equal(np.diff(ids), np.ones(63, dtype=ids.dtype)):
            raise ValueError(f'GT RGB frame sequence malformed: {wid}')
        if not np.array_equal(camera_ids, ids - 1) or gt.shape != (64, 4, 4) or not np.isfinite(gt).all():
            raise ValueError(f'GT frame mapping or poses invalid: {wid}')
        gt_audit.append(dict(window=wid, bytes=gt_path.stat().st_size, sha256=actual,
                             frame_count=len(ids), rgb_first=int(ids[0]), rgb_last=int(ids[-1]),
                             camera_first=int(camera_ids[0]), camera_last=int(camera_ids[-1]),
                             camera_mapping='RGB-1', config_sha256=w['GT_sha256']))
    if len(gt_audit) != 19:
        raise ValueError('Expected 19 independently identified offline GT files')

    captured_by_key = {r['job_key']: r for r in captured['rows']}
    if len(captured_by_key) != 285:
        raise ValueError('Duplicate or missing terminal identities')
    old_scores = {}
    for p in (SCORE_CACHE / 'scores').glob('*.json'):
        x = json.loads(p.read_text(encoding='utf-8'))
        if x['job_key'] in old_scores:
            raise ValueError('Duplicate cached score identity')
        old_scores[x['job_key']] = x
    if len(old_scores) != 270:
        raise ValueError('Expected exact 270-entry prior score cache')

    math_scope = load_comparison_math(config)
    frozen = math_scope['frozen_functions'](config)
    input_config = json.loads((TASK_R12 / 'configs/GPU_INPUTS.json').read_text(encoding='utf-8'))
    expected_jobs = []
    for seed in protocol['seeds']:
        for wid in windows:
            for arm in protocol['arms']:
                expected_jobs.append(f's{seed}_{wid}_{arm}')
    if len(expected_jobs) != 285 or set(expected_jobs) != set(captured_by_key):
        raise ValueError('Terminal identities differ from frozen 19x3x5 experiment')

    metric_rows = []
    recalc_checks = []
    outcome_rows = []
    failures = []
    for key in expected_jobs:
        rec = captured_by_key[key]
        seed = int(rec['seed'])
        arm = rec['arm']
        wid = rec['window']
        if rec['status'] != rec['terminal']['status']:
            raise ValueError('Terminal status identity mismatch ' + key)
        base = dict(order=rec['order'], job_key=key, seed=seed, arm=arm, window=wid,
                    sequence=rec['terminal'].get('sequence', windows[wid]['sequence']),
                    environment=rec['terminal'].get('environment', windows[wid]['environment']),
                    status=rec['status'], terminal_sha256=rec['terminal_sha256'])
        if rec['status'] != 'COMPLETE':
            failure = dict(base)
            exc = rec['terminal'].get('failure_class') or rec['terminal'].get('error') or rec['terminal'].get('reason')
            failure['failure_reason_recorded_in_terminal'] = exc
            outcome_rows.append(failure)
            failures.append(failure)
            continue

        score = old_scores.get(key)
        if not score or score['status'] != 'SCORED_FINAL64':
            raise ValueError('Missing frozen final64 score for ' + key)
        if score['terminal_sha256'] != rec['terminal_sha256']:
            raise ValueError('Score terminal SHA does not match final terminal ' + key)
        if score['trajectory_sha256'] != rec['trajectory_sha256']:
            raise ValueError('Score trajectory SHA does not match final output ' + key)
        traj = Path(score['trajectory_path'])
        if sha(traj) != rec['trajectory_sha256'] or traj.stat().st_size != rec['trajectory_bytes']:
            raise ValueError('Local trajectory full-read identity mismatch ' + key)
        win_score = config['windows'][wid]
        with np.load(traj, allow_pickle=False) as z:
            pred = z['c2w_xyzw'].astype(np.float64)
            ids = z['rgb_ids'].copy()
        gt_path = Path(win_score['GT_path'])
        with np.load(gt_path, allow_pickle=False) as z:
            gt_ids = z['rgb_ids'].copy()
            camera_ids = z['camera_ids'].copy()
            truth = z['gt_c2w'].copy()
        if pred.shape != (64, 7) or not np.isfinite(pred).all() or not np.array_equal(ids, gt_ids):
            raise ValueError('Trajectory is not complete 64-frame or not paired by exact RGB IDs ' + key)
        if not np.array_equal(camera_ids, ids - 1):
            raise ValueError('Camera ID mapping mismatch ' + key)
        recalculated, _curves = math_scope['curves_and_metrics'](pred, truth, ids, frozen)
        cached = score['metrics']
        compared = sorted(set(recalculated) & set(cached))
        max_abs = 0.0
        for metric in compared:
            a = float(recalculated[metric]); b = float(cached[metric])
            delta = abs(a - b)
            max_abs = max(max_abs, delta)
            if not np.isclose(a, b, rtol=1e-10, atol=1e-10):
                raise ValueError(f'Score reproduction mismatch {key} {metric}: {a} vs {b}')
        if not compared:
            raise ValueError('No common reproduced metrics for ' + key)
        recalc_checks.append(dict(job_key=key, trajectory_sha256=rec['trajectory_sha256'],
                                  gt_sha256=win_score['GT_sha256'], metrics_reproduced=len(compared),
                                  maximum_absolute_difference=max_abs, passed=True))
        result = {**base, **recalculated}
        result.update(runtime_tracking_child_seconds=rec['tracking']['seconds'],
                      peak_allocated_bytes=rec['tracking']['peak_allocated_bytes'],
                      peak_reserved_bytes=rec['tracking']['peak_reserved_bytes'],
                      processed_frames=rec['tracking']['frames'], keyframes=rec['tracking']['keyframes'],
                      trajectory_bytes=rec['trajectory_bytes'], trajectory_sha256=rec['trajectory_sha256'],
                      gt_sha256=win_score['GT_sha256'], score_reproduced=True)
        metric_rows.append(result)
        outcome_rows.append(result)

    if len(metric_rows) != 270 or len(failures) != 15:
        raise ValueError(f'Expected 270 successes/15 failures, got {len(metric_rows)}/{len(failures)}')
    if 'torch' in sys.modules:
        raise RuntimeError('Torch imported in CPU-only scoring process')

    metric_by_key = {r['job_key']: r for r in metric_rows}
    by_arm = []
    primary = 'ate_sim3_path_pct'
    for arm in protocol['arms']:
        group = [r for r in metric_rows if r['arm'] == arm]
        planned = [r for r in outcome_rows if r['arm'] == arm]
        row = dict(arm=arm, planned=len(planned), complete=len(group), failed=len(planned)-len(group),
                   completion_rate=len(group)/len(planned))
        for m in (primary, 'ate_sim3_rmse', 'ate_se3_rmse', 'scale_est_to_gt',
                  'rpe_t_sim3_offset_1', 'rpe_r_deg_offset_1', 'rpe_t_sim3_offset_15',
                  'rpe_r_deg_offset_15', 'rpe_t_sim3_offset_60', 'rpe_r_deg_offset_60'):
            s = stats(group, m)
            for suffix in ('mean', 'median', 'sd', 'min', 'max'):
                row[m + '_' + suffix] = s[suffix]
        by_arm.append(row)

    by_env = []
    envs = sorted({r['environment'] for r in metric_rows})
    for env in envs:
        for arm in protocol['arms']:
            group = [r for r in metric_rows if r['environment'] == env and r['arm'] == arm]
            planned = [r for r in outcome_rows if r['environment'] == env and r['arm'] == arm]
            s = stats(group, primary)
            by_env.append(dict(environment=env, arm=arm, planned=len(planned), complete=len(group),
                               failures=len(planned)-len(group), completion_rate=len(group)/len(planned) if planned else None,
                               primary_metric=primary, n=s['n'], mean=s['mean'], median=s['median'], sd=s['sd']))

    by_seed = []
    for seed in protocol['seeds']:
        for arm in protocol['arms']:
            group = [r for r in metric_rows if r['seed'] == seed and r['arm'] == arm]
            s = stats(group, primary)
            by_seed.append(dict(seed=seed, arm=arm, planned=19, complete=len(group), failed=19-len(group),
                                completion_rate=len(group)/19, primary_metric=primary,
                                n=s['n'], mean=s['mean'], median=s['median'], sd=s['sd']))

    windows_meta = {k: v for k, v in windows.items()}
    paired_seed_rows = []
    by_sequence = {}
    for wid, meta in windows_meta.items():
        diffs = []
        for seed in protocol['seeds']:
            a = metric_by_key.get(f's{seed}_{wid}_A5')
            b = metric_by_key.get(f's{seed}_{wid}_A7')
            if a and b:
                d = float(a[primary] - b[primary])
                diffs.append(d)
                paired_seed_rows.append(dict(sequence=meta['sequence'], window=wid, seed=seed,
                                             A5_primary=a[primary], A7_primary=b[primary],
                                             A5_minus_A7=d, negative_favours_A5=True))
        if diffs:
            by_sequence[meta['sequence']] = dict(window=wid, environment=meta['environment'],
                                                  common_seed_count=len(diffs),
                                                  common_seeds=';'.join(str(s) for s in protocol['seeds'] if metric_by_key.get(f's{s}_{wid}_A5') and metric_by_key.get(f's{s}_{wid}_A7')),
                                                  mean_A5_minus_A7=float(np.mean(diffs)),
                                                  median_A5_minus_A7=float(np.median(diffs)),
                                                  A5_better_seed_fraction=float(np.mean(np.asarray(diffs) < 0)),
                                                  A5_minus_A7_seed_SD=float(np.std(diffs, ddof=1)) if len(diffs)>1 else 0.0)
    seq_rows = [dict(sequence=s, **v) for s, v in sorted(by_sequence.items())]
    if len(seq_rows) != 18 or any(r['common_seed_count'] != 3 for r in seq_rows):
        raise ValueError('Primary comparison not the registered 18-sequence x 3-seed complete-pair design')
    values = np.asarray([r['mean_A5_minus_A7'] for r in seq_rows], dtype=np.float64)
    rng = np.random.default_rng(int(protocol['bootstrap_seed']))
    draws = rng.integers(0, len(values), size=(int(protocol['bootstrap_repetitions']), len(values)))
    boot = values[draws].mean(axis=1)
    paired_all = [r['A5_minus_A7'] for r in paired_seed_rows]
    primary_summary = dict(
        contrast='A5 minus A7; negative favours A5', metric=primary,
        planned_windows=19, paired_scored_sequences=len(seq_rows),
        seed_pairs=len(paired_seed_rows), all_three_seeds_common=True,
        estimate_mean_sequence_cluster_effect=float(values.mean()),
        median_sequence_cluster_effect=float(np.median(values)),
        sequence_clusters_favouring_A5=int(np.sum(values < 0)),
        sequence_clusters_favouring_A7=int(np.sum(values > 0)),
        sequence_clusters_tied=int(np.sum(values == 0)),
        mean_raw_seed_pair_difference=float(np.mean(paired_all)),
        bootstrap=dict(cluster='source sequence', repetitions=protocol['bootstrap_repetitions'],
                       seed=protocol['bootstrap_seed'], confidence_level=protocol['confidence_level'],
                       method='percentile bootstrap over 18 source-sequence mean paired effects',
                       ci_low=float(np.quantile(boot, .025)), ci_high=float(np.quantile(boot, .975))),
        failures_not_imputed=True,
        completion_rate_A5=sum(r['arm']=='A5' and r['status']=='COMPLETE' for r in outcome_rows)/57,
        completion_rate_A7=sum(r['arm']=='A7' and r['status']=='COMPLETE' for r in outcome_rows)/57,
        completion_rate_difference_pp=100*(sum(r['arm']=='A5' and r['status']=='COMPLETE' for r in outcome_rows)/57 - sum(r['arm']=='A7' and r['status']=='COMPLETE' for r in outcome_rows)/57),
        noninferiority_margin_percentage_points=protocol['completion_noninferiority_margin_percentage_points'])

    # Failure signatures are based on all 15 immutable terminal receipts.
    failure_rows = []
    for f in failures:
        original = captured_by_key[f['job_key']]
        term = original['terminal']
        arts = {a['path'].split('/')[-1]: a for a in term.get('artifacts', [])}
        failure_rows.append({**f,
            'initialized':term.get('initialized'),
            'algorithm_failure_artifact_sha256':arts.get('ALGORITHM_FAILURE.json', {}).get('sha256'),
            'child_exception_artifact_sha256':arts.get('CHILD_EXCEPTION.json', {}).get('sha256'),
            'tracking_initialization_failed':True,
            'root_cause_established':False})

    write_csv(out/'TASK011E_ALL_285_OUTCOMES.csv', outcome_rows)
    write_csv(out/'TASK011E_270_RECALCULATED_METRICS.csv', metric_rows)
    write_csv(out/'TASK011E_SUMMARY_BY_ARM.csv', by_arm)
    write_csv(out/'TASK011E_SUMMARY_BY_ENVIRONMENT.csv', by_env)
    write_csv(out/'TASK011E_SUMMARY_BY_SEED.csv', by_seed)
    write_csv(out/'TASK011E_A5_A7_SEED_PAIRED.csv', paired_seed_rows)
    write_csv(out/'TASK011E_A5_A7_SEQUENCE_CLUSTERS.csv', seq_rows)
    write_csv(out/'TASK011E_FAILURES.csv', failure_rows)
    with (out/'TASK011E_GT_IDENTITY.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(gt_audit[0]))
        w.writeheader(); w.writerows(gt_audit)

    summary = dict(status='SCORED_AND_RECONCILED', captured_at_unix=captured['when'],
                   remote_gpu=captured['gpu'], remote_gpu_processes=captured['gpu_processes'],
                   remote_free_GiB=captured['free_bytes']/2**30, shutdown=False,
                   planned=285, complete=270, initialization_failed=15,
                   complete_per_arm=54, planned_per_arm=57, evaluated_full64=270,
                   gt_files_verified=19, gt_identity_mismatches=0,
                   trajectories_sha_verified=270, trajectories_identity_mismatches=0,
                   terminal_identity_matches=270, frozen_score_reproduction_passes=270,
                   maximum_absolute_score_reproduction_difference=max(r['maximum_absolute_difference'] for r in recalc_checks),
                   score_metrics_reproduced=sorted(set.intersection(*(set(json.loads(p.read_text(encoding='utf-8'))['metrics']) for p in (SCORE_CACHE/'scores').glob('*.json')))),
                   torch_imported=('torch' in sys.modules), gpu_calls=0,
                   failures_all_same_window=sorted(set(r['window'] for r in failures))==['val_031_00311-00374'],
                   failures_all_status_initialization_failed=all(r['status']=='INITIALIZATION_FAILED' for r in failures),
                   primary_A5_minus_A7=primary_summary,
                   scoring_protocol=dict(trajectory='Final BA + Filler full64-frame output',
                       units='VIPER game-coordinate units; not asserted meters',
                       alignment='One global Sim3 fit per complete trajectory',
                       RPE='single global Sim3 only; no per-offset fit',
                       failure_handling='No imputation; initialization failures remain in completion denominator',
                       historical_exposure=True, blind_validation=False,
                       frozen_scorer=config['frozen_scorer'], frozen_scorer_sha256=config['frozen_scorer_sha256']))
    (out/'TASK011E_SCORE_RECONCILIATION.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')
    (out/'TASK011E_PRIMARY_STATISTICS.json').write_text(json.dumps(primary_summary, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')
    (out/'TASK011E_SCORE_REPRODUCTION.json').write_text(json.dumps(dict(status='PASS',runs=len(recalc_checks),checks=recalc_checks), indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps(dict(status=summary['status'], complete=270, failed=15,
                          mean_primary_by_arm={r['arm']:r[primary+'_mean'] for r in by_arm},
                          primary_A5_minus_A7=primary_summary,
                          score_reproduction_max_abs=summary['maximum_absolute_score_reproduction_difference'],
                          torch_imported=summary['torch_imported'], gpu_calls=0), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
