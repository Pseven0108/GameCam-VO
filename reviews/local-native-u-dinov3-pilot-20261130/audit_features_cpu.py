"""Describe feature statistics and shared-head U changes after queue closure."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['OMP_NUM_THREADS']='4'
import csv
import sys
import numpy as np
import torch
from dinov3_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from feature_observer import native_grid

def main():
    assert (ROOT/'SCHEDULE_COMPLETE.json').exists() or (ROOT/'SCHEDULE_STOPPED.json').exists() or (ROOT/'EXPERIMENT_STOPPED.json').exists()
    verify_lock(execution=True);torch.set_num_threads(4);rows=[]
    for w in plan()['windows']:
        for index in [0,16,32,48,63]:
            values=[]
            for folder in [path(w['cache'])/'features',ROOT/'feature_cache'/w['window']]:
                with np.load(folder/f'{index:05d}.npz',allow_pickle=False) as z:coarse=torch.from_numpy(z['feature'].copy())
                grid=native_grid(coarse).contiguous().numpy().astype(np.float64)
                values.append(grid)
            base,candidate=values
            # Channel axes of separately trained backbones are not aligned.
            # Do not interpret cross-backbone channel cosine or L2 as semantic quality.
            for seed in plan()['seeds']:
                folder=ROOT/'candidate/outputs'/run_id(w['window'],seed,'BASE_U_1')
                if not (folder/'COMPLETE.json').exists():continue
                affine=np.load(folder/'initial_affine.npy',allow_pickle=False).astype(np.float64)
                u=[];weights=[]
                for grid in values:
                    y=np.einsum('chw,c->hw',grid,affine[:-1])+affine[-1]
                    value=np.logaddexp(np.log(1.1),y);u.append(value);weights.append(np.clip(1/np.maximum(45*value-35,.1),0,1))
                delta=u[1]-u[0];corr=float(np.corrcoef(u[0].ravel(),u[1].ravel())[0,1])
                rows.append(dict(environment=w['environment'],window=w['window'],index=index,seed=seed,
                    base_feature_mean=float(base.mean()),candidate_feature_mean=float(candidate.mean()),base_feature_std=float(base.std()),candidate_feature_std=float(candidate.std()),
                    fixed_head_U_BASE_mean=float(u[0].mean()),fixed_head_U_DINOV3_mean=float(u[1].mean()),
                    fixed_head_U_delta_mean=float(delta.mean()),fixed_head_U_delta_spatial_std=float(delta.std()),fixed_head_U_spatial_correlation=corr,
                    fixed_head_UBA_BASE_mean=float(weights[0].mean()),fixed_head_UBA_DINOV3_mean=float(weights[1].mean()),
                    fixed_head_UBA_changed_fraction=float((np.abs(weights[1]-weights[0])>1e-6).mean())))
    out=ROOT/'results/scoring'
    if rows:
        with (out/'feature_initial_head_audit.csv').open('w',encoding='utf-8-sig',newline='') as handle:
            writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    assert not torch.cuda.is_initialized()
    write(out/'FEATURE_INITIAL_HEAD_AUDIT.json',dict(status='PASS',fixed_indices=[0,16,32,48,63],rows=rows,GT_deserialized=False,CUDA_initialized=False,
        interpretation='Float64 analytic initial-head diagnostic; shared random head is not channel-semantic alignment and does not establish quality, calibration, or causal benefit'))
    print('FEATURE_INITIAL_HEAD_AUDIT_PASS',len(rows),flush=True)

if __name__=='__main__':main()
