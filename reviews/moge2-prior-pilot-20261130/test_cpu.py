"""Test actual boundary adapters against native inverse-depth semantics on CPU."""
import ast
import pathlib
import numpy as np
from common import ROOT,plan,read,write,verify_lock
from prior_contract import common_inputs,inverse_prior,validate_input,horizontal_fov,pixel_intrinsics


def main():
    p=plan();checks=[];schedule=p['schedule']
    assert len(schedule)==12 and len({(r['window'],r['arm']) for r in schedule})==12
    assert schedule[0]['environment']=='Day' and schedule[0]['arm']=='BASE' and all(r['seed']==43 for r in schedule)
    assert p['moge_asset']['files'][0]['sha256']=='79a16621928c2bf0ed04659218c55c01075e950507f40bb3332fb4c873d3e1dc'
    checks.append('Authorized12 conditions,Day BASE first,one exact MoGe-v2 checkpoint')
    for path in ROOT.glob('*.py'):ast.parse(path.read_text(encoding='utf-8'))
    for name in ['run_native.py','ba_observer.py','predict_moge.py']:
        source=(ROOT/name).read_text(encoding='utf-8');assert 'offline_gt' not in source and 'gt_c2w' not in source
    checks.append('Sources parse;runtime and inference contain no evaluation GT loader')
    native=np.full((360,640),4.,dtype=np.float32);native[3,3]=0;raw=np.full_like(native,2.)
    mask=np.ones_like(native,dtype=bool);mask[3,11]=False;raw[11,3]=np.inf;raw[11,11]=np.nan;raw[19,3]=-1
    original=native.copy();b,c,support=common_inputs(native,raw,mask)
    np.testing.assert_array_equal(native,original)
    expected=np.isfinite(raw)&(raw>0)&mask&(native>0)
    np.testing.assert_array_equal(support,expected)
    for values in [b,c]:
        inv=inverse_prior(values)
        np.testing.assert_array_equal(inv>0,support);assert (inv[~support]==0).all()
        np.testing.assert_array_equal(inv[3::8,3::8]>0,support[3::8,3::8]);assert np.isfinite(inv).all()
    assert inverse_prior(native)[3,3]==0
    checks.append('Native zero preserved;B/C identical support at full and native3::8 levels;+inf converts to0 prior')
    for bad in [np.nan,-np.inf,-1.]:
        invalid=b.copy();invalid[0,0]=bad
        try:validate_input(invalid,support)
        except RuntimeError:pass
        else:raise AssertionError('Invalid supported input accepted')
    checks.append('Reject NaN,negative and negative infinity at supported pixels')
    for w in p['windows']:
        m=read(pathlib.Path(w['data'])/'INPUT_MANIFEST.json');k=np.array(m['K_640x360']);fov=horizontal_fov(k)
        fx=640/(2*np.tan(np.deg2rad(fov/2)))
        normalized=np.array([[fx/640,0,.5],[0,fx/360,.5],[0,0,1.]])
        np.testing.assert_allclose(pixel_intrinsics(normalized),k,atol=5e-4,rtol=0)
        with np.load(pathlib.Path(w['common_cache'])/'depth/00000.npz',allow_pickle=False) as z:validate_input(z['native_depth'])
    verify_lock();checks.append('All four real K/FoV/pixel-centre roundtrips and native caches pass,input/source hashes preserved')
    write(ROOT/'results/CPU_TESTS.json',dict(status='PASS',checks=checks,GPU_used=False));print('CPU_TESTS_PASS',len(checks),flush=True)


if __name__=='__main__':main()
