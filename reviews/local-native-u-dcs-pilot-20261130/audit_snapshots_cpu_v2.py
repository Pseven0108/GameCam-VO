"""Supplemental precision-aware audit; preserve the original strict failure."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from scipy.spatial.transform import Rotation
from dcs_utils import *
from test_cpu import numpy_projection
diagnosis=read(ROOT/'results/scoring/SNAPSHOT_ARITHMETIC_DIAGNOSIS.json')
assert diagnosis['all_geometry_checks_pass'] and diagnosis['all_analytic_bounds_pass']
assert diagnosis['original_factor_failures']==8
records=[]
for done in read(ROOT/'RUN_OUTCOMES.json'):
    if done['exit_code']!=0 or done['arm'] not in ['DCS_U','UNIFORM_U']:continue
    folder=ROOT/'candidate/outputs'/run_id(done['window'],done['seed'],done['arm'])
    for f in sorted((folder/'gate_samples').glob('*.npz')):
        with np.load(f,allow_pickle=False) as z:
            poses=z['poses_w2c'].astype(np.float64);mats=np.tile(np.eye(4),(len(poses),1,1));mats[:,:3,:3]=Rotation.from_quat(poses[:,3:]).as_matrix();mats[:,:3,3]=poses[:,:3]
            coords,valid=numpy_projection(mats,z['disps'].astype(np.float64),z['K'].astype(np.float64),z['ii'],z['jj'])
            assert np.array_equal(valid,z['Z_valid'])
            assert np.allclose(coords,z['coords'],rtol=2e-5,atol=5e-4),'Original coordinate admission remains required'
            target=z['target'].astype(np.float64);stored=z['coords'].astype(np.float64);actual=z['spatial_factor'].astype(np.float64)
            def factor(c):return np.where(valid,np.maximum(.1,np.minimum(1.,2/(1+np.sum((target-c)**2,axis=1)))**2),1.)
            saved=factor(stored);independent=factor(coords)
            formula_error=float(np.abs(saved-actual).max());assert formula_error<=1e-6
            geometry_distance=np.linalg.norm(coords-stored,axis=1)
            bound=2*geometry_distance+2e-6
            assert (np.abs(independent-actual)<=bound).all(),'Independent projection/formula propagation exceeds analytical bound'
            uba=np.clip(1/np.maximum(45*z['source_U'].astype(np.float64)-35,.1),0,1)
            mass=z['original_weight'].astype(np.float64)*uba[:,None]*valid[:,None]
            assert np.allclose(mass,z['mass'],rtol=2e-6,atol=1e-7)
            assert np.array_equal(mass.sum(1)>0,z['positive_mass'])
            max_mass_error=0.
            for source in np.unique(z['ii']):
                edges=z['ii']==source;desired=(z['mass'][edges]*z['spatial_factor'][edges,None]).sum();got=(z['mass'][edges]*z['uniform_factor'][edges,None]).sum()
                error=abs(float(got-desired));assert error<=2e-6*max(float(desired),1.)
                assert np.unique(z['uniform_factor'][edges]).size==1
                max_mass_error=max(max_mass_error,error/max(float(desired),1.))
            assert np.array_equal(z['applied_factor'],z['spatial_factor'] if done['arm']=='DCS_U' else z['uniform_factor'])
            assert z['applied_factor'].min()>=.1-1e-7 and z['applied_factor'].max()<=1+1e-7
            records.append(dict(window=done['window'],seed=done['seed'],arm=done['arm'],file=f.relative_to(ROOT).as_posix(),
                max_projection_error=float(np.abs(coords-stored).max()),max_formula_replay_error=formula_error,
                original_independent_factor_check_pass=bool(np.allclose(independent,actual,rtol=1e-3,atol=1e-4)),
                analytic_propagation_check_pass=True,max_relative_mass_error=max_mass_error))
write(ROOT/'results/scoring/SNAPSHOT_AUDIT_SUPPLEMENT.json',dict(status='PASS_WITH_RECORDED_PRECISION_LIMIT',snapshots=len(records),
    original_audit_status='FAIL: factor check exceeded its original fixed tolerance in8/43 snapshots. Original script/log/lock preserved; not relabeled as passing.',
    original_geometry_checks_all_pass=True,formula_saved_coordinate_tolerance=1e-6,
    max_saved_coordinate_formula_error=max(r['max_formula_replay_error'] for r in records),
    max_independent_projection_error=max(r['max_projection_error'] for r in records),
    original_independent_factor_check_failures=sum(not r['original_independent_factor_check_pass'] for r in records),
    analytic_propagation='The clipped DCS factor a(t) is globally2-Lipschitz in residual norm t. Bound is2*||coordinate_difference||+2e-6 for arithmetic; all snapshots pass. This is an additional diagnostic check, not a predeclared scientific gate.',
    mass_relative_tolerance=2e-6,inference_changed=False,trajectory_or_scores_changed=False,GT_read=False,rows=records))
print('SUPPLEMENTAL_AUDIT_43_SNAPSHOTS_FORMULA_MASS_AND_ANALYTIC_PROPAGATION_PASS_ORIGINAL8_FAILURES_PRESERVED',flush=True)
