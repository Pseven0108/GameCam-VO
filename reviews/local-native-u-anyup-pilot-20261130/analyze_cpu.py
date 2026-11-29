"""Frozen post-run scoring, window-equal comparison, and descriptive U audit.

Never imported by GPU execution; ground truth is opened only after the finite
schedule has completed. No measured score can change the run schedule.
"""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
os.environ['OMP_NUM_THREADS']='4'
import csv
import datetime
import importlib.util
import json
import pathlib
import sys
from collections import Counter
import numpy as np
from scipy.spatial.transform import Rotation
from anyup_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from evaluation import evaluate,fit_alignment,rpe


def table(filename,rows):
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with pathlib.Path(filename).open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=fields)
        writer.writeheader();writer.writerows(rows)


def state_audit(folder):
    complete=read(folder/'COMPLETE.json')
    assert complete['frames']==64 and complete['status']=='COMPLETE'
    assert complete['trajectory_sha256']==sha(folder/'trajectory.npz')
    calls=[json.loads(s) for s in (folder/'BA_CALLS.jsonl').read_text().splitlines()]
    assert [c['call'] for c in calls]==list(range(1,len(calls)+1))
    assert all(not c['native_arguments_changed'] and c['gamma_depth']==.01 for c in calls)
    assert not any(c['bidirectional_UBA'] for c in calls)
    phases=dict(Counter(c['stage'] for c in calls))
    assert phases['FINAL_GLOBAL_BA']==19
    assert not any(c['update_uncertainty'] for c in calls if c['stage']=='FINAL_GLOBAL_BA')
    with np.load(folder/'frontend_state.npz',allow_pickle=False) as first,np.load(folder/'keyframe_state.npz',allow_pickle=False) as last:
        assert np.array_equal(first['U'],last['U'])
        u=last['U'].astype(np.float64)
        assert np.isfinite(u).all() and np.isfinite(last['poses_w2c']).all() and np.isfinite(last['disps']).all()
        assert float(last['disps'].min())>0
        weight=np.clip(1/np.maximum(45*u-35,.1),0,1)
        rows=dict(U_min=float(u.min()),U_mean=float(u.mean()),U_median=float(np.median(u)),U_max=float(u.max()),
                  UBA_mean=float(weight.mean()),UBA_attenuated_fraction=float((weight<1).mean()),
                  UBA_below_half_fraction=float((weight<.5).mean()),affine_l2=float(np.linalg.norm(last['affine'])),
                  U_spatial_total_variation=float(np.abs(np.diff(u,axis=1)).mean()+np.abs(np.diff(u,axis=2)).mean()),
                  final_BA_U_exactly_unchanged=True,native_BA_calls=len(calls),phase_counts=phases)
    if complete['arm']=='ANYUP_U':
        assignments=read(folder/'FEATURE_ASSIGNMENTS.json')
        assert assignments['assignments']>0
        rows['feature_assignment_count']=assignments['assignments']
    else:
        assert not (folder/'FEATURE_ASSIGNMENTS.json').exists()
        rows['feature_assignment_count']=0
    return complete,rows


def main():
    assert read(ROOT/'SCHEDULE_COMPLETE.json')['completed']==24
    assert not (ROOT/'SCHEDULE_STOPPED.json').exists()
    verify_lock(execution=True)
    out=ROOT/'results/scoring';out.mkdir(exist_ok=False)
    scorer=path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py')
    files=[pathlib.Path(__file__),ROOT/'candidate/src/evaluation.py',scorer]
    write(ROOT/'SCORING_CODE_LOCK.json',dict(files=[dict(path=str(p),sha256=sha(p)) for p in files]))
    sys.path.insert(0,str(scorer.parent))
    spec=importlib.util.spec_from_file_location('anyup_frozen_reference',scorer)
    reference=importlib.util.module_from_spec(spec);spec.loader.exec_module(reference)
    start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    write(out/'OFFLINE_SCORING_START.json',dict(utc=start,schedule_sha256=sha(ROOT/'SCHEDULE_COMPLETE.json'),
          GT_first_deserialized_after_all_24_GPU_runs=True,remote_connections=0))
    scores=[];diagnostics=[];intervals=[];checks=[];paired=[];window_summary=[]
    p=plan()
    for w in p['windows']:
        gtpath=path(w['data'])/'offline_gt.npz'
        with np.load(gtpath,allow_pickle=False) as truth:
            ids=truth['rgb_ids'].copy();gt=truth['gt_c2w'].astype(np.float64)
        assert np.array_equal(ids,np.arange(w['rgb_start'],w['rgb_start']+64))
        for seed in p['seeds']:
            pair=[]
            for arm in p['arms']:
                folder=ROOT/'candidate/outputs'/run_id(w['window'],seed,arm)
                complete,diag=state_audit(folder)
                with np.load(folder/'trajectory.npz',allow_pickle=False) as result:
                    assert np.array_equal(result['rgb_ids'],ids)
                    pred=result['c2w'].astype(np.float64)
                metrics,arrays=evaluate(pred,gt,ids)
                q,t,s,rank=fit_alignment(pred[:,:3,3],gt[:,:3,3],True)
                for offset in [1,15,60]:
                    values=rpe(arrays['aligned_positions'],q@pred[:,:3,:3],gt[:,:3,3],gt[:,:3,:3],ids,offset)
                    metrics.update({f'rpe{offset}_'+k:v for k,v in values.items()})
                    intervals.append(dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm,offset_rgb=offset,**values))
                xyzw=np.column_stack([pred[:,:3,3],Rotation.from_matrix(pred[:,:3,:3]).as_quat()])
                ref,_=reference.pose_metrics(xyzw,gt,ids,1)
                differences={a:abs(metrics[a]-ref[b]) for a,b in [('ate_sim3_rmse','ate_sim3_rmse'),('ate_se3_rmse','ate_se3_rmse'),('global_sim3_scale','scale_est_to_gt')]}
                assert all(v<1e-9 for v in differences.values()),differences
                for off in [1,15,60]:
                    other=reference.rpe(arrays['aligned_positions'],q@pred[:,:3,:3],gt[:,:3,3],gt[:,:3,:3],ids,off)
                    for k in ['translation_rmse','rotation_rmse_deg']:
                        assert abs(metrics[f'rpe{off}_{k}']-other[k])<1e-9
                checks.append(dict(window=w['window'],seed=seed,arm=arm,status='PASS',max_primary_absolute_difference=max(differences.values())))
                row=dict(environment=w['environment'],window=w['window'],seed=seed,arm=arm,frames=64,keyframes=complete['keyframes'],
                         tracking_seconds=complete['seconds'],peak_allocated_MiB=complete['peak_allocated_bytes']/1024**2,
                         peak_reserved_MiB=complete['peak_reserved_bytes']/1024**2,**metrics)
                scores.append(row);pair.append(row)
                diagnostics.append(dict(environment=w['environment'],window=w['window'],seed=seed,arm=arm,**diag))
                np.savez_compressed(out/(run_id(w['window'],seed,arm)+'_errors.npz'),rgb_ids=ids,
                                    aligned_positions=arrays['aligned_positions'],position_errors=arrays['position_errors'])
            a,b=pair
            aa=ROOT/'candidate/outputs'/run_id(w['window'],seed,'BASE_U')/'initial_affine.npy'
            bb=ROOT/'candidate/outputs'/run_id(w['window'],seed,'ANYUP_U')/'initial_affine.npy'
            assert np.array_equal(np.load(aa,allow_pickle=False),np.load(bb,allow_pickle=False)), 'Paired affine initializations differ'
            paired.append(dict(environment=w['environment'],window=w['window'],seed=seed,
                base_ATE=a['ate_sim3_rmse'],anyup_ATE=b['ate_sim3_rmse'],ATE_absolute_change=b['ate_sim3_rmse']-a['ate_sim3_rmse'],
                ATE_change_percent=100*(b['ate_sim3_rmse']/a['ate_sim3_rmse']-1),
                base_RPE15T=a['rpe15_translation_rmse'],anyup_RPE15T=b['rpe15_translation_rmse'],
                RPE15T_change_percent=100*(b['rpe15_translation_rmse']/a['rpe15_translation_rmse']-1),
                base_RPE15R=a['rpe15_rotation_rmse_deg'],anyup_RPE15R=b['rpe15_rotation_rmse_deg'],
                RPE15R_change_percent=100*(b['rpe15_rotation_rmse_deg']/a['rpe15_rotation_rmse_deg']-1),
                base_raw_path_ratio=a['raw_path_ratio'],anyup_raw_path_ratio=b['raw_path_ratio']))
        pairs=[r for r in paired if r['window']==w['window']]
        window_summary.append(dict(environment=w['environment'],window=w['window'],seeds=3,
            base_ATE_mean=float(np.mean([r['base_ATE'] for r in pairs])),anyup_ATE_mean=float(np.mean([r['anyup_ATE'] for r in pairs])),
            ATE_mean_paired_change_percent=float(np.mean([r['ATE_change_percent'] for r in pairs])),
            ATE_absolute_mean_change=float(np.mean([r['ATE_absolute_change'] for r in pairs])),
            ATE_improved_seeds=sum(r['ATE_change_percent']<0 for r in pairs),
            RPE15T_mean_paired_change_percent=float(np.mean([r['RPE15T_change_percent'] for r in pairs])),
            RPE15R_mean_paired_change_percent=float(np.mean([r['RPE15R_change_percent'] for r in pairs])),
            base_raw_path_ratio_mean=float(np.mean([r['base_raw_path_ratio'] for r in pairs])),
            anyup_raw_path_ratio_mean=float(np.mean([r['anyup_raw_path_ratio'] for r in pairs]))))
    ate=float(np.mean([r['ATE_mean_paired_change_percent'] for r in window_summary]))
    trans=float(np.mean([r['RPE15T_mean_paired_change_percent'] for r in window_summary]))
    improved=sum(r['ATE_mean_paired_change_percent']<0 for r in window_summary)
    qualified=sum(r['ATE_mean_paired_change_percent']<0 and r['ATE_improved_seeds']>=2 for r in window_summary)
    gates=dict(all_24_completed=len(scores)==24,overall_ATE_improvement_at_least3_percent=ate<=-3,
               at_least3_windows_improve_with_at_least2of3_seeds=qualified>=3,RPE15T_mean_deterioration_at_most5_percent=trans<=5)
    decision=dict(status='PASS' if all(gates.values()) else 'FAIL',gates=gates,equal_window_ATE_change_percent=ate,
                  equal_window_RPE15T_change_percent=trans,windows_improved=improved,qualified_windows=qualified,
                  improved_seed_pairs=sum(r['ATE_change_percent']<0 for r in paired),total_seed_pairs=12,
                  interpretation='Development screening only; four previously observed windows; seed pairs are not independent scenes')
    table(out/'scores.csv',scores);table(out/'paired_comparison.csv',paired);table(out/'window_summary.csv',window_summary)
    table(out/'relative_pose_errors.csv',intervals)
    table(out/'U_diagnostics.csv',[{k:v for k,v in r.items() if k!='phase_counts'} for r in diagnostics])
    write(out/'U_AUDIT.json',dict(status='PASS',rows=diagnostics,calibration_against_dense_true_error=False))
    write(out/'EVALUATOR_CROSSCHECK.json',dict(status='PASS',reference_path=str(scorer),reference_sha256=sha(scorer),tolerance=1e-9,rows=checks))
    write(out/'scores.json',dict(units=p['units'],scores=scores,paired=paired,windows=window_summary,decision=decision))
    write(out/'DEVELOPMENT_GATE.json',decision)
    import torch
    assert not torch.cuda.is_initialized()
    verify_lock(execution=True)
    write(out/'COMPLETE.json',dict(status='PASS',scored=24,CUDA_initialized=False,all_inputs_unchanged=True,
          protocol_sha256=sha(ROOT/'PROTOCOL.json'),execution_code_lock_sha256=sha(ROOT/'EXECUTION_CODE_LOCK.json'),remote_connections=0))
    print(json.dumps(dict(windows=window_summary,decision=decision),ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
