"""Independent CPU GT scoring, admitted only after scale-output sealing.

No GT-dependent parameter or scale estimation is allowed in part2_scale.py.
Online emissions and final full trajectories have different support and stages.
"""
import argparse,hashlib,json,sys
from pathlib import Path
import numpy as np
from input_adapter import HERE,OLD,NATIVE,sha

sys.path.insert(0,str(HERE.parent.parent))
from gamecam_vo.evaluation import evaluate
from evaluate_canary import reference,raw_rpe,write_csv,write_json

def verify_seal(directory):
 seal=json.loads((directory/'SCALE_OUTPUTS_SEAL.json').read_text())
 if seal['status']!='SEALED_PRE_GT' or seal['GT_read'] or seal['BA_feedback']:raise RuntimeError('Invalid prediction seal')
 for row in seal['files']:
  p=directory/row['path']
  if p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise RuntimeError('Sealed prediction changed '+str(p))
 return seal

def metric(sequence,method,stage,ts,poses,ref):
 ts=np.asarray(ts,int);poses=np.asarray(poses,float)
 if len(ts)!=len(poses) or np.any(np.diff(ts)<=0) or not np.isfinite(poses).all():raise ValueError('Invalid predicted poses')
 lookup={int(t):i for i,t in enumerate(ts)}
 selected=[(j,lookup[int(t)]) for j,t in enumerate(ref['gt_rgb_indices']) if int(t) in lookup]
 if len(selected)<3:raise RuntimeError('Insufficient exact GT matches')
 gi,pi=np.asarray(selected,int).T;gt=ref['gt'][gi];pred=poses[pi];ids=np.asarray(ref['gt_rgb_indices'])[gi]
 rows,details=evaluate(np.arange(len(gt)),gt,np.arange(len(gt)),pred,tolerance=0,time_axis='frame_index',scale_status='external_depth_scaled' if 'SCALE' in method or 'CLEAN' in method else 'native_unscaled_output',unit='meter')
 align={r['alignment']:r for r in rows}
 gl=float(np.linalg.norm(np.diff(gt[:,:3,3],axis=0),axis=1).sum());pl=float(np.linalg.norm(np.diff(pred[:,:3,3],axis=0),axis=1).sum())
 result=dict(sequence=sequence,method=method,stage=stage,input_frames=len(ref['times']),predicted_pose_rows=len(ts),pose_coverage=len(ts)/len(ref['times']),gt_matched_pose_count=len(gt),se3_ate_rmse_m=align['SE3']['ATE_RMSE'],sim3_ate_rmse_m=align['Sim3']['ATE_RMSE'],alignment_scale=align['Sim3']['alignment_scale'],raw_path_ratio=pl/gl if gl>1e-12 else None,gt_matched_path_length_m=gl,estimated_matched_path_length=pl,gt_pose_sha256=ref['raw_gt_sha256'],rpe_scale='RAW_NO_INTERVAL_SCALE_FIT',rpe_orientation_caveat='CAMERA_GT_LOCAL_BASIS_NOT_INDEPENDENTLY_ESTABLISHED' if sequence.startswith('downtown') else 'NONE_ADDITIONAL_TO_PRIOR_CANARY')
 indexmap={int(t):i for i,t in enumerate(ids)}
 for lag in (1,15):
  pairs=[(j,indexmap[int(t)+lag]) for j,t in enumerate(ids) if int(t)+lag in indexmap]
  for tag,pair in (('input_rgb',pairs),('associated_gt',[(j,j+lag) for j in range(len(gt)-lag)])):
   for key,value in raw_rpe(gt,pred,pair).items():result[f'raw_rpe{lag}_{tag}_{key}']=value
 return result,details

def score_directory(directory,sequence):
 seal=verify_seal(directory)
 # This is the first GT pose read in the scale evaluation process.
 ref=reference(sequence);rows=[];details={}
 for path in sorted(directory.glob('*.npz')):
  stage='ONLINE_FIRST_EMISSION_KEYFRAMES' if path.stem.endswith('_online') else 'FINAL_FULL_TRAJECTORY'
  with np.load(path,allow_pickle=False) as z:ts=z['timestamps'];poses=z['c2w']
  row,detail=metric(sequence,path.stem,stage,ts,poses,ref)
  row['prediction_sha256']=sha(path);row['prediction_seal_sha256']=sha(directory/'SCALE_OUTPUTS_SEAL.json')
  rows.append(row);details[path.stem]=detail
 # A single positive terminal multiplier must preserve Sim3 shape and rotation.
 for arm in ('native','e1'):
  base=next((x for x in rows if x['method']==arm+'_RAW_final'),None)
  if base is None:continue
  for row in rows:
   if row['method'].startswith(arm+'_') and row['stage']=='FINAL_FULL_TRAJECTORY':
    if not np.isclose(row['sim3_ate_rmse_m'],base['sim3_ate_rmse_m'],atol=2e-8,rtol=2e-8):raise RuntimeError('Uniform-scale Sim3 shape invariant failed')
    for lag in (1,15):
     field=f'raw_rpe{lag}_input_rgb_rotation_rmse_deg'
     if base[field] is not None and not np.isclose(row[field],base[field],atol=1e-8,rtol=1e-8):raise RuntimeError('Uniform-scale rotation invariant failed')
 return rows,details

def main():
 p=argparse.ArgumentParser();p.add_argument('--sequence',choices=list(NATIVE));p.add_argument('--native-only',action='store_true');a=p.parse_args()
 scores=HERE/'part2_scores';scores.mkdir(exist_ok=True)
 for seq in ([a.sequence] if a.sequence else NATIVE):
  source=HERE/('part2_native' if a.native_only else 'part2_scale')/seq
  if not (source/'SCALE_OUTPUTS_SEAL.json').exists():continue
  rows,details=score_directory(source,seq)
  prefix=('native_only_' if a.native_only else '')+seq
  write_json(scores/(prefix+'_metrics.json'),rows)
  write_json(scores/(prefix+'_alignment_details.json'),details)
  write_csv(scores/(prefix+'_metrics.csv'),rows)
  print(json.dumps(dict(sequence=seq,rows=len(rows),scores=[{k:x[k] for k in ('method','stage','se3_ate_rmse_m','sim3_ate_rmse_m','alignment_scale','raw_path_ratio')} for x in rows])),flush=True)
 allrows=[]
 for path in sorted(scores.glob('*_metrics.json')):
  if path.name.startswith('native_only_') and (scores/(path.name.removeprefix('native_only_'))).exists():continue
  allrows.extend(json.loads(path.read_text()))
 if allrows:write_csv(scores/'SCALE_VARIANT_METRICS.csv',allrows)

if __name__=='__main__':main()
