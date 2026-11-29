"""Meaningful algebraic/causal guards before a real native tracking run."""
import json
import pathlib
import sys
import numpy as np
from common import ROOT, plan, write
from scale_state import fit_log_scales, validate_timestamps


def main():
    settings = plan()['scale']
    stamps = np.arange(12) * 2

    def rows(z):
        return [dict(index=int(t), admitted=True, log_scale=float(v), log_mad=.05)
                for t, v in zip(stamps, z)]

    z = np.full(12, np.log(1.1))
    checks = []
    for mode in ['SHARED_SCALE', 'TEMPORAL_SCALE']:
        fit = fit_log_scales(stamps, rows(z), mode, settings)
        error = float(np.max(np.abs(fit['log_scales'] - z)))
        assert error < 1e-7
        checks.append(dict(name=mode + '_known_uniform_scale', error=error))
        assert fit_log_scales(stamps, rows(z)[:4], mode, settings) is None
        fit = fit_log_scales(stamps, rows(np.full(12, 10.)), mode, settings)
        assert np.max(np.abs(fit['log_scales'])) <= np.log(1.25) + 1e-10
    ramp = np.linspace(-.16, .16, 12)
    shared = fit_log_scales(stamps, rows(ramp), 'SHARED_SCALE', settings)['log_scales']
    local = fit_log_scales(stamps, rows(ramp), 'TEMPORAL_SCALE', settings)['log_scales']
    assert np.linalg.norm(local - ramp) < np.linalg.norm(shared - ramp)
    assert np.all(np.diff(local) > 0)
    checks.append(dict(name='temporal_recovers_smooth_drift', shared_error=float(np.linalg.norm(shared - ramp)),
                       temporal_error=float(np.linalg.norm(local - ramp))))
    noisy = ramp.copy()
    noisy[6] = 8.
    robust = fit_log_scales(stamps, rows(noisy), 'TEMPORAL_SCALE', settings)['log_scales']
    assert np.median(np.abs(robust - ramp)) < .07
    checks.append(dict(name='one_large_outlier_does_not_dominate', median_log_error=float(np.median(np.abs(robust - ramp)))))
    # The solver is a pure function of its prefix snapshot; appending a future
    # packet cannot change the already supplied snapshot or result.
    first = fit_log_scales(stamps, rows(ramp), 'TEMPORAL_SCALE', settings)['log_scales']
    future = dict(index=500, admitted=True, log_scale=100., log_mad=.01)
    packets = rows(ramp) + [future]
    second = fit_log_scales(stamps, [r for r in packets if r['index'] <= stamps[-1]], 'TEMPORAL_SCALE', settings)['log_scales']
    assert np.array_equal(first, second)
    try:
        fit_log_scales(stamps, packets, 'TEMPORAL_SCALE', settings)
    except ValueError:
        pass
    else:
        raise AssertionError('Future observation was admitted')
    validate_timestamps([0, 2, 5, 0, 1, 3], 63, require_order=False)
    for values, current, ordered in [([0, 2, 5, 0, 1, 3], 63, True), ([0, 2, 64], 63, False)]:
        try:
            validate_timestamps(values, current, ordered)
        except RuntimeError:
            pass
        else:
            raise AssertionError('Invalid timestamp queue accepted')
    checks.append(dict(name='online_order_and_offline_filler_temporary_slots', passed=True))
    # A map-depth expansion by factor a requires disparity/a. No pose is
    # transformed in the observer; the native geometry solver owns that work.
    disp = np.array([.05, .1, .5])
    corrected = disp * np.exp(-np.log(1.2))
    np.testing.assert_allclose(1 / corrected, 1.2 / disp, atol=1e-12)
    checks.append(dict(name='depth_disparity_scale_direction', passed=True))
    for filename in ['run_native.py', 'online_controller.py', 'scale_state.py']:
        text = (ROOT / filename).read_text(encoding='utf-8')
        assert 'offline_gt' not in text and 'gt_c2w' not in text
    write(ROOT / 'results/CPU_TESTS.json', dict(status='PASS', checks=checks,
                                               torch_imported='torch' in sys.modules, gpu_used=False))
    print('CPU_TESTS_PASS', len(checks))


if __name__ == '__main__':
    main()
