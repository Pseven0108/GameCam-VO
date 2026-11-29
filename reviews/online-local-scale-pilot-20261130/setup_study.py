"""Freeze a bounded local experiment before reading any new trajectory scores."""
import pathlib
from common import ROOT, read, sha, write


def main():
    if (ROOT / 'PROTOCOL.json').exists():
        raise RuntimeError('Protocol already frozen')
    parent = ROOT.parent
    cross = parent / 'GameCam-VO-DEPTH-CROSS-WINDOW-20261129/candidate'
    screen = parent / 'GameCam-VO-DEPTH-PRIOR-SCREEN-20261129/candidate'
    sweep = parent / 'GameCam-VO-MODULE-SWEEP-20261128/candidate'
    previous = parent / 'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate'
    screen_protocol = read(screen / 'configs/SCREEN_TRACKING.json')
    windows = []
    identities = [('Day', 'train_004_01658-01721'), ('Night', 'train_010_00245-00308'),
                  ('Rain', 'train_031_00042-00105'), ('Snow', 'train_034_00956-01019')]
    protected = {}

    def protect(path):
        path = pathlib.Path(path)
        protected[str(path)] = dict(path=str(path), sha256=sha(path), bytes=path.stat().st_size)
        return path

    for environment, window in identities:
        day = environment == 'Day'
        data = (previous if day else cross) / 'data' / window
        cache = (previous if day else cross) / 'cache' / window
        uni = sweep / 'prior_cache/unidepth' if day else pathlib.Path(screen_protocol['caches']['UNIDEPTH|' + window])
        manifest = read(protect(data / 'INPUT_MANIFEST.json'))
        if len(manifest['frames']) != 64:
            raise RuntimeError('Expected 64 input images')
        receipt = read(protect(uni / 'RECEIPT.json'))
        prior_records = {r['index']: r for r in receipt['frames']}
        prior_files = {}
        for kind in ['depth', 'features']:
            cache_receipt = read(protect(cache / f'{kind}_RECEIPT_064.json'))
            for row in cache_receipt['records']:
                path = protect(cache / kind / f'{row["index"]:05d}.npz')
                if protected[str(path)]['sha256'] != row['sha256']:
                    raise RuntimeError('Prior/feature cache hash mismatch')
        for index, frame in enumerate(manifest['frames']):
            if sha(protect(data / 'rgb' / frame['filename'])) != frame['sha256']:
                raise RuntimeError('RGB identity mismatch')
            row = prior_records[index]
            if row['rgb_id'] != frame['rgb_id']:
                raise RuntimeError('UniDepth RGB index mismatch')
            if 'rgb_sha256' in row and row['rgb_sha256'] != frame['sha256']:
                raise RuntimeError('UniDepth RGB hash mismatch')
            path = protect(uni / row.get('file', f'{index:05d}.npz'))
            if protected[str(path)]['sha256'] != row['sha256']:
                raise RuntimeError('UniDepth cache hash mismatch')
            prior_files[str(index)] = str(path)
        windows.append(dict(window=window, environment=environment, data=str(data), common_cache=str(cache),
                            unidepth_cache=str(uni), unidepth_files=prior_files,
                            runtime=str((sweep if day else cross) / 'scripts/runtime_local.py')))
    reused_math = parent / 'GameCam-VO-FIXED-SHAPE-SCALE-20261129/scale_math.py'
    source = parent / 'GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W'
    settings = read(parent / 'GameCam-VO-FIXED-SHAPE-SCALE-20261129/PROTOCOL.json')['geometry_support']
    protocol = dict(
        study='CAUSAL_LOCAL_LOG_SCALE_NATIVE_UBA_PILOT_V1', date='2026-11-30',
        authorization='User requested executing the online sliding-window scale experiment, reusing existing source.',
        scope='Local RTX5060, existing VIPER 4x64 cached windows; single seed43 development pilot; no remote actions.',
        seed=43, windows=windows, arms=['BASE', 'UNIDEPTH', 'SHARED_SCALE', 'TEMPORAL_SCALE'],
        maximum_tracking_runs=16, frames=64, buffer=96, source_commit='c3414af6047d06bafc1a6645d09f23247f3b2cdc',
        reuse=dict(scale_math=str(reused_math), native_source=str(source),
                   evaluation=str(cross / 'src/evaluation.py'),
                   native_config=str(parent / 'GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml'),
                   hi_slam2=str(parent / 'GameCam-VO-MODULE-SWEEP-20261128/upstream/HI-SLAM2/hislam2/geom/ba.py')),
        geometry_support=settings,
        scale=dict(settled_keyframes=12, minimum_admitted_keyframes=5, minimum_pixels_per_keyframe=100,
                   log_mad_floor=0.05, huber_log_delta=0.1, temporal_weight=4.0,
                   max_correction_factor_per_input=1.25, max_solver_evaluations=50),
        causal_rule='At the first main frontend BA of an input, observe ONLY the preceding <=12 settled keyframes. Exclude the candidate keyframe. Cache and reuse targets for the remaining BA calls of that input. Read UniDepth tensors lazily by observed timestamp. No final map, filler, GT, future image or future feature tensor enters the observer.',
        method='Reuse geometric_support and median log(prior_depth*map_disparity). SHARED_SCALE fits one bounded log scale to the window. TEMPORAL_SCALE fits one bounded log scale per settled KF with Huber observations and first-difference temporal smoothness. Convert the frozen current-map disparities to scale-only prior targets d*exp(-x). Replace only admitted KF targets in a cloned native prior argument. Native UBA jointly optimizes poses/depths with its original graph, anchors, U, coefficients, iteration schedule. No direct pose multiplication or map mutation by the observer.',
        interpretation='Temporal regularization applies to residual scale corrections in the CURRENT native map gauge. This is a fixed-lag prototype, not a Kalman filter or a reproduction of HI-SLAM2; historical anchors and map consistency are mediated by native BA, not a newly proven globally consistent deformation model.',
        controls='BASE and UNIDEPTH use the same observer instrumentation but no scale target substitution. UNIDEPTH changes only the native monocular depth input. No confidence integration or A5 changes.',
        stage_order='Four BASE captures -> sealed GT-free observations -> separate CPU diagnosis -> proceed with 12 remaining conditions only if >=1 window has >=4 post-bootstrap emitted motions and IQR of log(GT distance / estimated distance) > log(1.1). This is a development gate, not a blind validation.',
        primary_metrics='Causal emitted keyframes on the per-window four-arm common timestamp intersection: raw adjacent-common-KF relative translation RMSE, rotation RMSE, SE3 ATE and Sim3 ATE; same pairs in all methods. Also matched frontend retained-KF state. Report exact sample counts.',
        secondary_metrics='Complete 64-frame final-BA+filler trajectories: raw RPE1/15/60, SE3/Sim3 ATE, raw path ratio. These are offline outputs and do not establish online improvement.',
        gate='TEMPORAL vs BASE and SHARED: lower primary adjacent-common-KF raw translation error in >=3/4 windows, no >10% Sim3 degradation in any window, and no completion regression. Single seed is exploratory even if passed.',
        GT_policy='No GT read in runtime/observer. Capture seal precedes separate CPU diagnosis/evaluation. GT distance ratios are diagnostic only; no per-frame GT scale enters optimization or parameter tuning.',
        timing='Cache-backed tracker and observer wall time only. Existing UniDepth cache inference timing is historical; no end-to-end real-time claim.',
        stop='First engineering failure stops schedule; preserve failed attempt; no silent retries or parameter changes, no new training/model downloads/CUDA compile, no remote operations, no larger dataset run.',
        references=[dict(url='https://arxiv.org/abs/1711.02768', role='Conceptual precedent: online Bayesian scale drift; its object-height observation model is NOT implemented.'),
                    dict(url='https://arxiv.org/html/2411.17982v2', role='Reference: alternating alignment and native geometry optimization. Reuse existing source rather than porting its entire SLAM stack.')])
    write(ROOT / 'PROTOCOL.json', protocol)
    for path in [reused_math, pathlib.Path(protocol['reuse']['evaluation']), pathlib.Path(protocol['reuse']['native_config']),
                 parent / 'GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth']:
        protect(path)
    for folder in [source, parent / 'GameCam-VO-MODULE-SWEEP-20261128/upstream/DROID-W']:
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path.suffix in {'.py', '.cpp', '.cu', '.h'}:
                protect(path)
    for window in windows:
        protect(window['runtime'])
    write(ROOT / 'INPUT_LOCK.json', dict(GT_read=False, files=list(protected.values()), protocol_sha256=sha(ROOT / 'PROTOCOL.json')))
    for folder in ['outputs', 'logs', 'results', 'toolchain/tmp', 'toolchain/cache']:
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    print('FROZEN', len(windows), 'windows', len(protected), 'protected files; no GT opened')


if __name__ == '__main__':
    main()

