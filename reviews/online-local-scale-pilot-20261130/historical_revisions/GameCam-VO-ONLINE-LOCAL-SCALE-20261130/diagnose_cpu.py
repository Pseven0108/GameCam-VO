"""GT is read only here, after all four GT-free baseline online seals exist."""
import csv
import numpy as np
from common import ROOT, geometry_module, localpath, plan, read, sha, write


def main():
    protocol = plan()
    if (ROOT / 'results/DIAGNOSIS_DECISION.json').exists():
        raise RuntimeError('Diagnosis already sealed')
    if not (ROOT / 'BASELINE_COMPLETE.json').exists():
        raise RuntimeError('Baseline captures incomplete')
    geometry = geometry_module()
    summaries, motions = [], []
    for window in protocol['windows']:
        out = ROOT / 'outputs' / (window['window'] + '__BASE_seed43_001')
        seal = read(out / 'ONLINE_SEAL.json')
        if seal['GT_read'] or seal['final_BA_run'] or seal['future_reads']:
            raise RuntimeError('Invalid causal capture seal')
        if seal['frontend_state_sha256'] != sha(out / 'frontend_state.npz'):
            raise RuntimeError('Online state changed after seal')
        with np.load(localpath(window['data']) / 'offline_gt.npz', allow_pickle=False) as data:
            truth = data['gt_c2w'].copy()
            ids = data['rgb_ids'].copy()
            if not np.array_equal(ids - 1, data['camera_ids']):
                raise RuntimeError('GT camera identity mismatch')
        rows = []
        for path in sorted((out / 'prefixes').glob('*_frontend.npz')):
            with np.load(path, allow_pickle=False) as data:
                times = data['timestamps'].astype(int)
                current = int(data['input_timestamp'])
                if len(times) <= 12 or times[-1] != current:
                    continue
                rotations, centres = geometry.camera_centres(data['poses_w2c'])
            previous, latest = times[-2:]
            estimated = rotations[-2].T @ (centres[-1] - centres[-2])
            expected = truth[previous, :3, :3].T @ (truth[latest, :3, 3] - truth[previous, :3, 3])
            estimated_length, gt_length = np.linalg.norm(estimated), np.linalg.norm(expected)
            if min(estimated_length, gt_length) <= 1e-6:
                continue
            row = dict(window=window['window'], environment=window['environment'], input_timestamp=current,
                       previous_rgb_id=int(ids[previous]), latest_rgb_id=int(ids[latest]),
                       estimated_distance=float(estimated_length), gt_distance=float(gt_length),
                       log_gt_to_est_distance=float(np.log(gt_length / estimated_length)),
                       raw_relative_translation_error=float(np.linalg.norm(estimated - expected)),
                       direction_cosine=float(np.clip(estimated @ expected / (estimated_length * gt_length), -1, 1)))
            rows.append(row)
        motions.extend(rows)
        logs = np.asarray([row['log_gt_to_est_distance'] for row in rows])
        prior_logs = []
        supported_events = 0
        for path in sorted((out / 'observations').glob('*.json')):
            event = read(path)
            if event['maximum_observed_timestamp'] >= event['input_timestamp']:
                raise RuntimeError('Future/candidate observer leakage')
            if event['observation']['status'] == 'ESTIMATED':
                prior_logs.append(event['observation']['log_scale'])
                supported_events += 1
        iqr = float(np.percentile(logs, 75) - np.percentile(logs, 25)) if len(logs) else None
        varying = bool(len(logs) >= 4 and iqr > np.log(1.1))
        summaries.append(dict(window=window['window'], environment=window['environment'],
                              post_bootstrap_motions=len(rows), motion_log_scale_IQR=iqr,
                              motion_scale_p25=float(np.exp(np.percentile(logs, 25))) if len(logs) else None,
                              motion_scale_p75=float(np.exp(np.percentile(logs, 75))) if len(logs) else None,
                              first4_median_scale=float(np.exp(np.median(logs[:4]))) if len(logs) >= 4 else None,
                              last4_median_scale=float(np.exp(np.median(logs[-4:]))) if len(logs) >= 4 else None,
                              supported_observer_events=supported_events,
                              model_log_scale_IQR=float(np.percentile(prior_logs, 75) - np.percentile(prior_logs, 25)) if prior_logs else None,
                              passes_development_drift_gate=varying))
    with (ROOT / 'results/BASELINE_PREFIX_MOTIONS.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(motions[0]))
        writer.writeheader()
        writer.writerows(motions)
    decision = dict(status='COMPLETE', proceed=any(row['passes_development_drift_gate'] for row in summaries),
                    summaries=summaries, gate='>=4 post-bootstrap motions and log distance-ratio IQR > log(1.1) in >=1 window',
                    limitation='Distance-ratio variation can also reflect direction/matching errors and motion noise. This justifies testing a local-scale hypothesis; it does not prove pure scale drift or that UniDepth observes the right correction.',
                    GT_used_only_in_diagnosis=True, no_parameters_tuned=True, remote_connections=0)
    write(ROOT / 'results/DIAGNOSIS_DECISION.json', decision)
    print(__import__('json').dumps(decision, indent=2))


if __name__ == '__main__':
    main()

