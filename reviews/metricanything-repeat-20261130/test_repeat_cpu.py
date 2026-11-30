"""Meaningful CPU preflight for seed propagation, fixed design and observer purity."""
import os
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
import ast
import tempfile
import types
import numpy as np
import torch
from common import ROOT, plan, read, write, verify_lock, sha
from prior_contract import inject_metricanything, inverse_prior
from ba_observer import install


def main():
    checks = []
    p = plan()
    expected = {(w['window'], arm, seed) for w in p['windows'] for arm in ['BASE','MA'] for seed in [44,45,46]}
    actual = [(r['window'],r['arm'],r['seed']) for r in p['schedule']]
    assert len(actual) == 24 and set(actual) == expected
    assert p['seeds'] == [44,45,46] and not p['historical_reference']['included_in_new_seed_gates']
    assert all(p['schedule'][i]['window'] == p['schedule'][i+1]['window'] and p['schedule'][i]['seed'] == p['schedule'][i+1]['seed'] for i in range(0,24,2))
    checks.append('24 unique conditions; three fresh seeds; adjacent paired arms with predeclared alternating order')
    source = (ROOT/'run_native.py').read_text(encoding='utf-8')
    for token in ['setup_seed(args.seed)', "cfg['setup_seed']=args.seed", 'seed=args.seed', 'SEED_RECEIPT.json']:
        assert token in source
    assert 'seed43' not in source and 'setup_seed(43)' not in source
    assert 'offline_gt' not in source and 'gt_c2w' not in source
    assert 'exist_ok=False' in source and 'Future cached depth access' in source
    for file in ROOT.glob('*.py'):
        ast.parse(file.read_text(encoding='utf-8'))
    checks.append('Seed reaches native RNG/config/receipts; unique output names; causal cache guards and no GT loader retained')
    native = np.full((360,640),4,dtype=np.float32)
    native[3,3] = 0; native[11,11] = np.inf
    raw = np.full_like(native,2)
    injected, support = inject_metricanything(native,raw)
    np.testing.assert_array_equal(injected[support],raw[support])
    np.testing.assert_array_equal(inverse_prior(injected)>0,support)
    np.testing.assert_array_equal(inverse_prior(injected)[3::8,3::8]>0,support[3::8,3::8])
    checks.append('Native absent-prior support remains absent, including low-resolution native samples')

    class FakeVideo:
        def __init__(self):
            self.counter=types.SimpleNamespace(value=2)
            self.timestamp=torch.tensor([0.,1.])
            self.poses=torch.zeros((2,7)); self.disps=torch.ones((2,2,2))
            self.mono_disps=torch.full((2,2,2),2.); self.uncertainties=torch.ones((2,2,2))
            self._pilot_input=1; self._pilot_stage='FRONTEND_MAIN_LOOP'; self.metric_depth_reg=True
            self.cfg={'tracking':{'uncertainty_params':{'gamma_depth':.01}}}
            self.native_calls=0
        def reproject(self,ii,jj):
            return torch.zeros((1,len(ii),2,2,2)), torch.ones((1,len(ii),2,2,1))
        def ba(self,target,weight,eta,ii,jj,t0=1,t1=None,iters=2,motion_only=False,enable_update_uncer=False,enable_udba=False):
            self.native_calls+=1
            return 71
    video=FakeVideo()
    args=[torch.ones((1,2,2,2)),torch.ones((1,2,2,2)),torch.ones((1,2,2)),torch.tensor([0]),torch.tensor([1])]
    state=[t.clone() for t in [video.poses,video.disps,video.mono_disps,video.uncertainties,*args]]
    rng=torch.get_rng_state().clone()
    with tempfile.TemporaryDirectory(dir=ROOT/'toolchain/tmp') as temporary:
        from pathlib import Path
        counts=install(video,Path(temporary))
        assert video.ba(*args) == 71 and counts == [1] and video.native_calls == 1
        log=read_lines=__import__('json').loads((Path(temporary)/'BA_CALLS.jsonl').read_text())
        assert log['pre_update']['gpu_projection_probe'] is False
        assert abs(log['pre_update']['prior_map_log_discrepancy']['median']+np.log(2))<1e-6
    for a,b in zip(state,[video.poses,video.disps,video.mono_disps,video.uncertainties,*args]):
        assert torch.equal(a,b)
    assert torch.equal(rng,torch.get_rng_state()) and not torch.cuda.is_initialized()
    checks.append('Observer calls native BA exactly once and preserves inputs, state, RNG and return value; prior/map log difference tested analytically; GPU reprojection absent')
    verify_lock()
    for w in p['windows']:
        receipt=read(ROOT/'cache'/w['window']/'MA/RECEIPT.json')
        assert len(receipt['frames'])==64 and receipt['status']=='COMPLETE_64'
    checks.append('All original input locks and 256 current-frame cache identities verified')
    write(ROOT/'results/CPU_TESTS.json',dict(status='PASS',checks=checks,GPU_used=False,GT_read=False))
    print('CPU_TESTS_PASS',len(checks),flush=True)


if __name__=='__main__':
    main()
