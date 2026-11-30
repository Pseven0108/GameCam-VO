"""Post-score descriptive audit of the frozen baseline scale observations.

No fitting, candidate changes, thresholds or GT-derived optimization targets.
Depth scale and motion-distance scale are compared only as diagnostics.
"""
import csv
import json
import numpy as np
from scipy.stats import spearmanr
from common import ROOT, geometry_module, localpath, plan, read, write


def main():
    if (ROOT / 'results/OBSERVATION_DIAGNOSTICS.json').exists():
        raise RuntimeError('Observation diagnosis already exists')
    geometry = geometry_module()
    summaries, rows = [], []
    for window in plan()['windows']:
        out = ROOT / 'outputs' / (window['window'] + '__BASE_seed43_001')
        with np.load(localpath(window['data']) / 'offline_gt.npz', allow_pickle=False) as data:
            truth = data['gt_c2w'].copy()
        current_rows = []
        for path in sorted((out / 'observations').glob('*.json')):
            event = read(path)
            if event['observation']['status'] != 'ESTIMATED':
                continue
            with np.load(path.with_suffix('.npz'), allow_pickle=False) as data:
                rotations, centres = geometry.camera_centres(data['poses_w2c'])
                times = data['timestamps'].astype(int)
            estimated = np.einsum('nji,nj->ni', rotations[:-1], np.diff(centres, axis=0))
            expected = np.einsum('nji,nj->ni', truth[times[:-1], :3, :3], np.diff(truth[times, :3, 3], axis=0))
            a, b = np.linalg.norm(estimated, axis=1), np.linalg.norm(expected, axis=1)
            valid = (a > 1e-6) & (b > 1e-6)
            if not valid.any():
                continue
            oracle = np.log(b[valid] / a[valid])
            direction = np.degrees(np.arccos(np.clip(np.sum(estimated[valid] * expected[valid], axis=1) / (a[valid] * b[valid]), -1, 1)))
            row = dict(window=window['window'], environment=window['environment'], input_timestamp=event['input_timestamp'],
                       prior_to_map_log_scale=event['observation']['log_scale'],
                       same_prefix_median_gt_to_est_distance_log_scale=float(np.median(oracle)),
                       median_motion_direction_error_degrees=float(np.median(direction)),
                       motion_pairs=int(valid.sum()))
            current_rows.append(row)
        rows.extend(current_rows)
        x = np.asarray([r['prior_to_map_log_scale'] for r in current_rows])
        y = np.asarray([r['same_prefix_median_gt_to_est_distance_log_scale'] for r in current_rows])
        correlation = float(spearmanr(x, y).statistic) if len(x) >= 4 and np.std(x) > 1e-12 and np.std(y) > 1e-12 else None
        summaries.append(dict(window=window['window'], environment=window['environment'], events=len(current_rows),
                              spearman_prior_vs_motion_scale=correlation,
                              median_log_difference=float(np.median(x-y)) if len(x) else None,
                              opposite_correction_sign_fraction=float(np.mean(x*y < 0)) if len(x) else None,
                              median_motion_direction_error_degrees=float(np.median([r['median_motion_direction_error_degrees'] for r in current_rows])) if current_rows else None))
    with (ROOT / 'results/OBSERVATION_DIAGNOSTIC_EVENTS.csv').open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(ROOT / 'results/OBSERVATION_DIAGNOSTICS.json', dict(status='COMPLETE', summaries=summaries,
          interpretation='Descriptive, overlapping time windows are not independent. GT motion-distance ratios can reflect non-scale errors; learned-depth units are not independently calibrated to game units. Correlation/bias do not establish a unique cause or pixel-depth accuracy. No p-values, no tuning, no GT targets used.'))
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    main()
