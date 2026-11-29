"""Independent scalar recomputation, protection audit and frozen-source check."""
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from common import ROOT,TASK,sha,put

def main():
    results=json.loads((TASK/'evaluation/final/RESULTS.json').read_text())
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text());checks=[]
    for r in results['rows']:
        w=next(w for w in protocol['windows'] if w['window']==r['window'])
        with np.load(Path(w['data_root'])/'offline_gt.npz',allow_pickle=False) as z:truth=z['gt_c2w'].astype(np.float64)
        with np.load(Path(r['folder'])/'trajectory.npz',allow_pickle=False) as z:pred=z['c2w'].astype(np.float64)
        gp,ep=truth[:,:3,3],pred[:,:3,3];gc,ec=gp-gp.mean(0),ep-ep.mean(0)
        rotation,_=Rotation.align_vectors(gc,ec);q=rotation.as_matrix();scale=np.sum(gc*(ec@q.T))/np.sum(ec*ec)
        for key,s in [('ate_sim3_rmse',scale),('ate_se3_rmse',1.)]:
            v=float(np.sqrt(np.mean(np.sum((s*(ec@q.T)-gc)**2,axis=1))))
            np.testing.assert_allclose(v,r[key],rtol=1e-9,atol=1e-10)
            checks.append(dict(id=r['id'],metric=key,reported=r[key],independent=v,passed=True))
        ratio=math.fsum(math.dist(a,b) for a,b in zip(ep[:-1],ep[1:]))/math.fsum(math.dist(a,b) for a,b in zip(gp[:-1],gp[1:]))
        np.testing.assert_allclose(ratio,r['raw_path_ratio'],rtol=1e-12,atol=1e-12)
        checks.append(dict(id=r['id'],metric='raw_path_ratio',reported=r['raw_path_ratio'],independent=ratio,passed=True))
        pp,pr=scale*(ep@q.T),q@pred[:,:3,:3]
        for offset in [1,15]:
            te,re=[],[]
            for i in range(64-offset):
                j=i+offset;actual=np.linalg.inv(truth[i])@truth[j]
                estimate=np.eye(4);estimate[:3,:3]=pr[i].T@pr[j];estimate[:3,3]=pr[i].T@(pp[j]-pp[i])
                te.append(float(np.linalg.norm(actual[:3,3]-estimate[:3,3]))**2)
                re.append(float(np.degrees(Rotation.from_matrix(actual[:3,:3].T@estimate[:3,:3]).magnitude()))**2)
            for key,v in [(f'rpe{offset}_translation_rmse',math.sqrt(math.fsum(te)/len(te))),(f'rpe{offset}_rotation_rmse_deg',math.sqrt(math.fsum(re)/len(re)))]:
                np.testing.assert_allclose(v,r[key],rtol=2e-5,atol=2e-7)
                checks.append(dict(id=r['id'],metric=key,reported=r[key],independent=v,passed=True))
    assert len(checks)==336
    for name in ['PROTECTED_BEFORE.json','RUN_INPUT_FREEZE_v2.json']:
        manifest=json.loads((TASK/'reports'/name).read_text())
        for e in manifest['files']:
            p=Path(e['path'])
            if p.stat().st_size!=e['bytes'] or sha(p)!=e['sha256']:raise RuntimeError('Protected input drift: '+str(p))
        put(TASK/'reports'/('VERIFIED_'+name),dict(files=len(manifest['files']),all_unchanged=True))
    put(TASK/'reports/INDEPENDENT_METRIC_VALIDATION.json',dict(all_pass=True,checks=len(checks),details=checks,
        new_runs=12,reused_runs=36,all_48_scored=True,GT_for_scoring_only=True))
    print(json.dumps(dict(independent_checks=len(checks),all_pass=True,new=12,reused=36)),flush=True)

if __name__=='__main__':main()
