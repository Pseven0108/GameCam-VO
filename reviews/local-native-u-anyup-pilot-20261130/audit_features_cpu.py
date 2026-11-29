"""Descriptive feature/initial-head audit at fixed frames, no GT or CUDA.

This is not an additional trajectory condition or a pixel-error calibration.
The same frozen initial affine head is applied to the two feature grids.
"""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
os.environ['OMP_NUM_THREADS']='4'
import csv
import pathlib
import sys
import numpy as np
import torch
from anyup_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from feature_restore import native_grid


def main():
    assert read(ROOT/'SCHEDULE_COMPLETE.json')['completed']==24
    verify_lock(execution=True)
    torch.set_num_threads(4)
    rows=[]
    for w in plan()['windows']:
        for index in [0,16,32,48,63]:
            cache=path(w['cache'])
            with np.load(cache/'features'/f'{index:05d}.npz',allow_pickle=False) as z:
                coarse=torch.from_numpy(z['feature'].copy())
            base=native_grid(coarse).contiguous().numpy().astype(np.float64)
            with np.load(ROOT/'feature_cache'/w['window']/f'{index:05d}.npz',allow_pickle=False) as z:
                candidate=z['grid'].astype(np.float64)
            difference=np.linalg.norm(candidate-base,axis=0)
            norm=np.linalg.norm(base,axis=0)
            cosine=np.sum(base*candidate,axis=0)/np.maximum(norm*np.linalg.norm(candidate,axis=0),1e-12)
            assert np.any(difference>1e-5),'No reconstructed feature change'
            for seed in plan()['seeds']:
                folder=ROOT/'candidate/outputs'/run_id(w['window'],seed,'BASE_U')
                affine=np.load(folder/'initial_affine.npy',allow_pickle=False).astype(np.float64)
                y0=np.einsum('chw,c->hw',base,affine[:-1])+affine[-1]
                y1=np.einsum('chw,c->hw',candidate,affine[:-1])+affine[-1]
                u0=np.logaddexp(np.log(1.1),y0);u1=np.logaddexp(np.log(1.1),y1)
                weight0=np.clip(1/np.maximum(45*u0-35,.1),0,1)
                weight1=np.clip(1/np.maximum(45*u1-35,.1),0,1)
                delta=u1-u0
                rows.append(dict(environment=w['environment'],window=w['window'],index=index,seed=seed,
                    feature_mean_relative_L2=float(np.mean(difference/np.maximum(norm,1e-12))),feature_mean_cosine=float(cosine.mean()),
                    fixed_head_U_BASE_mean=float(u0.mean()),fixed_head_U_ANYUP_mean=float(u1.mean()),
                    fixed_head_U_delta_mean=float(delta.mean()),fixed_head_U_delta_spatial_std=float(delta.std()),
                    fixed_head_UBA_BASE_mean=float(weight0.mean()),fixed_head_UBA_ANYUP_mean=float(weight1.mean())))
    out=ROOT/'results/scoring'
    with (out/'feature_initial_head_audit.csv').open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    assert not torch.cuda.is_initialized()
    write(out/'FEATURE_RECONSTRUCTION_AUDIT.json',dict(status='PASS',fixed_frame_indices=[0,16,32,48,63],unique_feature_pairs=20,
          initial_heads_per_pair=3,rows=rows,all_sampled_feature_pairs_nonidentity=True,GT_deserialized=False,CUDA_initialized=False,
          interpretation='Offline float64 analytic initialization; descriptive, not evolving native U, error calibration, or causal benefit attribution'))
    print('FEATURE_RECONSTRUCTION_NONIDENTITY_AUDIT_PASS',20,flush=True)


if __name__=='__main__':main()
