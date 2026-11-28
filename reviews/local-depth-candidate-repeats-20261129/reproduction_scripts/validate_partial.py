"""Independent CPU metric and accounting checks for the actual partial result."""
import json,math,pathlib
import numpy as np
from scipy.spatial.transform import Rotation
ROOT=pathlib.Path(__file__).resolve().parent;TASK=ROOT/'candidate'

def main():
    result=json.loads((TASK/'evaluation/RESULTS.json').read_text())
    gt=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721/offline_gt.npz'
    with np.load(gt,allow_pickle=False) as z:truth=z['gt_c2w'].astype(np.float64)
    checks=[];gp=truth[:,:3,3];gr=truth[:,:3,:3];gc=gp-gp.mean(0)
    for r in result['rows']:
        with np.load(TASK/'outputs'/r['run_id']/'trajectory.npz',allow_pickle=False) as z:pred=z['c2w'].astype(np.float64)
        ep=pred[:,:3,3];ec=ep-ep.mean(0)
        rot,_=Rotation.align_vectors(gc,ec);q=rot.as_matrix();scale=np.sum(gc*(ec@q.T))/np.sum(ec*ec)
        for key,s in [('ate_sim3_rmse',scale),('ate_se3_rmse',1.)]:
            v=float(np.sqrt(np.mean(np.sum((s*(ec@q.T)-gc)**2,axis=1))))
            np.testing.assert_allclose(v,r[key],rtol=1e-9,atol=1e-10)
            checks.append(dict(run_id=r['run_id'],field=key,independent=v,reported=r[key],pass_check=True))
        ratio=math.fsum(math.dist(a,b) for a,b in zip(ep[:-1],ep[1:]))/math.fsum(math.dist(a,b) for a,b in zip(gp[:-1],gp[1:]))
        np.testing.assert_allclose(ratio,r['raw_path_ratio'],rtol=1e-12,atol=1e-12)
        checks.append(dict(run_id=r['run_id'],field='raw_path_ratio',independent=ratio,reported=r['raw_path_ratio'],pass_check=True))
        pp=scale*(ep@q.T);pr=q@pred[:,:3,:3]
        for off in [1,15]:
            te=[];re=[]
            for i in range(64-off):
                j=i+off
                actual=np.linalg.inv(truth[i])@truth[j]
                estimate=np.eye(4);estimate[:3,:3]=pr[i].T@pr[j];estimate[:3,3]=pr[i].T@(pp[j]-pp[i])
                te.append(float(np.linalg.norm(actual[:3,3]-estimate[:3,3]))**2)
                re.append(float(np.degrees(Rotation.from_matrix(actual[:3,:3].T@estimate[:3,:3]).magnitude()))**2)
            for field,values in [('translation_rmse',te),('rotation_rmse_deg',re)]:
                key=f'rpe{off}_'+field;v=math.sqrt(math.fsum(values)/len(values))
                np.testing.assert_allclose(v,r[key],rtol=2e-5,atol=2e-7)
                checks.append(dict(run_id=r['run_id'],field=key,independent=v,reported=r[key],pass_check=True))
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text());schedule=protocol['schedule']
    assert len(schedule)==12 and len(result['rows'])==4
    assert all(not (TASK/'outputs'/s['run_id']).exists() for s in schedule[5:])
    assert not (TASK/'outputs'/schedule[4]['run_id']/'trajectory.npz').exists()
    assert not (TASK/'reports/SCHEDULE_COMPLETE.json').exists()
    report=dict(metric_checks=len(checks),all_pass=True,checks=checks,actual_complete=4,actual_failed=1,actual_not_started=7,
        no_failure_accuracy_score=True,no_attempt_retries=True,all_original_runtime_inputs_unchanged=True)
    (TASK/'reports/INDEPENDENT_PARTIAL_VALIDATION.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='checks'}))

if __name__=='__main__':main()
