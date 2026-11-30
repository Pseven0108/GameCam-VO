"""Offline scoring only after queue closure; paired repeats remain descriptive."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['OMP_NUM_THREADS']='4'
import collections
import csv
import importlib.util
import json
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from dsine_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from evaluation import evaluate,fit_alignment,rpe

def table(p,rows):
    if not rows:return
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with pathlib.Path(p).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(rows)

def main():
    complete=(ROOT/'SCHEDULE_COMPLETE.json').exists()
    assert complete or (ROOT/'SCHEDULE_STOPPED.json').exists() or (ROOT/'EXPERIMENT_STOPPED.json').exists(),'Queue must close before GT scoring'
    outcomes=read(ROOT/'RUN_OUTCOMES.json') if (ROOT/'RUN_OUTCOMES.json').exists() else []
    successful=[r for r in outcomes if r['exit_code']==0]
    verify_lock(execution=True)
    scorer=path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py')
    sys.path.insert(0,str(scorer.parent))
    spec=importlib.util.spec_from_file_location('normal_frozen_eval',scorer);ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)
    out=ROOT/'results/scoring';out.mkdir(exist_ok=False)
    write(out/'SCORING_START.json',dict(queue_closed=True,completed=len(successful),GT_used_for_scheduling=False,reference_sha256=sha(scorer)))
    scores=[];proof=[];diag=[];pairs=[];windows=[];p=plan()
    for done in successful:
        w=window(done['window']);folder=ROOT/'candidate/outputs'/run_id(done['window'],done['seed'],done['arm']);c=read(folder/'COMPLETE.json')
        assert c['frames']==64 and c['trajectory_sha256']==sha(folder/'trajectory.npz')
        with np.load(folder/'trajectory.npz',allow_pickle=False) as z:ids=z['rgb_ids'];pred=z['c2w'].astype(np.float64)
        with np.load(path(w['data'])/'offline_gt.npz',allow_pickle=False) as z:
            assert np.array_equal(ids,z['rgb_ids']);gt=z['gt_c2w'].astype(np.float64)
        metrics,arrays=evaluate(pred,gt,ids);q,_,_,_=fit_alignment(pred[:,:3,3],gt[:,:3,3],True)
        for off in [1,15,60]:metrics.update({f'rpe{off}_'+k:v for k,v in rpe(arrays['aligned_positions'],q@pred[:,:3,:3],gt[:,:3,3],gt[:,:3,:3],ids,off).items()})
        xyzw=np.column_stack([pred[:,:3,3],Rotation.from_matrix(pred[:,:3,:3]).as_quat()]);other,_=ref.pose_metrics(xyzw,gt,ids,1)
        differences=[abs(metrics[a]-other[b]) for a,b in [('ate_sim3_rmse','ate_sim3_rmse'),('ate_se3_rmse','ate_se3_rmse'),('global_sim3_scale','scale_est_to_gt')]]
        for off in [1,15,60]:
            other_rpe=ref.rpe(arrays['aligned_positions'],q@pred[:,:3,:3],gt[:,:3,3],gt[:,:3,:3],ids,off)
            differences.extend(abs(metrics[f'rpe{off}_'+k]-other_rpe[k]) for k in ['translation_rmse','rotation_rmse_deg'])
        assert max(differences)<1e-9
        proof.append(dict(window=w['window'],seed=done['seed'],arm=done['arm'],max_metric_error=max(differences)))
        scores.append(dict(done,keyframes=c['keyframes'],tracking_seconds=c['seconds'],peak_allocated_MiB=c['peak_allocated_bytes']/1024**2,**metrics))
        calls=[json.loads(line) for line in (folder/'BA_CALLS.jsonl').read_text().splitlines()]
        assert sum(r['stage']=='FINAL_GLOBAL_BA' for r in calls)==19
        assert all(r['only_network_weight_may_change'] and r['actual_native_feature_buffer'] and r['gamma_depth']==.01 for r in calls)
        assert all(not r['controlled'] for r in calls if r['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA')
        assert not any(r['update_uncertainty'] for r in calls if r['stage']=='FINAL_GLOBAL_BA')
        with np.load(folder/'frontend_state.npz',allow_pickle=False) as fs,np.load(folder/'keyframe_state.npz',allow_pickle=False) as ks:
            assert np.array_equal(fs['U'],ks['U']);u=ks['U'].astype(np.float64);uw=np.clip(1/np.maximum(45*u-35,.1),0,1);final_affine=ks['affine'].copy()
        active=[r for r in calls if r['controlled']]
        total=sum(r['positive_mass_edge_pixel_visits'] for r in active);changed=sum(r['spatial_changed_visits'] for r in active)
        matches=[v for r in active for v in r['same_state_matching']]
        assert all(v['error']<=v['tolerance'] for v in matches)
        diag.append(dict(positive_mass_visits=total,spatial_changed_visits=changed,spatial_changed_fraction=changed/total if total else 0.,
            actual_changed_visits=sum(r['actual_changed_visits'] for r in active),floor_visits=sum(r['floor_visits'] for r in active),
            adapter_seconds=sum(r['adapter_seconds'] for r in calls),
            entry_base_mass=sum(r['entry_base_mass'] for r in active),entry_applied_mass=sum(r['entry_applied_mass'] for r in active),
            max_mass_match_error=max((v['error'] for v in matches),default=0.),window=w['window'],environment=w['environment'],seed=done['seed'],arm=done['arm'],
            U_mean=float(u.mean()),U_std=float(u.std()),U_min=float(u.min()),U_max=float(u.max()),UBA_mean=float(uw.mean()),
            UBA_attenuated_fraction=float((uw<1).mean()),UBA_below_half_fraction=float((uw<.5).mean()),
            native_U_update_calls=sum(r['update_uncertainty'] for r in calls),
            affine_change_l2=float(np.linalg.norm(final_affine-np.load(folder/'initial_affine.npy',allow_pickle=False))),
            final_BA_U_exactly_unchanged=True))
    seeds=sorted({r['seed'] for r in scores})
    for w in p['windows']:
        for seed in seeds:
            rows={r['arm']:r for r in scores if r['window']==w['window'] and r['seed']==seed}
            if len(rows)!=4:continue
            heads=[np.load(ROOT/'candidate/outputs'/run_id(w['window'],seed,a)/'initial_affine.npy',allow_pickle=False) for a in p['arms']]
            assert all(np.array_equal(heads[0],v) for v in heads[1:])
            for control,candidate in [('BASE_U_1','BASE_U_2'),('BASE_U_1','NORMAL_U'),('BASE_U_2','NORMAL_U'),('UNIFORM_U','NORMAL_U'),('BASE_U_1','UNIFORM_U')]:
                b,c=rows[control],rows[candidate]
                pairs.append(dict(environment=w['environment'],window=w['window'],seed=seed,control=control,candidate=candidate,
                    base_ATE=b['ate_sim3_rmse'],candidate_ATE=c['ate_sim3_rmse'],ATE_change_percent=100*(c['ate_sim3_rmse']/b['ate_sim3_rmse']-1),
                    RPE15T_change_percent=100*(c['rpe15_translation_rmse']/b['rpe15_translation_rmse']-1),
                    RPE15R_change_percent=100*(c['rpe15_rotation_rmse_deg']/b['rpe15_rotation_rmse_deg']-1)))
        for control,candidate in [('BASE_U_1','BASE_U_2'),('BASE_U_1','NORMAL_U'),('BASE_U_2','NORMAL_U'),('UNIFORM_U','NORMAL_U'),('BASE_U_1','UNIFORM_U')]:
            a=[r for r in pairs if r['window']==w['window'] and r['control']==control and r['candidate']==candidate]
            if not a:continue
            windows.append(dict(environment=w['environment'],window=w['window'],control=control,candidate=candidate,seeds=len(a),
                base_ATE_mean=float(np.mean([r['base_ATE'] for r in a])),candidate_ATE_mean=float(np.mean([r['candidate_ATE'] for r in a])),
                ATE_mean_paired_change_percent=float(np.mean([r['ATE_change_percent'] for r in a])),
                ATE_ratio_of_means_change_percent=100*(float(np.mean([r['candidate_ATE'] for r in a]))/float(np.mean([r['base_ATE'] for r in a]))-1),
                improved_seeds=sum(r['ATE_change_percent']<0 for r in a),
                RPE15T_mean_paired_change_percent=float(np.mean([r['RPE15T_change_percent'] for r in a])),
                RPE15R_mean_paired_change_percent=float(np.mean([r['RPE15R_change_percent'] for r in a]))))
    primary=[r for r in windows if r['candidate']=='NORMAL_U' and r['control']=='BASE_U_1']
    secondary=[r for r in windows if r['candidate']=='NORMAL_U' and r['control']=='BASE_U_2']
    qualified=0
    for w in p['windows']:
        pp=[r for r in pairs if r['window']==w['window'] and r['candidate']=='NORMAL_U']
        wm=[r for r in primary+secondary if r['window']==w['window']]
        both_wins=sum(all(any(r['seed']==s and r['control']==control and r['ATE_change_percent']<0 for r in pp) for control in ['BASE_U_1','BASE_U_2']) for s in seeds)
        qualified+=int(len(wm)==2 and all(r['ATE_mean_paired_change_percent']<0 for r in wm) and both_wins>=1)
    ate=float(np.mean([r['ATE_mean_paired_change_percent'] for r in primary])) if primary else None
    tr=float(np.mean([r['RPE15T_mean_paired_change_percent'] for r in primary])) if primary else None
    gates=dict(all_16_complete=complete and len(successful)==16,ATE_improvement_at_least3_percent=ate is not None and ate<=-3,
        qualified_windows_at_least3=qualified>=3,RPE15T_deterioration_at_most5_percent=tr is not None and tr<=5)
    gates['ATE_improvement_vs_second_baseline_at_least3_percent']=bool(secondary) and float(np.mean([r['ATE_mean_paired_change_percent'] for r in secondary]))<=-3
    gates['RPE15R_deterioration_at_most5_percent']=bool(primary) and float(np.mean([r['RPE15R_mean_paired_change_percent'] for r in primary]))<=5
    spatial_control=[r for r in windows if r['candidate']=='NORMAL_U' and r['control']=='UNIFORM_U']
    spatial_change=float(np.mean([r['ATE_mean_paired_change_percent'] for r in spatial_control])) if spatial_control else None
    gates['NORMAL_better_than_uniform']=spatial_change is not None and spatial_change<0
    repeat=[r for r in pairs if r['candidate']=='BASE_U_2']
    paired_seeds=sorted({r['seed'] for r in pairs if r['control']=='BASE_U_1' and r['candidate']=='NORMAL_U'})
    decision=dict(status=('PASS' if all(gates.values()) else 'FAIL') if complete and len(successful)==16 else 'INCOMPLETE',completed=len(successful),seeds=seeds,complete_four_arm_paired_seeds=paired_seeds,single_seed_gate_evaluable=complete and len(successful)==16,gates=gates,
        NORMAL_vs_uniform_equal_window_ATE_change_percent=spatial_change,equal_window_ATE_change_percent=ate,equal_window_RPE15T_change_percent=tr,qualified_windows=qualified,
        baseline_repeat_ATE_mean_abs_change_percent=float(np.mean([abs(r['ATE_change_percent']) for r in repeat])) if repeat else None,
        baseline_repeat_ATE_max_abs_change_percent=max((abs(r['ATE_change_percent']) for r in repeat),default=None),
        candidate_vs_second_baseline_ATE_change_percent=float(np.mean([r['ATE_mean_paired_change_percent'] for r in secondary])) if secondary else None,
        interpretation='Four known development windows, seed43 only; baseline repetitions descriptive; no generalization, probability-calibration or feedback-causality claim')
    table(out/'scores.csv',scores);table(out/'paired_comparison.csv',pairs);table(out/'window_summary.csv',windows);table(out/'U_diagnostics.csv',diag)
    write(out/'EVALUATOR_CROSSCHECK.json',dict(status='PASS',tolerance=1e-9,rows=proof))
    write(out/'DEVELOPMENT_GATE.json',decision);write(out/'scores.json',dict(scores=scores,paired=pairs,windows=windows,diagnostics=diag,decision=decision))
    import torch
    assert not torch.cuda.is_initialized();verify_lock(execution=True)
    write(out/'COMPLETE.json',dict(status='PASS',scored=len(successful),CUDA_initialized=False,protected_files_unchanged=True,remote_connections=0))
    print(json.dumps(decision,indent=2),flush=True)

if __name__=='__main__':main()
