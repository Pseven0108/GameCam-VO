"""Frozen-metric reuse; primary online emissions and offline final64 stay separate."""
import csv
import json
import numpy as np
from common import ROOT, geometry_module, load_module, localpath, plan, read, sha, verify_lock, write


def save_table(path, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def main():
    if (ROOT / 'results/SCORING_COMPLETE.json').exists():
        raise RuntimeError('Scoring already sealed')
    protocol = plan()
    if not (ROOT / 'COMPARISON_COMPLETE.json').exists():
        raise RuntimeError('Comparison not complete')
    evaluator = load_module('frozen_eval', localpath(protocol['reuse']['evaluation']))
    geometry = geometry_module()
    rows, resources, audits = [], [], []

    def metrics(poses, truth, ids):
        result, _ = evaluator.evaluate(poses.astype(float), truth.astype(float), ids)
        # Consecutive positions in this SAME common timestamp set, not invented
        # unit-frame steps. Their actual frame intervals are exported separately.
        adjacent = evaluator.rpe(poses[:, :3, 3], poses[:, :3, :3], truth[:, :3, 3], truth[:, :3, :3], np.arange(len(ids)), 1)
        result.update({'adjacent_common_kf_raw_' + key: value for key, value in adjacent.items()})
        for offset in [1, 15, 60]:
            raw = evaluator.rpe(poses[:, :3, 3], poses[:, :3, :3], truth[:, :3, 3], truth[:, :3, :3], ids, offset)
            result.update({f'raw_rpe{offset}_' + key: value for key, value in raw.items()})
        result['absolute_log_path_error'] = float(abs(np.log(result['raw_path_ratio'])))
        return result

    for window in protocol['windows']:
        with np.load(localpath(window['data']) / 'offline_gt.npz', allow_pickle=False) as data:
            truth, ids = data['gt_c2w'].copy(), data['rgb_ids'].copy()
            if not np.array_equal(ids - 1, data['camera_ids']):
                raise RuntimeError('GT identity mismatch')
        by_arm = {}
        for arm in protocol['arms']:
            out = ROOT / 'outputs' / (window['window'] + '__' + arm + '_seed43_001')
            complete, seal = read(out / 'COMPLETE.json'), read(out / 'ONLINE_SEAL.json')
            if seal['GT_read'] or seal['future_reads'] or seal['final_BA_run']:
                raise RuntimeError('Bad online seal')
            for filename, key in [('causal_emissions.npz', 'causal_emissions_sha256'), ('frontend_state.npz', 'frontend_state_sha256')]:
                if sha(out / filename) != seal[key]:
                    raise RuntimeError('Online artifact changed')
            records = {}
            for filename in ['causal_emissions.npz', 'frontend_state.npz', 'trajectory.npz']:
                with np.load(out / filename, allow_pickle=False) as data:
                    records[filename] = {key: data[key].copy() for key in data.files}
            by_arm[arm] = records
            resources.append(dict(**complete, environment=window['environment']))
            calls = [json.loads(line) for line in (out / 'BA_CALLS.jsonl').read_text().splitlines()]
            wrong_stage = [r for r in calls if r['changed_prior_timestamps'] and r['stage'] != 'FRONTEND_MAIN_LOOP_LOCAL_BA']
            future_targets = [r for r in calls if any(stamp >= r['input_timestamp'] for stamp in r['changed_prior_timestamps'])]
            if wrong_stage or future_targets:
                raise RuntimeError('Target stage/causality violation')
            observations = [read(path) for path in sorted((out / 'observations').glob('*.json'))]
            bad_observations = [r for r in observations if r['maximum_observed_timestamp'] >= r['input_timestamp']]
            if bad_observations:
                raise RuntimeError('Invalid observation timestamp')
            # Recompute one sealed observation with a completely separate CPU
            # process. It consumes only that historical prefix snapshot.
            replay_error = None
            if observations:
                json_path = sorted((out / 'observations').glob('*.json'))[len(observations) // 2]
                with np.load(json_path.with_suffix('.npz'), allow_pickle=False) as data:
                    support, _ = geometry.geometric_support(data['disps'], data['poses_w2c'], data['intrinsics'], protocol['geometry_support'])
                    estimate, _, _, _ = geometry.estimate_scale(data['disps'], data['unidepth'], support, data['timestamps'], protocol['geometry_support'])
                original = read(json_path)['observation']
                if original['status'] != estimate['status']:
                    raise RuntimeError('Prefix-only observation replay status mismatch')
                if original['status'] == 'ESTIMATED':
                    replay_error = abs(original['log_scale'] - estimate['log_scale'])
                    if replay_error > 1e-5:
                        raise RuntimeError('Prefix-only observation replay mismatch')
            state = records['frontend_state.npz']
            maximum_prior_error = 0.
            for position, stamp in enumerate(state['timestamps'].astype(int)):
                path = (localpath(window['unidepth_files'][str(stamp)]) if arm == 'UNIDEPTH'
                        else localpath(window['common_cache']) / 'depth' / f'{stamp:05d}.npz')
                with np.load(path, allow_pickle=False) as data:
                    depth = data['depth' if arm == 'UNIDEPTH' else 'native_depth'][3::8, 3::8]
                expected = np.divide(1., depth, out=np.zeros_like(depth), where=depth > 0)
                maximum_prior_error = max(maximum_prior_error, float(np.max(np.abs(expected - state['native_mono_disps'][position]))))
            if maximum_prior_error > 1e-6:
                raise RuntimeError('Native prior storage was overwritten')
            audits.append(dict(window=window['window'], arm=arm, future_reads=seal['future_reads'],
                               wrong_stage_targets=len(wrong_stage), future_target_calls=len(future_targets),
                               prefix_only_replay_log_error=replay_error, native_prior_storage_max_error=maximum_prior_error,
                               observations=len(observations), target_ba_calls=seal['target_ba_calls'],
                               observations_at_scale_bound=sum(r.get('scales_at_bound', 0) for r in observations)))
        emission_common = [int(value) for value in sorted(set.intersection(*[set(records['causal_emissions.npz']['timestamps'].astype(int)) for records in by_arm.values()]))]
        frontend_common = [int(value) for value in sorted(set.intersection(*[set(records['frontend_state.npz']['timestamps'].astype(int)) for records in by_arm.values()]))]
        write(ROOT / 'results' / (window['window'] + '_COMMON_TIMESTAMPS.json'),
              dict(causal_emissions=emission_common, frontend_retained=frontend_common,
                   causal_pair_intervals=np.diff(emission_common).tolist()))
        for arm, records in by_arm.items():
            for stage, common, filename in [('CAUSAL_EMITTED_COMMON_KF', emission_common, 'causal_emissions.npz'),
                                            ('FRONTEND_RETAINED_COMMON_KF', frontend_common, 'frontend_state.npz')]:
                record = records[filename]
                if stage.startswith('CAUSAL'):
                    poses = record['c2w']
                    if (record['emitted_at'] < record['timestamps']).any():
                        raise RuntimeError('Pose emitted before its own input')
                else:
                    rotation, centre = geometry.camera_centres(record['poses_w2c'])
                    poses = np.repeat(np.eye(4)[None], len(centre), axis=0)
                    poses[:, :3, :3], poses[:, :3, 3] = rotation, centre
                positions = {int(stamp): i for i, stamp in enumerate(record['timestamps'])}
                selection = [positions[stamp] for stamp in common]
                current = np.asarray(common, dtype=int)
                rows.append(dict(window=window['window'], environment=window['environment'], arm=arm,
                                 stage=stage, points=len(common), **metrics(poses[selection], truth[current], ids[current])))
            record = records['trajectory.npz']
            if not np.array_equal(record['rgb_ids'], ids):
                raise RuntimeError('Final trajectory identity mismatch')
            rows.append(dict(window=window['window'], environment=window['environment'], arm=arm,
                             stage='OFFLINE_FINAL64', points=64, **metrics(record['c2w'], truth, ids)))
    primary = [r for r in rows if r['stage'] == 'CAUSAL_EMITTED_COMMON_KF']
    by_key = {(row['window'], row['arm']): row for row in primary}
    gains = []
    for window in protocol['windows']:
        current = window['window']
        temporal = by_key[current, 'TEMPORAL_SCALE']
        base, shared = by_key[current, 'BASE'], by_key[current, 'SHARED_SCALE']
        key = 'adjacent_common_kf_raw_translation_rmse'
        gains.append(dict(window=current, environment=window['environment'],
                          temporal_beats_base=temporal[key] < base[key],
                          temporal_beats_shared=temporal[key] < shared[key],
                          relative_sim3_vs_base=temporal['ate_sim3_rmse'] / base['ate_sim3_rmse'],
                          temporal_local_error=temporal[key], base_local_error=base[key], shared_local_error=shared[key]))
    passed = sum(r['temporal_beats_base'] for r in gains) >= 3 and sum(r['temporal_beats_shared'] for r in gains) >= 3 and all(r['relative_sim3_vs_base'] <= 1.1 for r in gains)
    save_table(ROOT / 'results/ALL_METRICS.csv', rows)
    save_table(ROOT / 'results/CAUSAL_PRIMARY_METRICS.csv', primary)
    save_table(ROOT / 'results/RESOURCES.csv', resources)
    save_table(ROOT / 'results/CAUSALITY_AND_PRIOR_AUDITS.csv', audits)
    verify_lock()
    write(ROOT / 'results/SOURCE_PRESERVATION_AFTER.json', dict(status='PASS', files_checked=len(read(ROOT / 'INPUT_LOCK.json')['files'])))
    write(ROOT / 'results/SCORING_COMPLETE.json', dict(status='COMPLETE', tracking_runs=len(resources), metrics_rows=len(rows),
          primary='CAUSAL_EMITTED_COMMON_KF', comparisons=gains, temporal_scale_gate_passed=bool(passed),
          audit_checks_passed=len(audits), original_inputs_preserved=True, seed_count=1,
          formal_generalization_established=False, end_to_end_real_time_established=False, remote_connections=0))
    print(json.dumps(read(ROOT / 'results/SCORING_COMPLETE.json'), indent=2))


if __name__ == '__main__':
    main()
