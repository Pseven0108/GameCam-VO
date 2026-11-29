"""Download official inference weights and freeze existing inputs, CPU only."""
import datetime
import os
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import pathlib
import subprocess
import requests
import numpy as np
from anyup_utils import *


def main():
    assert not (ROOT / 'INPUT_LOCK.json').exists(), 'Preparation is one-shot'
    for directory in ['weights', 'logs', 'results', 'candidate/src', 'candidate/scripts', 'candidate/outputs',
                      'feature_cache', 'toolchain/tmp', 'toolchain/cache', 'toolchain/build', 'review']:
        (ROOT / directory).mkdir(parents=True, exist_ok=True)
    commit = subprocess.check_output(['git', '-C', str(ROOT / 'upstream/anyup'), 'rev-parse', 'HEAD'], text=True).strip()
    assert commit == ANYUP_COMMIT
    assert not subprocess.check_output(['git', '-C', str(ROOT / 'upstream/anyup'), 'status', '--porcelain'], text=True).strip()
    checkpoint = ROOT / 'weights/anyup_paper.pth'
    url = 'https://github.com/wimmerth/anyup/releases/download/checkpoint/anyup_paper.pth'
    if not checkpoint.exists():
        partial = checkpoint.with_suffix('.download')
        with requests.get(url, stream=True, timeout=(30, 180)) as response:
            response.raise_for_status()
            with partial.open('xb') as handle:
                for block in response.iter_content(1024 ** 2):
                    handle.write(block)
        partial.replace(checkpoint)
    write(ROOT / 'results/ANYUP_SOURCE.json', dict(repository='https://github.com/wimmerth/anyup', commit=commit,
          weight_url=url, bytes=checkpoint.stat().st_size, sha256=sha(checkpoint), model='anyup', use_natten=False,
          downloaded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), training=False))
    files = {checkpoint, ROOT / 'PROTOCOL.json'}
    files.update(p for p in (ROOT / 'upstream/anyup').rglob('*')
                 if p.is_file() and '.git' not in p.parts and p.suffix in {'.py', '.toml', '.md', '.yaml'})
    source = path(SOURCE_WIN)
    files.update(p for p in source.rglob('*') if p.is_file() and '.git' not in p.parts
                 and p.suffix in {'.py', '.cu', '.cpp', '.h', '.yaml'})
    files.add(path('D:/aaa/GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth'))
    files.add(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml'))
    files.add(path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py'))
    checks = []
    for w in plan()['windows']:
        data, cache = path(w['data']), path(w['cache'])
        m = read(data / 'INPUT_MANIFEST.json')
        assert len(m['frames']) == 64
        assert [r['rgb_id'] for r in m['frames']] == list(range(w['rgb_start'], w['rgb_start'] + 64))
        files.add(data / 'INPUT_MANIFEST.json')
        # GT bytes are hashed for identity, never deserialized by preparation/inference/tracking.
        files.add(data / 'offline_gt.npz')
        for r in m['frames']:
            p = data / 'rgb' / r['filename']
            assert sha(p) == r['sha256'], p
            files.add(p)
        for kind in ['features', 'depth']:
            receipt_path = cache / f'{kind}_RECEIPT_064.json'
            receipt = read(receipt_path)
            assert len(receipt['records']) == 64
            assert [r['index'] for r in receipt['records']] == list(range(64))
            files.add(receipt_path)
            for r in receipt['records']:
                p = cache / kind / f'{r["index"]:05d}.npz'
                assert sha(p) == r['sha256'], p
                files.add(p)
                with np.load(p, allow_pickle=False) as z:
                    a = z['feature'] if kind == 'features' else z['native_depth']
                    assert a.shape == ((25, 45, 384) if kind == 'features' else (360, 640)), (p, a.shape)
                    assert a.dtype == np.float32 and np.isfinite(a).all()
        checks.append(dict(window=w['window'], rgb=64, feature_caches=64, depth_caches=64,
                           manifest_sha256=sha(data/'INPUT_MANIFEST.json'), ground_truth_sha256=sha(data/'offline_gt.npz')))
    rows = [dict(path=str(p.resolve()), bytes=p.stat().st_size, sha256=sha(p)) for p in sorted(files, key=str)]
    write(ROOT / 'INPUT_LOCK.json', dict(status='FROZEN_BEFORE_GPU', files=rows, windows=checks,
          original_extension_expected_sha256=EXT_SHA, anyup_commit=commit, protocol_sha256=sha(ROOT / 'PROTOCOL.json')))
    print('INPUTS_FROZEN', len(rows), 'files;', len(checks) * 64, 'RGB frames', flush=True)


if __name__ == '__main__':
    main()
