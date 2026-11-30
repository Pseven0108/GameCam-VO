"""Independent NumPy/SciPy reconstruction; no candidate normal_math import."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from scipy.spatial.transform import Rotation
from dsine_utils import *
assert any((ROOT/f).exists() for f in ['SCHEDULE_COMPLETE.json','SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json'])
cfg=plan()['dsine'];rows=[];cache={}
for done in read(ROOT/'RUN_OUTCOMES.json'):
    if done['exit_code']:continue
    name=done['window'];folder=ROOT/'candidate/outputs'/run_id(name,43,done['arm'])
    def get(index):
        key=(name,int(index))
        if key not in cache:
            with np.load(ROOT/'candidate/cache'/name/f'{int(index):05d}.npz',allow_pickle=False) as z:cache[key]=(z['normal'].astype(np.float64),z['smooth'].copy())
        return cache[key]
    for f in sorted((folder/'gate_samples').glob('*.npz')):
        with np.load(f,allow_pickle=False) as z:
            ii,jj=z['ii'],z['jj'];times=z['timestamps'].astype(int);poses=z['poses_w2c'].astype(np.float64)
            assert times.max()<=int(z['input_index'])
            rots=Rotation.from_quat(poses[:,3:]).as_matrix();relative=rots[jj]@rots[ii].transpose(0,2,1)
            target=z['target'].astype(np.float64);x,y=target[:,0]*8,target[:,1]*8
            valid=(x>=0)&(x<=639)&(y>=0)&(y<=359)&np.isfinite(x)&np.isfinite(y)
            x=np.clip(x,0,639);y=np.clip(y,0,359);x0=x.astype(int);y0=y.astype(int);x1=np.minimum(x0+1,639);y1=np.minimum(y0+1,359)
            dx=(x-x0)[...,None];dy=(y-y0)[...,None]
            source=np.stack([get(t)[0][::8,::8] for t in times[ii]])
            source_good=np.stack([get(t)[1][::8,::8] for t in times[ii]])
            nt=np.empty_like(source);target_good=np.empty(source_good.shape,dtype=bool)
            for e,t in enumerate(times[jj]):
                normal,smooth=get(t)
                nt[e]=(1-dy[e])*((1-dx[e])*normal[y0[e],x0[e]]+dx[e]*normal[y0[e],x1[e]])+dy[e]*((1-dx[e])*normal[y1[e],x0[e]]+dx[e]*normal[y1[e],x1[e]])
                target_good[e]=smooth[y0[e],x0[e]]&smooth[y0[e],x1[e]]&smooth[y1[e],x0[e]]&smooth[y1[e],x1[e]]
            lengths=np.linalg.norm(nt,axis=-1);nt/=np.maximum(lengths,1e-6)[...,None]
            dot=(np.einsum('eab,ehwb->ehwa',relative,source)*nt).sum(-1)
            angle=np.degrees(np.arccos(np.clip(dot,-1,1)))
            # Reconstruct the frozen native Z test independently from disparities.
            yy,xx=np.mgrid[:45,:80];fx,fy,cx,cy=z['K'].astype(np.float64)
            rays=np.stack([(xx-cx)/fx,(yy-cy)/fy,np.ones_like(xx)],-1)
            trans=poses[jj,:3]-np.einsum('eab,eb->ea',relative,poses[ii,:3])
            self_edge=ii==jj;relative[self_edge]=np.eye(3);trans[self_edge]=np.array([-.1,0,0])
            points=np.einsum('eab,hwb->eahw',relative,rays)+z['disps'][ii,None].astype(np.float64)*trans[:,:,None,None]
            zvalid=points[:,2]>=.25;assert np.array_equal(zvalid,z['Z_valid'])
            eligible=valid&source_good&target_good&(lengths>1e-6)&(~self_edge)[:,None,None]&zvalid
            assert np.array_equal(eligible,z['normal_eligible'])
            a=np.where(eligible,1-.5*np.clip((angle-10)/20,0,1),1)
            angle_error=float(np.max(np.abs(angle[eligible]-z['angle'][eligible]))) if eligible.any() else 0
            factor_error=float(np.max(np.abs(a-z['spatial_factor'])))
            assert angle_error<.05,('angle',str(f),angle_error)
            assert np.allclose(a,z['spatial_factor'],rtol=1e-3,atol=1e-4),('factor',str(f),factor_error)
            uba=np.clip(1/np.maximum(45*z['source_U'].astype(np.float64)-35,.1),0,1)
            mass=z['original_weight'].astype(np.float64)*uba[:,None]*zvalid[:,None]
            assert np.allclose(mass,z['mass'],rtol=2e-5,atol=1e-7)
            max_relative=0
            for src in np.unique(ii):
                e=ii==src;want=float((z['mass'][e]*z['spatial_factor'][e,None]).sum());got=float((z['mass'][e]*z['uniform_factor'][e,None]).sum())
                relative_error=abs(want-got)/max(want,1.);assert relative_error<=2e-6
                max_relative=max(max_relative,relative_error);assert np.unique(z['uniform_factor'][e]).size==1
            expected=z['spatial_factor'] if done['arm']=='NORMAL_U' else z['uniform_factor'] if done['arm']=='UNIFORM_U' else np.ones_like(a)
            assert np.array_equal(expected,z['applied_factor'])
            rows.append(dict(window=name,arm=done['arm'],snapshot=f.relative_to(ROOT).as_posix(),angle_max_error_degrees=angle_error,
                factor_max_error=factor_error,uniform_mass_max_relative_error=max_relative,causal_timestamps_pass=True))
    cache.clear()
for r in read(ROOT/'NORMAL_CACHE_LOCK.json')['files']:assert sha(ROOT/r['path'])==r['sha256']
write(ROOT/'results/scoring/SNAPSHOT_AUDIT.json',dict(status='PASS',snapshots=len(rows),rows=rows,GT_read=False,
    method='Independent NumPy float64/SciPy sampling, rotations, native Z, UBA, and mass; no candidate normal code import',
    angle_atol_degrees=.05,factor_atol=1e-4,factor_rtol=1e-3,UBA_mass_rtol=2e-5,mass_relative_tolerance=2e-6,all_normal_cache_hashes_unchanged=True))
print('INDEPENDENT_NORMAL_SNAPSHOT_AUDIT_PASS',len(rows),flush=True)
