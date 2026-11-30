"""Explain audit discrepancies without changing inference, scores or tolerances."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from scipy.spatial.transform import Rotation
from dcs_utils import *
from test_cpu import numpy_projection
rows=[]
for folder in sorted((ROOT/'candidate/outputs').iterdir()):
    if not (folder/'COMPLETE.json').exists():continue
    for file in sorted((folder/'gate_samples').glob('*.npz')):
        with np.load(file,allow_pickle=False) as z:
            poses=z['poses_w2c'].astype(np.float64);mats=np.tile(np.eye(4),(len(poses),1,1));mats[:,:3,:3]=Rotation.from_quat(poses[:,3:]).as_matrix();mats[:,:3,3]=poses[:,:3]
            coords,valid=numpy_projection(mats,z['disps'].astype(np.float64),z['K'].astype(np.float64),z['ii'],z['jj'])
            saved_coords=z['coords'].astype(np.float64);target=z['target'].astype(np.float64)
            def field(c):
                q=np.sum((target-c)**2,axis=1)
                return np.where(valid,np.maximum(.1,np.minimum(1.,2/(1+q))**2),1.)
            independent=field(coords);saved_replay=field(saved_coords);actual=z['spatial_factor'].astype(np.float64)
            error=np.abs(independent-actual);coordinate_distance=np.linalg.norm(coords-saved_coords,axis=1)
            saved_error=float(np.max(np.abs(saved_replay-actual)))
            bound=2*coordinate_distance+2e-6
            rows.append(dict(file=file.relative_to(ROOT).as_posix(),coordinate_max_abs_error=float(np.max(np.abs(coords-saved_coords))),
                independent_factor_max_error=float(error.max()),saved_coordinate_factor_max_error=saved_error,
                original_coordinate_check=bool(np.allclose(coords,saved_coords,rtol=2e-5,atol=5e-4)),
                original_factor_check=bool(np.allclose(independent,actual,rtol=1e-3,atol=1e-4)),
                validity_exact=bool(np.array_equal(valid,z['Z_valid'])),
                all_factor_error_within_analytic_geometry_bound=bool((error<=bound).all()),
                max_factor_error_over_analytic_bound=float(np.max(error/bound))))
result=dict(status='DIAGNOSIS',snapshots=len(rows),original_factor_failures=sum(not r['original_factor_check'] for r in rows),
    max_saved_coordinate_factor_error=max(r['saved_coordinate_factor_max_error'] for r in rows),
    all_geometry_checks_pass=all(r['original_coordinate_check'] and r['validity_exact'] for r in rows),
    all_analytic_bounds_pass=all(r['all_factor_error_within_analytic_geometry_bound'] for r in rows),
    analytic_fact='For residual norm t, a(t)=max(0.1,min(1,2/(1+t^2))^2) is globally2-Lipschitz; thus coordinate error delta implies factor error<=2*||delta||, plus2e-6 arithmetic allowance. This does not alter original audit tolerance or candidate settings.',
    rows=rows,GT_read=False,inference_changed=False,scores_changed=False)
write(ROOT/'results/scoring/SNAPSHOT_ARITHMETIC_DIAGNOSIS.json',result)
print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2),flush=True)
