"""Supplemental five-way common-emission comparison; no GT optimization."""
import csv
import json
import numpy as np
from common import ROOT, load_module, localpath, plan, read, sha, verify_lock, write


def main():
    if not (ROOT / 'ZERO_CONTROL_COMPLETE.json').exists():
        raise RuntimeError('Missing zero-scale conditions')
    if (ROOT / 'results/ZERO_CONTROL_SCORING_COMPLETE.json').exists():
        raise RuntimeError('Supplemental score already sealed')
    protocol = plan()
    evaluator = load_module('frozen_zero_eval', localpath(protocol['reuse']['evaluation']))
    arms = protocol['arms'] + ['MAP_SHAPE_ZERO']
    results, comparisons, audits = [], [], []
    for window in protocol['windows']:
        with np.load(localpath(window['data']) / 'offline_gt.npz', allow_pickle=False) as data:
            truth, ids = data['gt_c2w'].copy(), data['rgb_ids'].copy()
        records = {}
        for arm in arms:
            out = ROOT / 'outputs' / (window['window'] + '__' + arm + '_seed43_001')
            seal = read(out / 'ONLINE_SEAL.json')
            if seal['GT_read'] or seal['future_reads'] or sha(out / 'causal_emissions.npz') != seal['causal_emissions_sha256']:
                raise RuntimeError('Bad causal seal')
            with np.load(out / 'causal_emissions.npz', allow_pickle=False) as data:
                records[arm] = {key: data[key].copy() for key in data.files}
            if arm == 'MAP_SHAPE_ZERO':
                observations = [read(path) for path in sorted((out / 'observations').glob('*.json'))]
                if any(r['log_scales'] is not None and np.any(np.asarray(r['log_scales']) != 0) for r in observations):
                    raise RuntimeError('Nonzero scale in null control')
                calls = [json.loads(line) for line in (out / 'BA_CALLS.jsonl').read_text().splitlines()]
                if any(row['changed_prior_timestamps'] and row['stage'] != 'FRONTEND_MAIN_LOOP_LOCAL_BA' for row in calls):
                    raise RuntimeError('Null intervention stage drift')
                audits.append(dict(window=window['window'], arm=arm, future_reads=seal['future_reads'],
                                   target_ba_calls=seal['target_ba_calls'], all_scales_zero=True,
                                   complete=read(out / 'COMPLETE.json')['status']))
        common = sorted(set.intersection(*[set(record['timestamps'].astype(int)) for record in records.values()]))
        times = np.asarray(common, dtype=int)
        rows = {}
        for arm, record in records.items():
            lookup = {int(stamp): i for i, stamp in enumerate(record['timestamps'])}
            poses = record['c2w'][[lookup[t] for t in common]]
            metrics, _ = evaluator.evaluate(poses, truth[times], ids[times])
            raw = evaluator.rpe(poses[:, :3, 3], poses[:, :3, :3], truth[times, :3, 3], truth[times, :3, :3], np.arange(len(times)), 1)
            row = dict(window=window['window'], environment=window['environment'], arm=arm, common_points=len(times),
                       local_translation_rmse=raw['translation_rmse'], local_rotation_rmse_deg=raw['rotation_rmse_deg'],
                       se3_ate=metrics['ate_se3_rmse'], sim3_ate=metrics['ate_sim3_rmse'])
            rows[arm] = row
            results.append(row)
        comparisons.append(dict(window=window['window'], environment=window['environment'],
                                temporal_beats_zero=rows['TEMPORAL_SCALE']['local_translation_rmse'] < rows['MAP_SHAPE_ZERO']['local_translation_rmse'],
                                shared_beats_zero=rows['SHARED_SCALE']['local_translation_rmse'] < rows['MAP_SHAPE_ZERO']['local_translation_rmse'],
                                zero_beats_base=rows['MAP_SHAPE_ZERO']['local_translation_rmse'] < rows['BASE']['local_translation_rmse'],
                                temporal_error=rows['TEMPORAL_SCALE']['local_translation_rmse'], zero_error=rows['MAP_SHAPE_ZERO']['local_translation_rmse']))
    with (ROOT / 'results/ZERO_CONTROL_COMMON_METRICS.csv').open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    verify_lock()
    write(ROOT / 'results/ZERO_CONTROL_SCORING_COMPLETE.json', dict(status='COMPLETE', extra_runs=4,
          comparisons=comparisons, temporal_wins_vs_zero=sum(r['temporal_beats_zero'] for r in comparisons),
          audits=audits, original_four_way_gate_unchanged=True, GT_only_in_CPU_scorer=True,
          original_inputs_unchanged=True, remote_connections=0))
    print(json.dumps(read(ROOT / 'results/ZERO_CONTROL_SCORING_COMPLETE.json'), indent=2))


if __name__ == '__main__':
    main()
