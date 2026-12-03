"""CPU-only independent scoring; GT never enters tracking or BA.

RPE is reported at both fixed input-RGB lags and associated-GT sample lags.
Only one trajectory-wide Sim3 is fitted. Raw RPE never uses that scale.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent.parent
if (HERE.parent/'gamecam_vo').is_dir():PROJECT=HERE.parent
sys.path.insert(0,str(PROJECT))
from gamecam_vo.evaluation import evaluate,load_trajectory
from gamecam_vo.geometry import invert_se3
from gamecam_vo.sync import match_timestamps

EXPECTED={'downtown1':1427,'downtown3':1438,'walking_xyz':858,'walking_halfsphere':1065,'bonn_crowd':928,'bonn_balloon':439,'sitting_static':705}


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')


def write_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)


def read_table(path):
    return np.loadtxt(path,comments='#',dtype=str,ndmin=2)


def quaternion_poses(rows):
    poses=np.repeat(np.eye(4)[None],len(rows),axis=0)
    poses[:,:3,3]=rows[:,1:4].astype(float)
    poses[:,:3,:3]=Rotation.from_quat(rows[:,4:8].astype(float)).as_matrix()
    return poses


def local_root(sequence):
    rows=json.loads((HERE/'LOCAL_DATA_TRANSFER_MANIFEST.json').read_text())[sequence]
    row=next(x for x in rows if '/' not in x['relative_path'])
    return Path(row['local_path']).parent


def reference(sequence):
    root=local_root(sequence)
    if sequence.startswith('downtown'):
        images=sorted((root/'images_anonymized').glob('*.jpg'))
        times=np.array([float(x.stem) for x in images])
        gtfile=root/('traj_gt_fastlivo.txt' if sequence=='downtown1' else 'traj_gt.txt')
        gt_times,gt=load_trajectory(gtfile)
        association,errors=match_timestamps(gt_times,times,0.1)
        valid=association>=0
        idx=association[valid]
        if not valid.all():raise RuntimeError('Downtown GT association fell below sealed admission')
        pairs=[{'rgb_index':int(k),'rgb_timestamp':float(times[k]),'gt_timestamp':float(gt_times[i]),'gt_index':i,'absolute_dt_s':float(errors[i]),'rgb_file':images[k].name} for i,k in enumerate(idx)]
        return {'times':times,'gt':gt[valid],'gt_rgb_indices':idx,'association':pairs,'gt_file':str(gtfile),'tolerance':0.1,'gt_total':len(gt_times),'gt_correction':'NONE','raw_gt_sha256':hashlib.sha256(gtfile.read_bytes()).hexdigest()}
    rgb=read_table(root/'rgb.txt');depth=read_table(root/'depth.txt')
    gtfile=root/('groundtruth.txt' if (root/'groundtruth.txt').exists() else 'pose.txt')
    raw=read_table(gtfile);rt=rgb[:,0].astype(float);dt=depth[:,0].astype(float);gtimes=raw[:,0].astype(float)
    chosen=[]
    for i,t in enumerate(rt):
        j=int(np.argmin(np.abs(dt-t)));k=int(np.argmin(np.abs(gtimes-t)))
        if abs(dt[j]-t)<0.08 and abs(gtimes[k]-t)<0.08:
            if not chosen or t-rt[chosen[-1][0]]>1/60:chosen.append((i,j,k))
    rawposes=quaternion_poses(raw)
    poses=[];pairs=[];first_inv=None
    tm=np.array([[1.0157,0.1828,-0.2389,0.0113],[0.0009,-0.8431,-0.6413,-0.0098],[-0.3009,0.6147,-0.8085,0.0111],[0,0,0,1.]])
    ros=np.array([[-1.,0,0,0],[0,0,1,0],[0,1,0,0],[0,0,0,1]])
    for index,(i,j,k) in enumerate(chosen):
        p=rawposes[k].copy()
        if sequence.startswith('bonn'):p=ros.T@p@ros@tm
        if first_inv is None:first_inv=np.linalg.inv(p);p=np.eye(4)
        else:p=first_inv@p
        # Match the official saved GT's conversion to a proper quaternion;
        # retain its original normalized translation without rounding here.
        p[:3,:3]=Rotation.from_matrix(p[:3,:3]).as_matrix()
        poses.append(p)
        pairs.append({'rgb_index':index,'raw_rgb_index':i,'rgb_timestamp':float(rt[i]),'gt_timestamp':float(gtimes[k]),'gt_index':k,'absolute_dt_s':float(abs(gtimes[k]-rt[i])),'depth_index':j,'depth_dt_s':float(abs(dt[j]-rt[i])),'rgb_file':rgb[i,1],'depth_file':depth[j,1]})
    return {'times':rt[[x[0] for x in chosen]],'gt':np.asarray(poses),'gt_rgb_indices':np.arange(len(chosen)),'association':pairs,'gt_file':str(gtfile),'tolerance':0.08,'gt_total':len(raw),'gt_correction':'OFFICIAL_BONN_T_ROS_Tm_THEN_FIRST_POSE_NORMALIZATION' if sequence.startswith('bonn') else 'OFFICIAL_FIRST_POSE_NORMALIZATION','raw_gt_sha256':hashlib.sha256(gtfile.read_bytes()).hexdigest()}


def raw_rpe(gt,pred,pairs):
    t=[];r=[]
    for a,b in pairs:
        err=invert_se3(invert_se3(gt[a])@gt[b])@(invert_se3(pred[a])@pred[b])
        t.append(np.linalg.norm(err[:3,3]));r.append(np.degrees(Rotation.from_matrix(err[:3,:3]).magnitude()))
    return {'pairs':len(t),'translation_rmse_m':float(np.sqrt(np.mean(np.square(t)))) if t else None,'rotation_rmse_deg':float(np.sqrt(np.mean(np.square(r)))) if r else None}


def score(attempt):
    directory=HERE/'received'/attempt
    record=json.loads((directory/'attempt.json').read_text())
    sequence=record['sequence'];scene=record['scene'];expected=EXPECTED[sequence]
    if record['status'] not in ('COMPLETE','COMPLETE_NEAR_LIMIT'):raise RuntimeError('Cannot score incomplete run')
    out=directory/'outputs'/scene
    indices,pred=load_trajectory(out/'traj/est_poses_full.txt')
    if len(pred)!=expected or not np.array_equal(indices,np.arange(expected)) or not np.isfinite(pred).all():raise RuntimeError('Incomplete/full trajectory index mismatch')
    ref=reference(sequence)
    if len(ref['times'])!=expected:raise RuntimeError('Actual official loader selection count differs')
    checks={'raw_estimated_pose_rows':len(pred),'input_frames':expected,'gt_raw_pose_records':ref['gt_total'],'gt_matched_pose_count':len(ref['gt']),'gt_timestamp_tolerance_s':ref['tolerance'],'gt_correction':ref['gt_correction'],'raw_gt_sha256':ref['raw_gt_sha256']}
    gtfile=out/'gt_poses.txt'
    if gtfile.exists():
        savedtimes,savedposes=load_trajectory(gtfile)
        if len(savedposes)!=expected or not np.allclose(savedtimes,ref['times'],atol=2e-6,rtol=0):raise RuntimeError('Official saved GT timestamp mismatch')
        maxdiff=float(np.max(np.abs(savedposes-ref['gt'])))
        checks['official_saved_gt_max_abs_difference']=maxdiff
        if maxdiff>5e-6:raise RuntimeError('Official GT reconstruction mismatch')
    else:
        saved=np.loadtxt(out/'timestamps.txt')
        if len(saved)!=expected or not np.allclose(saved,ref['times'],atol=2e-6,rtol=0):raise RuntimeError('RGB timestamps do not match admission')
    with np.load(out/'video.npz',allow_pickle=False) as v:
        kf_ids=v['timestamps'].astype(int)
        if len(kf_ids)!=len(v['poses']) or np.any(np.diff(kf_ids)<=0) or not np.isfinite(v['poses']).all():raise RuntimeError('Keyframe state invalid')
        checks['keyframes']=len(kf_ids)
    if record['group']=='geometry':
        arm=json.loads((directory/'ARM_CONTROL_RECEIPT.json').read_text())
        if arm['metric3d_inference'] or arm['fit3d_inference'] or arm['uba_weighting'] or arm['uncertainty_updates'] or arm['calls']['ba']==0:raise RuntimeError('Geometry control contract failed')
        checks['geometry_control_receipt']=arm
    matched_indices=ref['gt_rgb_indices'];gt=ref['gt'];matched=pred[matched_indices]
    ate,details=evaluate(np.arange(len(gt)),gt,np.arange(len(gt)),matched,tolerance=0,rpe_delta=1,scale_status='native_unscaled_output',unit='meter',inference_seconds=record['elapsed_seconds'],time_axis='frame_index')
    by_alignment={r['alignment']:r for r in ate}
    gt_length=float(np.linalg.norm(np.diff(gt[:,:3,3],axis=0),axis=1).sum())
    est_length=float(np.linalg.norm(np.diff(matched[:,:3,3],axis=0),axis=1).sum())
    result={'attempt_id':attempt,'sequence':sequence,'group':record['group'],'status':record['status'],'buffer':record['buffer'],'seed':43,'input_frames':expected,'completed_pose_frames':len(pred),'output_pose_coverage':len(pred)/expected,'gt_matched_pose_count':len(gt),'gt_evaluable_input_fraction':len(gt)/expected,'keyframes':len(kf_ids),'gpu_peak_used_mib':record['gpu_peak_used_mib'],'gpu_min_free_mib':record['gpu_min_free_mib'],'runtime_s':record['elapsed_seconds'],'se3_ate_rmse_m':by_alignment['SE3']['ATE_RMSE'],'se3_alignment_status':by_alignment['SE3']['status'],'sim3_ate_rmse_m':by_alignment['Sim3']['ATE_RMSE'],'sim3_alignment_status':by_alignment['Sim3']['status'],'alignment_scale':by_alignment['Sim3']['alignment_scale'],'raw_path_ratio':est_length/gt_length if gt_length>1e-12 else None,'gt_matched_path_length_m':gt_length,'estimated_matched_path_length_native':est_length,'path_ratio_support':'IDENTICAL_GT_MATCHED_RGB_INDICES','rpe_scale':'RAW_NO_SCALE_FIT','unit':'meter_for_GT_native_prediction_units_for_raw_estimate'}
    indexmap={int(rgb):j for j,rgb in enumerate(matched_indices)}
    for lag in (1,15):
        fixed=[(j,indexmap[int(rgb)+lag]) for j,rgb in enumerate(matched_indices) if int(rgb)+lag in indexmap]
        assoc=[(j,j+lag) for j in range(len(gt)-lag)]
        for key,pairs in (('input_rgb',fixed),('associated_gt',assoc)):
            vals=raw_rpe(gt,matched,pairs)
            for name,val in vals.items():result[f'raw_rpe{lag}_{key}_{name}']=val
    dest=HERE/'evaluation'/attempt
    write_json(dest/'summary.json',result)
    write_json(dest/'GT_RECONSTRUCTION_CHECKS.json',checks)
    write_json(dest/'alignment_details.json',details)
    write_csv(dest/'RGB_GT_ASSOCIATION.csv',ref['association'])
    np.savez_compressed(dest/'scoring_poses.npz',rgb_indices=matched_indices,gt=gt,predicted_raw=matched,predicted_all=pred,kf_indices=kf_ids)
    return result


def selfcheck():
    n=40;t=np.linspace(0,3,n);gt=np.repeat(np.eye(4)[None],n,axis=0)
    gt[:,:3,3]=np.column_stack((t,np.sin(t),0.2*np.cos(2*t)))
    gt[:,:3,:3]=Rotation.from_euler('z',t/3).as_matrix()
    rotation=Rotation.from_euler('xyz',[0.1,0.2,0.3]).as_matrix()
    pred=gt.copy();pred[:,:3,3]=2*(rotation@gt[:,:3,3].T).T+np.array([3,-2,1]);pred[:,:3,:3]=rotation@gt[:,:3,:3]
    rows,_=evaluate(np.arange(n),gt,np.arange(n),pred,tolerance=0,time_axis='frame_index')
    assert rows[0]['ATE_RMSE']>0.1 and rows[1]['ATE_RMSE']<1e-12
    assert abs(rows[1]['alignment_scale']-0.5)<1e-12
    raw=raw_rpe(gt,pred,[(i,i+1) for i in range(n-1)])
    assert raw['translation_rmse_m']>0.01 and raw['rotation_rmse_deg']<1e-10
    identity=raw_rpe(gt,gt,[(i,i+15) for i in range(n-15)])
    assert identity['translation_rmse_m']<1e-12 and identity['rotation_rmse_deg']<1e-10
    admissions=[]
    for sequence,expected in EXPECTED.items():
        ref=reference(sequence)
        assert len(ref['times'])==expected
        assert np.isfinite(ref['gt']).all() and np.all(np.diff(ref['times'])>0)
        assert len(np.unique(ref['gt_rgb_indices']))==len(ref['gt'])
        admissions.append({'sequence':sequence,'input_frames':len(ref['times']),'matched_gt':len(ref['gt']),'correction':ref['gt_correction'],'raw_gt_sha256':ref['raw_gt_sha256']})
    result={'analytic_Sim3_scale_recovery':True,'raw_RPE_not_scale_aligned':True,'identity_RPE_zero':True,'seven_loader_counts_verified':True,'admissions':admissions}
    write_json(HERE/'evaluation/CPU_SELFCHECK.json',result)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--attempt');p.add_argument('--selfcheck',action='store_true');a=p.parse_args()
    result=selfcheck() if a.selfcheck else score(a.attempt)
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
