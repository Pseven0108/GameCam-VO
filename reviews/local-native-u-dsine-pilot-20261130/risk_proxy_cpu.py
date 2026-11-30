"""Evaluate ranking against GT-pose epipolar violation, not true depth error."""
import os,sys
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from dsine_utils import *
assert (ROOT/'results/scoring/COMPLETE.json').exists()
rows=[];all_values={}
for w in plan()['windows']:
    folder=ROOT/'candidate/outputs'/run_id(w['window'],43,'BASE_U_1')
    if not (folder/'COMPLETE.json').exists():continue
    with np.load(path(w['data'])/'offline_gt.npz',allow_pickle=False) as z:gt=z['gt_c2w'].astype(np.float64)
    values={k:[] for k in ['proxy_error_BA_pixels','normal_angle','normal_risk','native_U_risk','combined_risk']}
    for file in sorted((folder/'gate_samples').glob('*.npz')):
        with np.load(file,allow_pickle=False) as z:
            ii,jj=z['ii'],z['jj'];timestamps=z['timestamps'].astype(int);si,tj=timestamps[ii],timestamps[jj]
            rot=gt[tj,:3,:3].transpose(0,2,1)@gt[si,:3,:3]
            t=np.einsum('eab,eb->ea',gt[tj,:3,:3].transpose(0,2,1),gt[si,:3,3]-gt[tj,:3,3])
            fx,fy,cx,cy=z['K'].astype(float);K=np.array([[fx,0,cx],[0,fy,cy],[0,0,1.]]);ki=np.linalg.inv(K)
            skew=np.zeros((len(t),3,3));skew[:,0,1]=-t[:,2];skew[:,0,2]=t[:,1];skew[:,1,0]=t[:,2];skew[:,1,2]=-t[:,0];skew[:,2,0]=-t[:,1];skew[:,2,1]=t[:,0]
            fundamental=ki.T@(skew@rot)@ki
            yy,xx=np.mgrid[:45,:80];p=np.stack([xx,yy,np.ones_like(xx)],-1)
            target=z['target'].astype(float);q=np.concatenate([target.transpose(0,2,3,1),np.ones((*target.shape[:1],45,80,1))],-1)
            fp=np.einsum('eab,hwb->ehwa',fundamental,p);ftq=np.einsum('eba,ehwb->ehwa',fundamental,q)
            residual=(q*fp).sum(-1);denom=(fp[...,:2]**2).sum(-1)+(ftq[...,:2]**2).sum(-1)
            error=np.abs(residual)/np.sqrt(np.maximum(denom,1e-30))
            mask=z['positive_mass']&z['normal_eligible']&(ii!=jj)[:,None,None]&(np.linalg.norm(t,axis=1)>1e-8)[:,None,None]&(denom>1e-20)&np.isfinite(error)
            uba=np.clip(1/np.maximum(45*z['source_U'].astype(float)-35,.1),0,1)
            v=dict(proxy_error_BA_pixels=error[mask],normal_angle=z['angle'][mask].astype(float),normal_risk=1-z['spatial_factor'][mask].astype(float),native_U_risk=1-uba[mask],combined_risk=1-uba[mask]*z['spatial_factor'][mask])
            for k in values:values[k].append(v[k])
    values={k:np.concatenate(v) if v else np.array([]) for k,v in values.items()}
    for k,v in values.items():all_values.setdefault(k,[]).append(v)
    def summarize(environment,v):
        labels=v['proxy_error_BA_pixels']>1.;n=len(labels);scores={}
        for k in ['normal_angle','normal_risk','native_U_risk','combined_risk']:
            distinct=np.unique(v[k]).size>1
            scores[k]=dict(AUROC=float(roc_auc_score(labels,v[k])) if n and labels.any() and not labels.all() else None,
                spearman_with_proxy=float(spearmanr(v[k],v['proxy_error_BA_pixels']).statistic) if distinct and n>1 else None,distinct_score=distinct)
        return dict(environment=environment,visits=n,proxy_bad_visits=int(labels.sum()),proxy_bad_fraction=float(labels.mean()) if n else None,scores=scores)
    rows.append(summarize(w['environment'],values))
if rows:rows.append(summarize('POOLED_DESCRIPTIVE',{k:np.concatenate(v) for k,v in all_values.items()}))
write(ROOT/'results/scoring/RISK_PROXY.json',dict(status='COMPLETE',rows=rows,
    label='sqrt Sampson epipolar distance under GT camera poses >1 native BA pixel (=8 tracking RGB pixels)',
    source='Only first/selected BASE_U_1 BA-entry snapshots; common normal-eligible positive-mass visits',
    limitation='Proxy for camera-rigid correspondence violation. No dense correspondence/depth labels, motion ground truth or probability calibration. Repeated visits are not independent samples. Pooled values descriptive.',
    tuning=False,remote_connections=0))
print('RISK_PROXY_COMPLETE',flush=True)
