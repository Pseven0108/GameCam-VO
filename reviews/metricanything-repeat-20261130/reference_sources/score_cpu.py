"""Score sealed online and offline trajectories after tracking is complete."""
import json
import numpy as np
from common import ROOT, plan, read, write, sha, localpath, load, verify_lock, save_table


def main():
    if not (ROOT/'SCHEDULE_COMPLETE.json').exists():
        raise RuntimeError('All eight tracking conditions must finish before scoring')
    if (ROOT/'results/SCORING_COMPLETE.json').exists():
        raise RuntimeError('Scores already sealed')
    p = plan()
    evaluation = load('reused_frozen_evaluator', localpath(p['sources']['evaluation']))
    pose_math = load('reused_pose_conversion', localpath(p['sources']['pose_math']))
    rows = []; resources = []; audits = []; gt_inputs = []

    def metrics(poses, truth, ids):
        result, _ = evaluation.evaluate(poses.astype(float), truth.astype(float), ids)
        adjacent = evaluation.rpe(poses[:, :3, 3], poses[:, :3, :3], truth[:, :3, 3], truth[:, :3, :3], np.arange(len(ids)), 1)
        result.update({'adjacent_common_kf_raw_'+key: value for key, value in adjacent.items()})
        for offset in [1, 15, 60]:
            raw = evaluation.rpe(poses[:, :3, 3], poses[:, :3, :3], truth[:, :3, 3], truth[:, :3, :3], ids, offset)
            result.update({f'raw_rpe{offset}_'+key: value for key, value in raw.items()})
        result['absolute_log_path_error'] = float(abs(np.log(result['raw_path_ratio'])))
        return result

    for w in p['windows']:
        gt_path = localpath(w['data'])/'offline_gt.npz'
        gt_inputs.append(dict(path=str(gt_path), sha256=sha(gt_path)))
        manifest = read(localpath(w['data'])/'INPUT_MANIFEST.json')
        with np.load(gt_path, allow_pickle=False) as data:
            truth = data['gt_c2w'].copy(); ids = data['rgb_ids'].copy()
            if not np.array_equal(ids, [frame['rgb_id'] for frame in manifest['frames']]) or not np.array_equal(data['camera_ids'], ids-1):
                raise RuntimeError('GT/RGB identity mapping mismatch')
        records = {}
        for arm in p['arms']:
            out = ROOT/'outputs'/(w['window']+'__'+arm+'_seed43_001')
            complete = read(out/'COMPLETE.json'); seal = read(out/'ONLINE_SEAL.json')
            if seal['GT_read'] or seal['future_cache_reads'] or seal['final_BA_run'] or seal['filler_run']:
                raise RuntimeError('Invalid immutable online seal')
            for filename, key in [('causal_emissions.npz', 'causal_emissions_sha256'), ('frontend_state.npz', 'frontend_state_sha256')]:
                if sha(out/filename) != seal[key]:
                    raise RuntimeError('Sealed online state drift')
            if complete['trajectory_sha256'] != sha(out/'trajectory.npz'):
                raise RuntimeError('Final trajectory drift')
            records[arm] = {}
            for filename in ['causal_emissions.npz', 'frontend_state.npz', 'trajectory.npz']:
                with np.load(out/filename, allow_pickle=False) as data:
                    records[arm][filename] = {key: data[key].copy() for key in data.files}
            calls = [json.loads(line) for line in (out/'BA_CALLS.jsonl').read_text(encoding='utf-8').splitlines()]
            if any(call['intervention'] != 'NONE_NATIVE_BA_UNCHANGED' or call['gamma_depth'] != .01 for call in calls):
                raise RuntimeError('Native BA/coefficient changed')
            cache_reads = read(out/'CACHE_READ_AUDIT.json')
            if any(row['index'] > row['current'] for row in cache_reads):
                raise RuntimeError('Future cache access')
            emitted = records[arm]['causal_emissions.npz']
            if (emitted['emitted_at'] < emitted['timestamps']).any():
                raise RuntimeError('Pose emitted before source frame')
            state = records[arm]['frontend_state.npz']; max_prior_error = 0.
            registry = read(ROOT/'CACHE_REGISTRY.json') if arm == 'MA' else None
            prior_rows = {int(row['index']): row for row in registry[w['window']]['frames']} if registry else None
            for position, index in enumerate(state['timestamps'].astype(int)):
                if prior_rows:
                    row = prior_rows[int(index)]
                    if row['maximum_input_index'] != index or row['rgb_id'] != manifest['frames'][int(index)]['rgb_id']:
                        raise RuntimeError('Prior causality/RGB identity mismatch')
                    path = localpath(row['path']); field = 'depth'
                else:
                    path = localpath(w['common_cache'])/'depth'/f'{index:05d}.npz'; field = 'native_depth'
                with np.load(path, allow_pickle=False) as values:
                    depth = values[field][3::8, 3::8]
                expected = np.divide(1., depth, out=np.zeros_like(depth), where=depth > 0)
                max_prior_error = max(max_prior_error, float(np.max(np.abs(expected-state['native_mono_disps'][position]))))
            if max_prior_error > 1e-6:
                raise RuntimeError('Injected prior differs from actual native input')
            delays = emitted['emitted_at'].astype(int)-emitted['timestamps'].astype(int)
            audits.append(dict(window=w['window'], environment=w['environment'], arm=arm, future_reads=0,
                runtime_GT_reads=0, native_BA_only=True, max_prior_disparity_error=max_prior_error,
                online_emissions=len(emitted['timestamps']), initialization_input=seal['bootstrap_emission_input'],
                mean_emission_delay=float(np.mean(delays)), max_emission_delay=int(np.max(delays)), native_calls=len(calls)))
            resources.append(complete)

        common = {}
        for stage, filename in [('CAUSAL_EMITTED_COMMON_KF', 'causal_emissions.npz'), ('FRONTEND_RETAINED_COMMON_KF', 'frontend_state.npz')]:
            timestamps = sorted(set.intersection(*[set(record[filename]['timestamps'].astype(int).tolist()) for record in records.values()]))
            times = np.asarray(timestamps, dtype=int)
            common[stage] = dict(timestamps=timestamps, frame_pair_intervals=np.diff(times).tolist(), points=len(times))
            for arm, record in records.items():
                data = record[filename]; lookup = {int(value): i for i, value in enumerate(data['timestamps'])}
                select = [lookup[value] for value in timestamps]
                if filename == 'causal_emissions.npz':
                    poses = data['c2w'][select]
                else:
                    rotations, centres = pose_math.camera_centres(data['poses_w2c'][select])
                    poses = np.repeat(np.eye(4)[None], len(select), axis=0)
                    poses[:, :3, :3] = rotations; poses[:, :3, 3] = centres
                row = dict(window=w['window'], environment=w['environment'], arm=arm, stage=stage, points=len(times))
                try:
                    row.update(scored=True, **metrics(poses, truth[times], ids[times]))
                except ValueError as error:
                    row.update(scored=False, score_error=str(error))
                rows.append(row)
        write(ROOT/'results'/(w['window']+'_COMMON_TIMESTAMPS.json'), common)
        for arm, record in records.items():
            final = record['trajectory.npz']
            if not np.array_equal(final['rgb_ids'], ids):
                raise RuntimeError('Final64 RGB identity mismatch')
            row = dict(window=w['window'], environment=w['environment'], arm=arm, stage='OFFLINE_FINAL64', points=64)
            try:
                row.update(scored=True, **metrics(final['c2w'], truth, ids))
            except ValueError as error:
                row.update(scored=False, score_error=str(error))
            rows.append(row)
        print('SCORED', w['environment'], flush=True)

    primary = [row for row in rows if row['stage'] == 'CAUSAL_EMITTED_COMMON_KF']
    comparisons = []
    for w in p['windows']:
        by = {row['arm']: row for row in primary if row['window'] == w['window']}
        offline = {row['arm']: row for row in rows if row['window'] == w['window'] and row['stage'] == 'OFFLINE_FINAL64'}
        if not all(row.get('scored', False) for row in [*by.values(), *offline.values()]):
            comparisons.append(dict(window=w['window'], environment=w['environment'], scored=False)); continue
        base = by['BASE']; ma = by['MA']; base_off = offline['BASE']; ma_off = offline['MA']
        local_key = 'adjacent_common_kf_raw_translation_rmse'
        local_ratio = ma[local_key]/base[local_key] if base[local_key] else (0. if ma[local_key] == 0 else float('inf'))
        protected = [
            ('online_sim3_ate', ma['ate_sim3_rmse'], base['ate_sim3_rmse']),
            ('offline_se3_ate', ma_off['ate_se3_rmse'], base_off['ate_se3_rmse']),
            ('offline_raw_rpe15_translation_rmse', ma_off['raw_rpe15_translation_rmse'], base_off['raw_rpe15_translation_rmse'])]
        severe = any((b <= 1e-12 and a > 1e-12) or (b > 1e-12 and a > 1.1*b) for _, a, b in protected)
        comparisons.append(dict(window=w['window'], environment=w['environment'], scored=True, points=ma['points'],
            baseline_local_translation_rmse=base[local_key], metricanything_local_translation_rmse=ma[local_key],
            local_ratio_metricanything_vs_base=local_ratio, local_improvement_fraction=1-local_ratio,
            beats_baseline_by_at_least_5_percent=local_ratio <= .95,
            online_sim3_ate_base=base['ate_sim3_rmse'], online_sim3_ate_metricanything=ma['ate_sim3_rmse'],
            offline_se3_ate_base=base_off['ate_se3_rmse'], offline_se3_ate_metricanything=ma_off['ate_se3_rmse'],
            offline_raw_rpe15_base=base_off['raw_rpe15_translation_rmse'],
            offline_raw_rpe15_metricanything=ma_off['raw_rpe15_translation_rmse'],
            severe_regression_over_10_percent=bool(severe)))
    passed = all(row['scored'] for row in comparisons) and sum(row.get('beats_baseline_by_at_least_5_percent', False) for row in comparisons) >= 3 and not any(row.get('severe_regression_over_10_percent', True) for row in comparisons)
    save_table(ROOT/'results/ALL_METRICS.csv', rows)
    save_table(ROOT/'results/ONLINE_PRIMARY.csv', primary)
    save_table(ROOT/'results/RESOURCES.csv', resources)
    save_table(ROOT/'results/CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv', audits)
    verify_lock()
    write(ROOT/'results/GT_EVALUATION_INPUTS.json', gt_inputs)
    write(ROOT/'results/SCORING_COMPLETE.json', dict(status='COMPLETE', tracking_conditions=8,
        scored_rows=sum(row.get('scored', False) for row in rows), metric_rows=len(rows), comparisons=comparisons,
        exploratory_gate_passed=bool(passed), online_and_injected_prior_audits_passed=len(audits),
        all_original_inputs_preserved=True, GT_only_in_CPU_scorer=True, seed_count=1,
        formal_generalization_established=False, end_to_end_realtime_established=False, remote_connections=0))
    print(json.dumps(read(ROOT/'results/SCORING_COMPLETE.json'), indent=2), flush=True)


if __name__ == '__main__':
    main()
