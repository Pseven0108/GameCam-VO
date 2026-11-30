"""Independently reconstruct saved entry geometry and information scaling."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from scipy.spatial.transform import Rotation
from dcs_utils import *
from test_cpu import numpy_projection
assert any((ROOT/f).exists() for f in ['SCHEDULE_COMPLETE.json','SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json'])
records=[]
for done in read(ROOT/'RUN_OUTCOMES.json'):
    if done['exit_code'] or done['arm'] not in ['DCS_U','UNIFORM_U']:continue
    folder=ROOT/'candidate/outputs'/run_id(done['window'],done['seed'],done['arm'])
    for f in sorted((folder/'gate_samples').glob('*.npz')):
        with np.load(f,allow_pickle=False) as z:
            poses=z['poses_w2c'].astype(np.float64);mats=np.tile(np.eye(4),(len(poses),1,1));mats[:,:3,:3]=Rotation.from_quat(poses[:,3:]).as_matrix();mats[:,:3,3]=poses[:,:3]
            coords,valid=numpy_projection(mats,z['disps'].astype(np.float64),z['K'].astype(np.float64),z['ii'],z['jj'])
            assert np.array_equal(valid,z['Z_valid']),'Independent native validity mismatch'
            geometry_error=float(np.max(np.abs(coords-z['coords'])))
            assert np.allclose(coords,z['coords'],rtol=2e-5,atol=5e-4),'Independent projection mismatch'
            q=np.sum((z['target'].astype(np.float64)-coords)**2,axis=1)
            factor=np.where(valid,np.maximum(.1,np.minimum(1.,2/(1+q))**2),1.)
            factor_error=float(np.max(np.abs(factor-z['spatial_factor'])))
            assert np.allclose(factor,z['spatial_factor'],rtol=1e-3,atol=1e-4),'Independent DCS factor mismatch'
            uba=np.clip(1/np.maximum(45*z['source_U'].astype(np.float64)-35,.1),0,1)
            mass=z['original_weight'].astype(np.float64)*uba[:,None]*valid[:,None]
            assert np.allclose(mass,z['mass'],rtol=2e-6,atol=1e-7),'Native U applied incorrectly'
            assert np.array_equal(mass.sum(1)>0,z['positive_mass'])
            max_relative=0.
            for source in np.unique(z['ii']):
                edges=z['ii']==source;want=(z['mass'][edges]*z['spatial_factor'][edges,None]).sum();got=(z['mass'][edges]*z['uniform_factor'][edges,None]).sum()
                error=abs(float(got-want));assert error<=2e-6*max(float(want),1.)
                max_relative=max(max_relative,error/max(float(want),1.))
                assert np.unique(z['uniform_factor'][edges]).size==1
            expected=z['spatial_factor'] if done['arm']=='DCS_U' else z['uniform_factor']
            assert np.array_equal(expected,z['applied_factor'])
            assert z['applied_factor'].min()>=.1-1e-7 and z['applied_factor'].max()<=1+1e-7
            records.append(dict(window=done['window'],seed=done['seed'],arm=done['arm'],file=f.relative_to(ROOT).as_posix(),
                max_projection_error=geometry_error,max_factor_error=factor_error,max_relative_mass_error=max_relative))
write(ROOT/'results/scoring/SNAPSHOT_AUDIT.json',dict(status='PASS',snapshots=len(records),rows=records,
    independent_geometry='NumPy float64 and SciPy quaternions, not candidate torch projection',coordinate_atol=5e-4,coordinate_rtol=2e-5,
    factor_atol=1e-4,factor_rtol=1e-3,mass_relative_tolerance=2e-6,GT_read=False,remote_connections=0))
print('INDEPENDENT_SNAPSHOT_AUDIT_PASS',len(records))
