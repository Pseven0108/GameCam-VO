"""GT-free matched-keyframe map consistency proxy at frontend termination."""
import csv
import numpy as np
from common import ROOT, geometry_module, localpath, plan, read, sha, write


def main():
    if not (ROOT / 'ZERO_CONTROL_COMPLETE.json').exists():
        raise RuntimeError('Wait for all controls')
    destination = ROOT / 'results/GEOMETRY_SUPPORT_AUDIT.csv'
    if destination.exists():
        raise RuntimeError('Geometry audit already exists')
    protocol = plan()
    geometry = geometry_module()
    rows = []
    for window in protocol['windows']:
        records = {}
        for arm in protocol['arms'] + ['MAP_SHAPE_ZERO']:
            out = ROOT / 'outputs' / (window['window'] + '__' + arm + '_seed43_001')
            if sha(out / 'frontend_state.npz') != read(out / 'ONLINE_SEAL.json')['frontend_state_sha256']:
                raise RuntimeError('Unsealed frontend map')
            with np.load(out / 'frontend_state.npz', allow_pickle=False) as data:
                records[arm] = {key: data[key].copy() for key in ['timestamps', 'poses_w2c', 'disps']}
        common = sorted(set.intersection(*[set(r['timestamps'].astype(int)) for r in records.values()]))
        manifest = read(localpath(window['data']) / 'INPUT_MANIFEST.json')
        intrinsics = np.asarray(manifest['K_640x360']) / 8
        for arm, record in records.items():
            lookup = {int(t): i for i, t in enumerate(record['timestamps'])}
            positions = [lookup[t] for t in common]
            support, counts = geometry.geometric_support(record['disps'][positions], record['poses_w2c'][positions],
                                                         intrinsics, protocol['geometry_support'])
            rows.append(dict(window=window['window'], environment=window['environment'], arm=arm,
                             common_retained_keyframes=len(common), supported_pixels=int(support.sum()),
                             total_pixels=int(support.size), support_fraction=float(support.mean()),
                             mean_supporting_views=float(counts.mean())))
    with destination.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(ROOT / 'results/GEOMETRY_AUDIT_COMPLETE.json', dict(status='COMPLETE', rows=len(rows), GT_read=False,
          stages=['FRONTEND_TERMINATION'], meaning='Two-view positive-parallax depth/roundtrip consistency on matched retained keyframes. Internal consistency only, not depth accuracy, static GT, reprojection-target fit, loop consistency, or fused-map correctness.'))
    print('GT_FREE_GEOMETRY_AUDIT_PASS', len(rows))


if __name__ == '__main__':
    main()
