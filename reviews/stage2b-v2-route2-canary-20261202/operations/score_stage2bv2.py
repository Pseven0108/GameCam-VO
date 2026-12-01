"""Independent CPU scoring; refuses to read GT before the Route 2 seal."""
import csv
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from control import HERE, write

BASE = HERE.parent / 'STAGE2A_BA_PRIOR_CANARY_20261202'
CLEAN = HERE.parent / 'CLEAN_LATEST_REALWORLD_E1_20261201'
R3 = Path(r'D:\aaa\GameCam-VO-ONLINE-LOCAL-SCALE-20261130-R3')
VIPER_EVAL = Path(r'D:\aaa\GameCam-VO-DEPTH-CROSS-WINDOW-20261129\candidate\src\evaluation.py')
BASE_ARMS = ['M3D_FocalFix', 'DA3_Direct']
ROUTE_ARMS = ['R2v2_M3D_FinalOnly', 'R2v2_M3D_PostInitMaskFinal', 'R2v2_DA3_PostInitMaskFinal']
ARMS = BASE_ARMS + ROUTE_ARMS
STAGES = [('online_keyframes', 'causal_emissions.npz'),
          ('final_keyframes', 'video.npz'),
          ('final_full', 'est_poses_full.txt')]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def csvwrite(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load_npz(path):
    with np.load(path, allow_pickle=False) as z:
        return {key: z[key].copy() for key in z.files}


def quaternion_poses(rows):
    poses = np.repeat(np.eye(4)[None], len(rows), axis=0)
    poses[:, :3, 3] = rows[:, 1:4]
    poses[:, :3, :3] = Rotation.from_quat(rows[:, 4:8]).as_matrix()
    return poses


def verify_run(folder, expected_key):
    attempt_path = folder / 'attempt.json'
    assert attempt_path.is_file() and (folder / 'DELIVERY_VERIFIED.json').is_file(), folder
    attempt = json.loads(attempt_path.read_text(encoding='utf-8'))
    assert attempt['status'] == 'COMPLETE', (folder, attempt.get('status'))
    key = (attempt['sequence'], attempt['arm'])
    assert key == expected_key, (folder, key, expected_key)
    seal_path = folder / 'SEALED_SHA256.json'
    seal = json.loads(seal_path.read_text(encoding='utf-8'))
    for rel, item in seal.items():
        path = folder / rel
        assert path.is_file() and path.stat().st_size == item['bytes'] and sha(path) == item['sha256'], path
    return attempt, seal


def collect_predictions():
    # The matrix-wide seal is the hard gate before any prediction arrays or GT are read.
    complete = json.loads((HERE / 'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
    assert complete['status'] == 'ALL_24_DELIVERED_VERIFIED' and len(complete['runs']) == 24
    local_seal = json.loads((HERE / 'LOCAL_MATRIX_SEAL_VERIFIED.json').read_text(encoding='utf-8'))
    assert local_seal['status'] == 'ALL594_FILES_VERIFIED_BEFORE_FIRST_GT_OR_SCORER_READ'
    prereg_seal = json.loads((HERE / 'PRE_GT_SEAL.json').read_text(encoding='utf-8'))
    assert prereg_seal['status'] == 'ALL24_INPUT_OUTPUT_SEALED_PRE_GT' and prereg_seal['runs'] == 24
    assert sha(HERE / 'PRE_GT_SEAL.json') == local_seal['seal_sha256']
    for item in prereg_seal['files']:
        path = HERE / item['path']
        assert path.is_file() and path.stat().st_size == item['bytes'] and sha(path) == item['sha256'], path

    meta = json.loads((HERE / 'INPUTS_FROZEN.json').read_text(encoding='utf-8'))
    stage2a_meta = json.loads((BASE / 'INPUTS_FROZEN.json').read_text(encoding='utf-8'))
    sequences = [s['sequence'] for s in meta['sequences']]
    assert set(sequences) == {s['sequence'] for s in stage2a_meta['sequences']}
    expected = {(seq, arm) for seq in sequences for arm in ARMS}
    runs = {}
    file_rows = []

    for root, arms in ((BASE / 'received', BASE_ARMS), (HERE / 'received', ROUTE_ARMS)):
        found = {}
        for folder in root.iterdir():
            if not folder.is_dir() or not (folder / 'attempt.json').is_file():
                continue
            a = json.loads((folder / 'attempt.json').read_text(encoding='utf-8'))
            if a.get('status') != 'COMPLETE':
                continue
            key = (a['sequence'], a['arm'])
            if key[1] not in arms:
                continue
            assert key not in found, ('duplicate completed attempt; preserve for audit', key)
            attempt, seal = verify_run(folder, key)
            found[key] = (folder, attempt)
            for rel, item in seal.items():
                file_rows.append(dict(path=str(folder / rel), bytes=item['bytes'], sha256=item['sha256']))
        wanted = {(seq, arm) for seq in sequences for arm in arms}
        assert set(found) == wanted, (sorted(wanted - set(found)), sorted(set(found) - wanted))
        runs.update(found)
    assert set(runs) == expected and len(runs) == 40

    # The combined seal covers the 24 newly sealed outputs plus 16 reused Stage 2A parents.
    scoring_seal = dict(status='ALL40_PREDICTION_OUTPUTS_VERIFIED_PRE_GT', time=time.time(),
        route2_runs=24, reused_stage2a_runs=16, files=file_rows,
        route2_matrix_seal_sha256=sha(HERE / 'PRE_GT_SEAL.json'), GT_pose_read=False,
        predicted_trajectory_content_read=False, scoring_started=False, Stage2C_started=False)
    write(HERE / 'scoring/PRE_GT_SEAL.json', scoring_seal)

    predictions, attempts = {}, {}
    by_sequence = {s['sequence']: s for s in meta['sequences']}
    for (seq, arm), (folder, attempt) in runs.items():
        scene = folder / 'outputs' / by_sequence[seq]['config']['scene']
        telemetry = folder / 'telemetry' / 'causal_emissions.npz'
        first = load_npz(telemetry)
        assert np.all(first['timestamps'] <= first['emitted_at']), (seq, arm, 'future emission')
        video = load_npz(scene / 'video.npz')
        full = np.loadtxt(scene / 'traj' / 'est_poses_full.txt', ndmin=2)
        stages = [
            ('online_keyframes', first['timestamps'], first['c2w']),
            ('final_keyframes', video['timestamps'], video['poses']),
            ('final_full', full[:, 0], quaternion_poses(full)),
        ]
        for stage, timestamps, poses in stages:
            timestamps = np.asarray(timestamps, dtype=int)
            poses = np.asarray(poses, dtype=float)
            assert len(timestamps) == len(poses) and len(timestamps) >= 3
            assert np.all(np.diff(timestamps) > 0) and np.isfinite(poses).all(), (seq, arm, stage)
            predictions[(seq, arm, stage)] = (timestamps, poses)
        attempts[(seq, arm)] = attempt
    return meta, predictions, attempts


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    meta, predictions, attempts = collect_predictions()
    # Imports define metric functions; reference() is the first GT-reading call below.
    sys.path.insert(0, str(CLEAN))
    sys.path.insert(0, str(HERE.parent.parent))
    from score_part2 import metric, reference
    from evaluate_canary import raw_rpe
    viper_eval = module('stage2bv2_viper_evaluation', VIPER_EVAL)
    viper_meta = {w['window']: w for w in json.loads((R3 / 'PROTOCOL.json').read_text(encoding='utf-8'))['windows']}

    domain = {s['sequence']: s['domain'] for s in meta['sequences']}
    refs, ground_truth_files, rows, aligned = {}, [], [], {}

    def score(seq, arm, stage, timestamps, poses, support):
        if domain[seq] == 'real':
            result, detail = metric(seq, arm, stage, timestamps, poses, refs[seq])
            result.update(se3_ate_rmse=result['se3_ate_rmse_m'],
                          sim3_ate_rmse=result['sim3_ate_rmse_m'],
                          unit='m', path_ratio=result['raw_path_ratio'])
        else:
            gt = refs[seq]['gt_c2w'][timestamps].astype(float)
            ids = refs[seq]['rgb_ids'][timestamps]
            result, detail = viper_eval.evaluate(poses, gt, ids)
            result.update(se3_ate_rmse=result['ate_se3_rmse'],
                          sim3_ate_rmse=result['ate_sim3_rmse'],
                          alignment_scale=result['global_sim3_scale'],
                          path_ratio=result['raw_path_ratio'], unit='game_units',
                          gt_matched_pose_count=len(timestamps), predicted_pose_rows=len(timestamps))
            lookup = {int(t): i for i, t in enumerate(timestamps)}
            for lag in (1, 15):
                pairs = [(j, lookup[int(t) + lag]) for j, t in enumerate(timestamps) if int(t) + lag in lookup]
                for key, value in raw_rpe(gt, poses, pairs).items():
                    result[f'raw_rpe{lag}_input_rgb_' + key.replace('_m', '_game_units')] = value
        input_frames = next(s['frames'] for s in meta['sequences'] if s['sequence'] == seq)
        result.update(sequence=seq, method=arm, stage=stage, support=support,
                      domain=domain[seq], input_frames=input_frames)
        result['pose_coverage'] = len(timestamps) / input_frames
        attempt = attempts[(seq, arm)]
        result.update(runtime_seconds=attempt['elapsed_seconds'],
                      wall_fps=input_frames / attempt['elapsed_seconds'],
                      peak_gpu_used_mib=attempt['peak_gpu_used_mib'],
                      final_keyframe_count=attempt['validation']['final_keyframes'],
                      online_first_release_count=attempt['validation']['online_first_releases'])
        return result, detail

    for sequence in meta['sequences']:
        seq = sequence['sequence']
        if sequence['domain'] == 'real':
            refs[seq] = reference(seq)
            ground_truth_files.append(dict(sequence=seq, path=refs[seq]['gt_file'],
                                           sha256=refs[seq]['raw_gt_sha256']))
        else:
            gt_path = Path(viper_meta[seq]['data']) / 'offline_gt.npz'
            refs[seq] = load_npz(gt_path)
            ground_truth_files.append(dict(sequence=seq, path=str(gt_path), sha256=sha(gt_path)))
        for (name, arm, stage), (timestamps, poses) in predictions.items():
            if name != seq:
                continue
            result, detail = score(seq, arm, stage, timestamps, poses, 'OWN_OUTPUT_SUPPORT')
            rows.append(result)
            aligned['|'.join((seq, arm, stage))] = detail
        print('SCORED', seq, flush=True)

    common = []
    for sequence in meta['sequences']:
        seq = sequence['sequence']
        for stage, _ in STAGES:
            shared = sorted(set.intersection(*[
                set(predictions[(seq, arm, stage)][0]) for arm in ARMS
            ]))
            if len(shared) < 3:
                continue
            for arm in ARMS:
                timestamps, poses = predictions[(seq, arm, stage)]
                index = {int(t): i for i, t in enumerate(timestamps)}
                subset = poses[[index[t] for t in shared]]
                result, _ = score(seq, arm, stage, np.asarray(shared), subset,
                                  'INTERSECTION_OF_ALL_FIVE_METHODS')
                result['common_methods'] = '|'.join(ARMS)
                common.append(result)

    csvwrite(HERE / 'scoring/ALL_TRAJECTORY_METRICS.csv', rows)
    csvwrite(HERE / 'scoring/COMMON_SUPPORT_METRICS.csv', common)

    def plain(value):
        if isinstance(value, np.ndarray):
            return value.tolist()
        if isinstance(value, np.generic):
            return value.item()
        if isinstance(value, dict):
            return {k: plain(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(v) for v in value]
        return value

    write(HERE / 'scoring/ALIGNMENT_DETAILS.json', plain(aligned))
    write(HERE / 'scoring/SCORING_COMPLETE.json', dict(
        status='COMPLETE', time=time.time(), route2_runs=24, reused_stage2a_runs=16,
        own_support_trajectories=len(rows), common_support_trajectories=len(common),
        ground_truth_files=ground_truth_files,
        formal_metric_scoring_after_complete_prediction_seal=True,
        scoring_seal_sha256=sha(HERE / 'scoring/PRE_GT_SEAL.json'),
        Stage2C_started=False))
    assert len(rows) == 120, len(rows)
    assert len(common) == 120, len(common)
    print('SCORED_ALL', len(rows), len(common), flush=True)


if __name__ == '__main__':
    main()
