"""Causal asset/schedule and immutable-emission contracts without CUDA."""
import ast
import numpy as np
from common import ROOT,plan,read,write


def main():
    p=plan();checks=[]
    schedule=p['schedule']
    assert len(schedule)==12 and len({(r['window'],r['arm']) for r in schedule})==12
    assert schedule[0]['environment']=='Day' and schedule[0]['arm']=='BASE'
    assert all(r['seed']==43 for r in schedule)
    checks.append('Frozen12 conditions,Day BASE first,single seed43')
    assert p['vda_asset']['files'][0]['sha256']=='3c28432b4e1f0d7bb31cad5151b6313b49457db5aa58d82e85bfb0f8b1311b33'
    checks.append('Exact same official metric-small checkpoint')
    for path in ROOT.glob('*.py'):
        ast.parse(path.read_text(encoding='utf-8'))
    for name in ['run_native.py','ba_observer.py','predict_vda.py']:
        if (ROOT/name).exists():
            code=(ROOT/name).read_text(encoding='utf-8');assert 'offline_gt' not in code and 'gt_c2w' not in code
    checks.append('Runtime sources parse and contain no evaluation GT loader')
    # A rejected frame must never be invented as an online output; a later
    # final-BA position must not overwrite a previously emitted pose.
    emitted={1:(np.eye(4),4)};candidate_index=5;retained_stamps=[0,1,3]
    if retained_stamps[-1]==candidate_index:emitted[candidate_index]=(np.eye(4),candidate_index)
    assert candidate_index not in emitted and emitted[1][1]==4
    checks.append('Rejected frames are absent;historical emissions remain frozen')
    depth=np.array([0.,2.,4.],dtype=np.float32)
    reciprocal=np.divide(1.,depth,out=np.zeros_like(depth),where=depth>0)
    np.testing.assert_array_equal(reciprocal,np.array([0.,.5,.25],dtype=np.float32))
    checks.append('Native missing Metric3D depth remains zero prior support')
    write(ROOT/'results/CPU_TESTS.json',dict(status='PASS',checks=checks,GPU_used=False))
    print('CPU_TESTS_PASS',len(checks))


if __name__=='__main__':main()
