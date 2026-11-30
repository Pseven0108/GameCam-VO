"""Freeze the approved development experiment and protected existing inputs."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import subprocess
import numpy as np
from dinov3_utils import *
from acquire_public_checkpoint import COMMIT, NAME, HASH

def main():
    assert not (ROOT/'INPUT_LOCK.json').exists(),'Preparation is one-shot'
    proposal=read(ROOT/'APPROVED_PROPOSAL.json')
    assert read(ROOT/'AUTHORIZATION.json')['status']=='APPROVED'
    old=read(path('D:/aaa/GameCam-VO-U-SENTRY-PILOT-20261130/PROTOCOL.json'))
    p={k:old[k] for k in ['windows','seeds','frames','tracking_hw','stride','buffer','gamma_depth','A5','units','aggregation']}
    assert [(w['rgb_start'],w['frames']) for w in p['windows']]==[(v['rgb_first'],64) for v in proposal['proposed_runs']['windows']]
    p.update(study='DINOV3_FEATURE_SOURCE_NATIVE_U',date='2026-11-30',
        authorization='User approved local DINOv3 native-U pilot',
        arms=['BASE_U_1','BASE_U_2','DINOV3_U'],max_tracking_runs=36,
        dinov3=dict(commit=COMMIT,checkpoint='weights/'+NAME,sha256=HASH,
            input_hw=[352,640],coarse_hwc=[22,40,384],precision='FP32 parameters/input/output; retain official internal dtype behavior',
            autocast=False,batch=1,patch_tokens='x_norm_patchtokens',storage_tokens=4),
        schedule='Seed43 all12; GT-free engineering gate; seeds44/45 remaining24',
        pair_order='Rotate three arms by (seed_index+window_index)%3',
        scoring='After queue closure only; frozen full64 global Sim3, SE3, RPE1/15/60',
        development_gate=proposal['proposed_continuation_gate'],
        failure_policy=proposal['admission_and_stop']['failures'],remote_connections=0,
        claim_limit=proposal['interface']['interpretation_limit'])
    write(ROOT/'PROTOCOL.json',p)
    for folder in ['candidate/outputs','toolchain/tmp','toolchain/cache','toolchain/build']:
        (ROOT/folder).mkdir(parents=True,exist_ok=True)
    upstream=ROOT/'upstream/dinov3'
    assert subprocess.check_output(['git','-C',str(upstream),'rev-parse','HEAD'],text=True).strip()==COMMIT
    assert not subprocess.check_output(['git','-C',str(upstream),'status','--porcelain'],text=True).strip()
    assert sha(ROOT/'weights'/NAME)==HASH
    files={ROOT/'weights'/NAME,ROOT/'PROTOCOL.json',ROOT/'APPROVED_PROPOSAL.json',ROOT/'AUTHORIZATION.json'}
    files.update(f for f in upstream.rglob('*') if f.is_file() and '.git' not in f.parts and f.suffix in {'.py','.toml','.md','.yaml'})
    source=path(SOURCE_WIN)
    files.update(f for f in source.rglob('*') if f.is_file() and '.git' not in f.parts and f.suffix in {'.py','.cu','.cpp','.h','.yaml'})
    for fn in ['D:/aaa/GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth',
               'D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml',
               'D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py']:
        files.add(path(fn))
    checks=[]
    for w in p['windows']:
        data,cache=path(w['data']),path(w['cache']);m=read(data/'INPUT_MANIFEST.json')
        assert len(m['frames'])==64
        assert [r['rgb_id'] for r in m['frames']]==list(range(w['rgb_start'],w['rgb_start']+64))
        files.update([data/'INPUT_MANIFEST.json',data/'offline_gt.npz']) # GT bytes only, never deserialize here.
        for r in m['frames']:
            f=data/'rgb'/r['filename'];assert sha(f)==r['sha256'];files.add(f)
        for kind in ['features','depth']:
            receipt=cache/f'{kind}_RECEIPT_064.json';rows=read(receipt)['records']
            assert len(rows)==64 and [r['index'] for r in rows]==list(range(64));files.add(receipt)
            for r in rows:
                f=cache/kind/f'{r["index"]:05d}.npz';assert sha(f)==r['sha256'];files.add(f)
                with np.load(f,allow_pickle=False) as z:
                    a=z['feature'] if kind=='features' else z['native_depth']
                    assert a.shape==((25,45,384) if kind=='features' else (360,640))
                    assert a.dtype==np.float32 and np.isfinite(a).all()
        checks.append(dict(window=w['window'],rgb=64,feature_caches=64,depth_caches=64,GT_deserialized=False))
    rows=[dict(path=str(f.resolve()),bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(files,key=str)]
    write(ROOT/'INPUT_LOCK.json',dict(status='FROZEN_BEFORE_GPU',files=rows,windows=checks,
        source_commit=COMMIT,original_extension_expected_sha256=EXT_SHA,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    print('INPUTS_FROZEN',len(rows),'files;256 RGB',flush=True)

if __name__=='__main__':main()
