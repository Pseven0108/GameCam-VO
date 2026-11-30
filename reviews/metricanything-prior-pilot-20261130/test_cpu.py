"""CPU-only preflight for the frozen two-arm MetricAnything study."""
import ast
import pathlib
import numpy as np
from common import ROOT, plan, verify_lock, write
from prior_contract import inject_metricanything, inverse_prior, validate_input


def main():
    p = plan(); checks = []
    assert len(p['schedule']) == 8 and len({(r['window'], r['arm']) for r in p['schedule']}) == 8
    assert p['schedule'][0]['environment'] == 'Day' and p['schedule'][0]['arm'] == 'BASE'
    assert p['arms'] == ['BASE', 'MA'] and all(row['seed'] == 43 for row in p['schedule'])
    assert p['metricanything_asset']['files'][0]['sha256'] == '4553a58de46664c26616829183cfb38db09e986d706c4c43e06f6a37e2bebddc'
    assert len(p['old_cache']['reused_indices']) == 8
    checks.append('Frozen eight-run schedule, Day BASE first, exact approved checkpoint and reuse manifest')
    for file in ROOT.glob('*.py'):
        ast.parse(file.read_text(encoding='utf-8'))
    for name in ['run_native.py', 'predict_metricanything.py']:
        text = (ROOT/name).read_text(encoding='utf-8')
        assert 'offline_gt' not in text and 'gt_c2w' not in text
    assert 'f_px=float(k[0])' in (ROOT/'predict_metricanything.py').read_text(encoding='utf-8')
    checks.append('Python sources parse; inference and tracker contain no GT loader and pass the real fx explicitly')
    native = np.full((360, 640), 4., dtype=np.float32)
    native[3, 3] = 0.; native[11, 11] = np.inf
    raw = np.full_like(native, 2.); raw[0, 0] = 999.99994
    injected, support = inject_metricanything(native, raw)
    assert not support[3, 3] and not support[11, 11] and np.isposinf(injected[3, 3]) and np.isposinf(injected[11, 11])
    np.testing.assert_array_equal(injected[support], raw[support])
    disparity = inverse_prior(injected)
    np.testing.assert_array_equal(disparity > 0, support)
    np.testing.assert_array_equal(disparity[3::8, 3::8] > 0, support[3::8, 3::8])
    assert np.isfinite(disparity).all()
    checks.append('Native zeros/+inf remain absent; MA values are exact on native support and absent outside, including 3::8')
    for w in p['windows']:
        manifest = __import__('json').loads((pathlib.Path(w['data'])/'INPUT_MANIFEST.json').read_text(encoding='utf-8-sig'))
        k = manifest['K_640x360']; assert len(manifest['frames']) == 64 and k[0] > 0
        with np.load(pathlib.Path(w['common_cache'])/'depth/00000.npz', allow_pickle=False) as values:
            validate_input(values['native_depth'])
    verify_lock()
    checks.append('All four 64-frame manifests, real focal lengths, native cache and locked inputs verified')
    write(ROOT/'results/CPU_TESTS.json', dict(status='PASS', checks=checks, GPU_used=False, GT_read=False))
    print('CPU_TESTS_PASS', len(checks), flush=True)


if __name__ == '__main__':
    main()
