"""Freeze the bounded MetricAnything four-window, two-arm pilot."""
import pathlib
import subprocess
from common import ROOT, read, write, sha


def main():
    if (ROOT/'PROTOCOL.json').exists():
        raise RuntimeError('Protocol already frozen')
    prior = ROOT.parent/'GameCam-VO-MOGE2-PRIOR-PILOT-20261130'
    original = read(prior/'PROTOCOL.json')
    screen = ROOT.parent/'GameCam-VO-DEPTH-PRIOR-SCREEN-20261129'
    source = screen/'upstream/MetricAnything'
    weights = screen/'model_cache/metricanything/student_depthmap.pt'
    asset_path = screen/'candidate/reports/ASSET_metricanything.json'
    asset = read(asset_path)
    source_admission = read(screen/'candidate/reports/SOURCE_ADMISSION.json')
    revision = next(row['commit'] for row in source_admission['rows'] if row['id'] == 'metricanything')
    actual_revision = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    if actual_revision != revision:
        raise RuntimeError('MetricAnything source commit drift')
    if sha(weights) != asset['files'][0]['sha256']:
        raise RuntimeError('MetricAnything checkpoint drift')

    old_root = screen/'candidate/prior_cache/metricanything/five_environment_001'
    old_receipt_path = old_root/'RECEIPT.json'
    old_receipt = read(old_receipt_path)
    expected_sha = asset['files'][0]['sha256']
    if (old_receipt['status'] != 'COMPLETE' or old_receipt['checkpoint_sha256'] != expected_sha
            or old_receipt['precision'] != 'BF16 model and autocast; bounded local candidate, not FP32 equivalence'
            or old_receipt['strict_load'] is not True or old_receipt['focal_source'] != 'Fixed fx'
            or old_receipt['source_inference'] != 'Official MetricAnythingDepthMap.infer and infer.make_transform'
            or old_receipt['torch'] != '2.15.0+cu132' or old_receipt['cuda'] != '13.2'):
        raise RuntimeError('Existing cached MetricAnything predictions do not meet the reuse contract')

    protected = {}

    def protect(path):
        path = pathlib.Path(path)
        key = str(path)
        if key not in protected:
            protected[key] = dict(path=key, bytes=path.stat().st_size, sha256=sha(path))
        return path

    protect(prior/'PROTOCOL.json')
    protect(screen/'candidate/reports/SOURCE_ADMISSION.json')
    protect(asset_path)
    protect(weights)
    protect(old_receipt_path)
    windows = []
    reuse = {}
    selected_indices = [0, 9, 18, 27, 36, 45, 54, 63]
    for old in original['windows']:
        info = {key: old[key] for key in ['window', 'environment', 'data', 'common_cache', 'runtime']}
        data = pathlib.Path(info['data'])
        cache = pathlib.Path(info['common_cache'])
        manifest_path = protect(data/'INPUT_MANIFEST.json')
        manifest = read(manifest_path)
        if len(manifest['frames']) != 64:
            raise RuntimeError('Expected exactly64 input frames')
        for frame in manifest['frames']:
            rgb = protect(data/'rgb'/frame['filename'])
            if sha(rgb) != frame['sha256']:
                raise RuntimeError('RGB identity drift')
        for kind in ['depth', 'features']:
            receipt = read(protect(cache/f'{kind}_RECEIPT_064.json'))
            for row in receipt['records']:
                file = protect(cache/kind/f'{row["index"]:05d}.npz')
                if sha(file) != row['sha256']:
                    raise RuntimeError('Native cache drift')
        protect(info['runtime'])
        old_rows = [row for row in old_receipt['frames'] if row['window'] == info['window']]
        if [row['index'] for row in old_rows] != selected_indices:
            raise RuntimeError('Cached frame schedule mismatch')
        reuse_rows = []
        for row in old_rows:
            frame = manifest['frames'][row['index']]
            file = protect(old_root/row['file'])
            if (sha(file) != row['sha256'] or row['rgb_id'] != frame['rgb_id']
                    or row['rgb_sha256'] != frame['sha256']):
                raise RuntimeError('Cached MetricAnything output identity/hash mismatch')
            reuse_rows.append(dict(index=row['index'], rgb_id=row['rgb_id'], rgb_sha256=row['rgb_sha256'],
                                   source_path=str(file), source_sha256=row['sha256']))
        reuse[info['window']] = reuse_rows
        windows.append(info)

    sources = dict(metricanything=str(source/'models/student_depthmap'),
                   metricanything_repo=str(source), native=original['sources']['native'],
                   native_day=str(ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/upstream/DROID-W'),
                   evaluation=original['sources']['evaluation'], pose_math=original['sources']['pose_math'],
                   runner_reference=original['sources']['runner_reference'], native_config=original['sources']['native_config'],
                   old_inference=str(screen/'infer_candidates.py'))
    for label in ['metricanything', 'native', 'native_day']:
        path = pathlib.Path(sources[label])
        for file in sorted(path.rglob('*')):
            if file.is_file() and '.git' not in file.parts and file.suffix in {'.py', '.cpp', '.h', '.cu', '.cuh', '.json', '.toml', '.yaml'}:
                protect(file)
    for label in ['old_inference', 'evaluation', 'pose_math', 'runner_reference', 'native_config']:
        protect(sources[label])
    protect(ROOT.parent/'GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth')

    schedule = []
    orders = [['BASE', 'MA'], ['MA', 'BASE'], ['BASE', 'MA'], ['MA', 'BASE']]
    for window, order in zip(windows, orders):
        for arm in order:
            schedule.append(dict(window=window['window'], environment=window['environment'], arm=arm, seed=43))
    protocol = dict(
        study='METRICANYTHING_PROMPT_FREE_STUDENT_DEPTHMAP_TRAJECTORY_PILOT',
        date='2026-11-30', authorization='User approved execution of the previously proposed MetricAnything four-window full-trajectory pilot.',
        windows=windows, arms=['BASE', 'MA'], seed=43, schedule=schedule, maximum_tracking_runs=8,
        frames=64, stride=1, image_hw=[360, 640], local_buffer=96,
        source_commit=original['source_commit'], metricanything_source_revision=revision,
        metricanything_asset=asset, metricanything_weights=str(weights), sources=sources,
        old_cache=dict(path=str(old_root), receipt_sha256=sha(old_receipt_path), precision=old_receipt['precision'],
                       reused_indices=selected_indices, per_window=reuse),
        causal_contract='Current-frame independent depth only. Index<=current; no future RGB, GT, final BA map or offline smoothing.',
        preprocessing='Official Student DepthMap make_transform and infer; RGB bilinear640x360; explicit f_px=K[0]; BF16 model/autocast. Official inference applies focal conversion and depth clamp; no external scale/focal multiplier.',
        support_contract='BASE native Metric3D unchanged. MA raw depth retained everywhere; injected MA depth uses exactly finite positive native Metric3D support, with +inf elsewhere. Native zeros/absent constraints remain absent; no learned validity mask or confidence is invented.',
        injection='Only monocular depth input changes, including initialization. Retain native U, FiT3D, UBA, gamma_depth=.01, graph/iterations, Final BA and Filler. No A5, scale correction, fusion, or solver changes.',
        common_engineering='Local RTX5060 bounded study. Windows inference and existing WSL native tracking run sequentially. No installs, rebuilds, service/driver changes, process termination, or remote scientific jobs.',
        primary='Immutable causal emitted keyframes at actual emission. Compare both arms on their common emitted timestamps; adjacent-common-KF raw relative translation RMSE is primary, with rotation, Sim3/SE3 ATE, counts, gaps and emission delays.',
        secondary='Separately score offline FinalBA+Filler full64 trajectory with Sim3/SE3 ATE, raw RPE1/15/60 and path ratio. No offline result is labeled online.',
        gate=dict(local_translation_improvement_windows_at_least=3, minimum_local_translation_improvement_fraction=.05,
                  maximum_degradation_fraction=.10, protected_metrics=['online_sim3_ate', 'offline_se3_ate', 'offline_raw_rpe15_translation_rmse'],
                  completion_regression_allowed=False),
        stop='Stop on first engineering error; preserve the failed attempt and all unstarted runs. No silent retry, seed expansion or parameter change.',
        GT_policy='Runtime and inference never read GT. Separate CPU scorer reads GT only after all eight trajectories are sealed; no GT-based tuning or selection.',
        evidence='Hash lock for RGB, native caches, model/source, old reused outputs, DROID-W weights/extensions and code. Preserve online seals, BA calls, actual prior receipts and every failure.',
        coordinate_units='VIPER supplied game-coordinate translation units; no claim of physical metres or absolute metric calibration.',
        reuse_rule='Old selected outputs are reused only after source/checkpoint/precision/inference method, RGB identity and cache SHA checks; missing frames are newly inferred under the same adapter.')
    write(ROOT/'PROTOCOL.json', protocol)
    write(ROOT/'INPUT_LOCK.json', dict(files=list(protected.values()), protocol_sha256=sha(ROOT/'PROTOCOL.json'), GT_read=False))
    for folder in ['outputs', 'logs', 'results', 'cache', 'toolchain/tmp', 'toolchain/cache']:
        (ROOT/folder).mkdir(parents=True, exist_ok=True)
    print('PROTOCOL_FROZEN', len(protected), len(schedule), 'old_cache_frames', len(selected_indices)*len(windows), flush=True)


if __name__ == '__main__':
    main()
