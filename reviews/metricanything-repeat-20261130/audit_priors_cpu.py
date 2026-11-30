"""Audit raw predictions, original native support and exact injected values."""
import numpy as np
from common import ROOT, plan, read, write, sha, localpath, save_table
from prior_contract import native_support, inverse_prior, inject_metricanything


def main():
    p = plan(); registry = {}; rows = []
    for w in p['windows']:
        folder = ROOT/'cache'/w['window']
        raw_receipt = read(folder/'RAW_RECEIPT.json')
        derived_receipt = read(folder/'MA/RECEIPT.json')
        if raw_receipt['status'] != 'COMPLETE_64' or derived_receipt['status'] != 'COMPLETE_64':
            raise RuntimeError('Incomplete MetricAnything cache')
        if len(raw_receipt['frames']) != 64 or len(derived_receipt['frames']) != 64:
            raise RuntimeError('Expected64 raw and injected priors')
        for index, row in enumerate(raw_receipt['frames']):
            if row['index'] != index or row['maximum_input_index'] != index:
                raise RuntimeError('Prior causality/index mismatch')
            if sha(row['raw_path']) != row['raw_sha256']:
                raise RuntimeError('Raw prediction hash mismatch')
            with np.load(row['raw_path'], allow_pickle=False) as values:
                raw = values['raw_depth'].copy()
            cache_path = localpath(w['common_cache'])/'depth'/f'{index:05d}.npz'
            with np.load(cache_path, allow_pickle=False) as values:
                native = values['native_depth'].copy()
            support = native_support(native)
            expected, expected_support = inject_metricanything(native, raw)
            inject = row['path']
            if sha(inject) != row['sha256']:
                raise RuntimeError('Injected prior hash mismatch')
            with np.load(inject, allow_pickle=False) as values:
                depth = values['depth'].copy(); stored_support = values['support'].copy()
            np.testing.assert_array_equal(stored_support, support)
            np.testing.assert_array_equal(expected_support, support)
            np.testing.assert_array_equal(depth, expected)
            inverse = inverse_prior(depth)
            np.testing.assert_array_equal(inverse > 0, support)
            np.testing.assert_array_equal(inverse[3::8, 3::8] > 0, support[3::8, 3::8])
            if not np.isfinite(inverse).all():
                raise RuntimeError('Nonfinite native inverse prior')
            rows.append(dict(window=w['window'], environment=w['environment'], index=index,
                raw_max=float(raw.max()), raw_median=float(np.median(raw)),
                near_upper_limit_fraction=float(np.mean(raw >= 999.0)),
                native_support_fraction=float(support.mean()), lowres_support_fraction=float(support[3::8, 3::8].mean()),
                reused_screen_output=row['mode'] == 'REUSED_VERIFIED_SCREEN_OUTPUT',
                injected_values_exact=True, native_support_exact=True, zero_disparity_outside_support=True,
                max_input_index=index))
        registry[w['window']] = derived_receipt
    if len(rows) != 256:
        raise RuntimeError('Expected 256 audited priors')
    write(ROOT/'CACHE_REGISTRY.json', registry)
    save_table(ROOT/'results/PRIOR_SUPPORT_AUDIT.csv', rows)
    summary = []
    for w in p['windows']:
        group = [r for r in rows if r['window'] == w['window']]
        summary.append(dict(window=w['window'], environment=w['environment'], frames=len(group),
            mean_native_support=float(np.mean([r['native_support_fraction'] for r in group])),
            mean_lowres_support=float(np.mean([r['lowres_support_fraction'] for r in group])),
            mean_near_upper_limit_fraction=float(np.mean([r['near_upper_limit_fraction'] for r in group])),
            cached_prior_frames_reused=sum(r['reused_screen_output'] for r in group)))
    write(ROOT/'results/PRIOR_AUDIT_COMPLETE.json', dict(status='PASS', raw_frames=256, injected_frames=256,
        full_and_lowres_native_support_exact=True, injected_values_exact=True, no_gt=True, summary=summary))
    print('PRIOR_AUDIT_PASS', len(rows), flush=True)


if __name__ == '__main__':
    main()
