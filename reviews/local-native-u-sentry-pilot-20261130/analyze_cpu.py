"""Offline scoring after finite queue closure; never imported by inference."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['OMP_NUM_THREADS']='4'
import sys,csv,json,importlib.util,collections
import numpy as np
from scipy.spatial.transform import Rotation
from sentry_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from evaluation import evaluate,fit_alignment,rpe
def table(p,rows):
    if not rows:return
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with pathlib.Path(p).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def main():
    if (ROOT/'SCHEDULE_COMPLETE.json').exists():expected=48
    else:
        stopped=read(ROOT/'SCHEDULE_STOPPED.json');assert stopped['status']=='STOP_INSUFFICIENT_INTERVENTION';expected=16
    assert not (ROOT/'EXPERIMENT_STOPPED.json').exists()
    outcomes=read(ROOT/'RUN_OUTCOMES.json');assert len(outcomes)==expected
    verify_lock(execution=True)
    scorer=path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py')
    spec=importlib.util.spec_from_file_location('sentry_frozen_eval',scorer);ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)
    out=ROOT/'results/scoring';out.mkdir(exist_ok=False)
    write(out/'SCORING_START.json',dict(queue_closed=True,completed=expected,GT_used_for_scheduling=False,reference_sha256=sha(scorer)))
    scores=[];diag=[];proof=[];pairs=[];p=plan()
    for done in outcomes:
        w=window(done['window']);f=ROOT/'candidate/outputs'/run_id(done['window'],done['seed'],done['arm']);c=read(f/'COMPLETE.json')
        assert c['frames']==64 and c['trajectory_sha256']==sha(f/'trajectory.npz')
        with np.load(f/'trajectory.npz',allow_pickle=False) as z:ids=z['rgb_ids'];pred=z['c2w'].astype(np.float64)
        with np.load(path(w['data'])/'offline_gt.npz',allow_pickle=False) as z:
            assert np.array_equal(ids,z['rgb_ids']);gt=z['gt_c2w'].astype(np.float64)
        metrics,arrays=evaluate(pred,gt,ids);q,_,_,_=fit_alignment(pred[:,:3,3],gt[:,:3,3],True)
        for offset in [1,15,60]:metrics.update({f'rpe{offset}_'+k:v for k,v in rpe(arrays['aligned_positions'],q@pred[:,:3,:3],gt[:,:3,3],gt[:,:3,:3],ids,offset).items()})
        xyzw=np.column_stack([pred[:,:3,3],Rotation.from_matrix(pred[:,:3,:3]).as_quat()]);other,_=ref.pose_metrics(xyzw,gt,ids,1)
        differences=[abs(metrics[a]-other[b]) for a,b in [('ate_sim3_rmse','ate_sim3_rmse'),('ate_se3_rmse','ate_se3_rmse'),('global_sim3_scale','scale_est_to_gt')]]
        for offset in [1,15,60]:
            other_rpe=ref.rpe(arrays['aligned_positions'],q@pred[:,:3,:3],gt[:,:3,3],gt[:,:3,:3],ids,offset)
            differences.extend(abs(metrics[f'rpe{offset}_'+k]-other_rpe[k]) for k in ['translation_rmse','rotation_rmse_deg'])
        assert max(differences)<1e-9
        proof.append(dict(window=w['window'],seed=done['seed'],arm=done['arm'],max_metric_error=max(differences)))
        scores.append(dict(done,keyframes=c['keyframes'],tracking_seconds=c['seconds'],peak_allocated_MiB=c['peak_allocated_bytes']/1024**2,**metrics))
        calls=[json.loads(l) for l in (f/'BA_CALLS.jsonl').read_text().splitlines()]
        assert [r['call'] for r in calls]==list(range(1,len(calls)+1))
        assert sum(r['stage']=='FINAL_GLOBAL_BA' for r in calls)==19
        assert all(not r['controlled'] for r in calls if r['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA')
        assert not any(r['update_uncertainty'] for r in calls if r['stage']=='FINAL_GLOBAL_BA')
        assert all(r['gamma_depth']==.01 and r['only_network_weight_may_change'] for r in calls)
        history_rows=[h for r in calls if r['controlled'] for h in r['history']]
        assert all(prev['source_stamp']<r['source_stamp'] and prev['available_at']<r['source_stamp'] for r in history_rows for prev in r['history_sources'])
        active=[r for r in calls if r['controlled']]
        matches=[v for r in active for v in r['same_state_matching']]
        assert all(r['error']<=r['tolerance'] for r in matches)
        if done['arm']!='UNIFORM_U':assert all(r['max_entry_UBA_abs_change']<.10001 for r in active)
        with np.load(f/'frontend_state.npz',allow_pickle=False) as fs,np.load(f/'keyframe_state.npz',allow_pickle=False) as ks:
            assert np.array_equal(fs['U'],ks['U']);u=ks['U'].astype(np.float64);uw=np.clip(1/np.maximum(45*u-35,.1),0,1)
        changed=sum(r['spatial_changed_visits'] for r in active);total=sum(r['edge_pixel_visits'] for r in active)
        diag.append(dict(window=w['window'],environment=w['environment'],seed=done['seed'],arm=done['arm'],U_mean=float(u.mean()),UBA_mean=float(uw.mean()),
            controlled_BA_calls=len(active),spatial_changed_visits=changed,edge_pixel_visits=total,spatial_changed_fraction=changed/total if total else 0,
            actual_changed_visits=sum(r['actual_changed_visits'] for r in active),increased_visits=sum(r['increased_visits'] for r in active),decreased_visits=sum(r['decreased_visits'] for r in active),
            history_uses=sum(r['used'] for r in history_rows),history_rejections=dict(collections.Counter(r['reason'] for r in history_rows if not r['used'])),
            max_mass_match_error=max((r['error'] for r in matches),default=0),future_history_uses=0,final_BA_U_exactly_unchanged=True))
    seeds=sorted({r['seed'] for r in scores});windows=[]
    for w in p['windows']:
        for seed in seeds:
            rows={r['arm']:r for r in scores if r['window']==w['window'] and r['seed']==seed};assert len(rows)==4
            base=rows['BASE_U']
            aff=[np.load(ROOT/'candidate/outputs'/run_id(w['window'],seed,a)/'initial_affine.npy',allow_pickle=False) for a in p['arms']]
            assert all(np.array_equal(aff[0],v) for v in aff[1:])
            for arm in p['arms'][1:]:
                v=rows[arm];pairs.append(dict(environment=w['environment'],window=w['window'],seed=seed,arm=arm,
                  base_ATE=base['ate_sim3_rmse'],candidate_ATE=v['ate_sim3_rmse'],ATE_change_percent=100*(v['ate_sim3_rmse']/base['ate_sim3_rmse']-1),
                  RPE15T_change_percent=100*(v['rpe15_translation_rmse']/base['rpe15_translation_rmse']-1),
                  RPE15R_change_percent=100*(v['rpe15_rotation_rmse_deg']/base['rpe15_rotation_rmse_deg']-1),
                  base_raw_path_ratio=base['raw_path_ratio'],candidate_raw_path_ratio=v['raw_path_ratio']))
        for arm in p['arms'][1:]:
            a=[r for r in pairs if r['window']==w['window'] and r['arm']==arm]
            windows.append(dict(environment=w['environment'],window=w['window'],arm=arm,seeds=len(a),
                base_ATE_mean=float(np.mean([r['base_ATE'] for r in a])),candidate_ATE_mean=float(np.mean([r['candidate_ATE'] for r in a])),
                ATE_mean_paired_change_percent=float(np.mean([r['ATE_change_percent'] for r in a])),improved_seeds=sum(r['ATE_change_percent']<0 for r in a),
                RPE15T_mean_paired_change_percent=float(np.mean([r['RPE15T_change_percent'] for r in a])),RPE15R_mean_paired_change_percent=float(np.mean([r['RPE15R_change_percent'] for r in a]))))
    c=[r for r in windows if r['arm']=='TRUSTED_HISTORY_U'];ate=float(np.mean([r['ATE_mean_paired_change_percent'] for r in c]));tr=float(np.mean([r['RPE15T_mean_paired_change_percent'] for r in c]))
    qualified=sum(r['ATE_mean_paired_change_percent']<0 and r['improved_seeds']>=2 for r in c)
    vs={}
    for a in ['PLAIN_HISTORY_U','UNIFORM_U']:
        values=[]
        for w in p['windows']:
            for seed in seeds:
                rr={r['arm']:r for r in scores if r['window']==w['window'] and r['seed']==seed}
                values.append(100*(rr['TRUSTED_HISTORY_U']['ate_sim3_rmse']/rr[a]['ate_sim3_rmse']-1))
        vs[a]=float(np.mean(values))
    gates=dict(all_48_complete=expected==48,overall_ATE_improvement_at_least3_percent=ate<=-3,qualified_windows_at_least3=qualified>=3,
        RPE15T_deterioration_at_most5_percent=tr<=5,trusted_better_than_plain_and_uniform=all(v<0 for v in vs.values()))
    decision=dict(status='PASS' if all(gates.values()) else 'FAIL',completed=expected,seeds=seeds,gates=gates,ATE_change_percent=ate,RPE15T_change_percent=tr,
        qualified_windows=qualified,trusted_vs_controls_ATE_change_percent=vs,claim='Development screening only; dense error calibration and feedback causality not established')
    table(out/'scores.csv',scores);table(out/'paired_comparison.csv',pairs);table(out/'window_summary.csv',windows)
    table(out/'U_diagnostics.csv',[{k:v for k,v in r.items() if k!='history_rejections'} for r in diag]);write(out/'U_AUDIT.json',diag)
    write(out/'EVALUATOR_CROSSCHECK.json',dict(status='PASS',tolerance=1e-9,rows=proof));write(out/'DEVELOPMENT_GATE.json',decision)
    write(out/'scores.json',dict(scores=scores,paired=pairs,windows=windows,decision=decision))
    import torch
    assert not torch.cuda.is_initialized();verify_lock(execution=True)
    write(out/'COMPLETE.json',dict(status='PASS',scored=expected,CUDA_initialized=False,protected_files_unchanged=True,remote_connections=0))
    print(json.dumps(decision,indent=2),flush=True)
if __name__=='__main__':main()
