"""CPU-only offline scoring and independent validation of the saved gate fields."""
import csv
import json
import math
import pathlib
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=pathlib.Path(__file__).resolve().parents[2]
TASK=ROOT/'candidate'
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate
ARMS=['BASE','A5','CONSISTENCY_A5','UNIFORM_A5']


def csvout(path,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=keys)
        writer.writeheader();writer.writerows(rows)


def validate_gate(arm,run,events):
    rows=[];checks=[]
    for e in events:
        if not e['consistency_active']:continue
        if e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise RuntimeError('Gate escaped local BA')
        with np.load(run/e['evidence_file'],allow_pickle=False) as z:
            a,g,m,spatial,uniform,applied=[z[k] for k in ['source_a5','source_gate','source_support',
                'source_spatial','source_uniform','source_applied']]
            sources=z['sources'];stamps=z['timestamps']
        if not np.isfinite(np.stack([a,g,spatial,uniform,applied])).all():raise RuntimeError('Invalid saved gate')
        if not np.isin(g,[.5,1.]).all():raise RuntimeError('Undocumented gate value')
        np.testing.assert_array_equal(spatial,a*g)
        np.testing.assert_array_equal(applied,spatial if arm=='CONSISTENCY_A5' else uniform)
        total_valid=int(m.sum());attenuated=int(((g<1)&m).sum())
        row=dict(arm=arm,call=e['call'],rgb_id=1658+e['local_input_timestamp'],
            source_frames=len(sources),valid_prior_pixel_visits=total_valid,
            attenuated_pixel_visits=attenuated,two_view_pixel_visits=e['two_view_pixel_visits'],
            mass_before=float(a[m].astype(np.float64).sum()),
            spatial_mass=float(spatial[m].astype(np.float64).sum()),
            uniform_mass=float(uniform[m].astype(np.float64).sum()))
        rows.append(row)
        for k,source in enumerate(sources):
            valid=m[k];base=a[k][valid].astype(np.float64)
            desired=spatial[k][valid].astype(np.float64).sum()
            scalar=desired/base.sum() if base.sum()>0 else 1.
            expected=(a[k]*scalar).astype(np.float32)
            np.testing.assert_allclose(uniform[k],expected,atol=1e-7,rtol=1e-6)
            error=abs(uniform[k][valid].astype(np.float64).sum()-desired)
            if error>2e-6*max(desired,1.):raise RuntimeError('Independent same-state mass mismatch')
            saved=[x for x in e['same_state_matching'] if x['source_slot']==int(source)][0]
            if abs(saved['absolute_mass_error']-error)>1e-9:raise RuntimeError('Reported mass mismatch')
            proof=[x for x in e['consistency_sources'] if x['source_slot']==int(source)][0]
            for neighbor in proof['past_neighbors']:
                delta=int(stamps[source])-neighbor['target_input_timestamp']
                if not 0<delta<=15:raise RuntimeError('Noncausal comparison')
            if len(proof['past_neighbors'])>2:raise RuntimeError('Too many neighbors')
            if proof['attenuated_pixels']!=int((g[k]<1).sum()):raise RuntimeError('Evidence count mismatch')
            checks.append(dict(arm=arm,call=e['call'],source_rgb_id=1658+int(stamps[source]),
                valid_pixels=int(valid.sum()),uniform_gate=scalar,absolute_mass_error=error,
                two_view_pixels=proof['two_view_pixels'],attenuated_pixels=proof['attenuated_pixels'],
                causal=True,passed=True))
    return rows,checks


def main():
    schedule=json.loads((TASK/'reports/SCHEDULE_RECEIPT.json').read_text())
    if schedule.get('status')!='ALL_FOUR_COMPLETED':raise RuntimeError('Do not score an unfinished comparison')
    output=TASK/'evaluation';output.mkdir(exist_ok=False)
    with np.load(TASK/'data/train_004_01658-01721/offline_gt.npz',allow_pickle=False) as z:
        ids=z['rgb_ids'];truth=z['gt_c2w'].astype(np.float64)
    rows=[];arrays={};keyframes={};gate_rows=[];mass_checks=[];frontend_scores=[]
    for arm in ARMS:
        run=TASK/'outputs'/f'{arm}_001'
        complete=json.loads((run/'COMPLETE.json').read_text())
        with np.load(run/'trajectory.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['rgb_ids'],ids)
            metrics,arr=evaluate(z['c2w'].astype(np.float64),truth,ids)
        with np.load(run/'keyframe_state.npz',allow_pickle=False) as z:
            stamps=z['timestamps'].copy()
            if not np.array_equal(stamps,np.round(stamps)):raise RuntimeError('Invalid keyframe identity')
            keyframes[arm]=(1658+stamps.astype(int)).tolist()
        events=[json.loads(line) for line in (run/'BA_CALLS.jsonl').read_text().splitlines()]
        stages=set(e['stage'] for e in events)
        required={'INITIALIZATION','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
        if not events or not required.issubset(stages) or not stages.issubset(required|{'INITIALIZATION_SECOND_STAGE'}):
            raise RuntimeError('Missing stage evidence')
        for e in events:
            if e['consistency_active'] and e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise RuntimeError('Invalid gate stage')
        gs,checks=validate_gate(arm,run,events);gate_rows.extend(gs);mass_checks.extend(checks)
        valid=sum(r['valid_prior_pixel_visits'] for r in gs)
        attenuated=sum(r['attenuated_pixel_visits'] for r in gs)
        mass_before=sum(r['mass_before'] for r in gs);mass_after=sum(r['spatial_mass'] for r in gs)
        row=dict(arm=arm,status=complete['status'],frames=complete['frames'],keyframes=complete['keyframes'],
            runtime_seconds=complete['seconds'],peak_allocated_GiB=complete['peak_allocated_bytes']/1024**3,
            peak_reserved_GiB=complete['peak_reserved_bytes']/1024**3,
            gate_ba_calls=len(gs),valid_prior_pixel_visits=valid,attenuated_pixel_visits=attenuated,
            attenuated_visit_fraction=attenuated/valid if valid else 0.,
            counterfactual_relative_prior_mass=mass_after/mass_before if mass_before else 1.,
            negative_before_clamp_event_pixel_sum=sum(e['negative_before_clamp'] for e in events),
            floor_clamp_event_pixel_sum=sum(e['clamp_below_1e5'] for e in events),**metrics)
        rows.append(row);arrays[arm]=arr
        np.savez_compressed(output/f'{arm}_aligned.npz',rgb_ids=ids,keyframe_rgb_ids=keyframes[arm],**arr)
        # Separate frontend-keyframe scoring, with one Sim3 fit on each retained set.
        with np.load(run/'frontend_state.npz',allow_pickle=False) as z:
            from scipy.spatial.transform import Rotation
            pose=z['poses_w2c'].astype(np.float64);st=z['timestamps'].astype(int)
        R=Rotation.from_quat(pose[:,3:7]).as_matrix()
        c2w=np.tile(np.eye(4),(len(pose),1,1));c2w[:,:3,:3]=R.transpose(0,2,1)
        c2w[:,:3,3]=-(R.transpose(0,2,1)@pose[:,:3,None])[:,:,0]
        score,_=evaluate(c2w,truth[st],ids[st])
        frontend_scores.append(dict(arm=arm,coverage=len(st)/64,**score))
    by={r['arm']:r for r in rows}
    for r in rows:
        for reference in ['BASE','A5','UNIFORM_A5']:
            r[f'ate_change_vs_{reference}_percent']=100*(r['ate_sim3_rmse']/by[reference]['ate_sim3_rmse']-1.)
    comparisons=[]
    for reference,arm in [('BASE','A5'),('A5','CONSISTENCY_A5'),('A5','UNIFORM_A5'),('UNIFORM_A5','CONSISTENCY_A5')]:
        a,b=set(keyframes[reference]),set(keyframes[arm])
        comparisons.append(dict(reference=reference,arm=arm,shared=len(a&b),jaccard=len(a&b)/len(a|b),
            reference_only=sorted(a-b),arm_only=sorted(b-a)))
    candidate=by['CONSISTENCY_A5'];baseline=by['A5']
    checks=dict(spatial_beats_A5=candidate['ate_sim3_rmse']<baseline['ate_sim3_rmse'],
        spatial_beats_uniform=candidate['ate_sim3_rmse']<by['UNIFORM_A5']['ate_sim3_rmse'],
        se3_no_more_than_10_percent_worse=candidate['ate_se3_rmse']<=1.1*baseline['ate_se3_rmse'],
        rotation15_no_more_than_10_percent_worse=candidate['rpe15_rotation_rmse_deg']<=1.1*baseline['rpe15_rotation_rmse_deg'],
        raw_path_log_error_no_more_than_10_percent_worse=abs(math.log(candidate['raw_path_ratio']))<=1.1*abs(math.log(baseline['raw_path_ratio'])))
    decision=dict(development_checks=checks,promising_on_this_window=all(checks.values()),
        conclusion='PROMISING_LOCAL_ONLY' if all(checks.values()) else 'NO_PROMOTION',
        independent_repeats=1,window_count=1,units='VIPER game units; no physical metre claim',
        limitations=['Train development window; no held-out/generalization/significance claim',
            'Independent trajectories and keyframes can diverge',
            'Uniform matching is same-state prior mass, not eta-weighted total curvature or residual energy',
            'Native U CUDA reductions need not be bitwise repeatable',
            'Geometric self-consistency does not establish true depth accuracy'])
    csvout(output/'FOUR_ARM_METRICS.csv',rows)
    csvout(output/'FRONTEND_KEYFRAME_METRICS.csv',frontend_scores)
    csvout(output/'GATE_TIMELINE.csv',gate_rows)
    csvout(output/'SAME_STATE_MASS_MATCH_CHECKS.csv',mass_checks)
    (output/'KEYFRAME_COMPARISON.json').write_text(json.dumps(dict(ids=keyframes,pairs=comparisons),indent=2)+'\n')
    (output/'RESULTS.json').write_text(json.dumps(dict(results=rows,decision=decision,independent_mass_checks=len(mass_checks)),indent=2)+'\n')
    fig,axes=plt.subplots(1,2,figsize=(12,4.8));gp=truth[:,:3,3];dims=np.argsort(np.var(gp,axis=0))[-2:]
    axes[0].plot(gp[:,dims[0]],gp[:,dims[1]],'k--',label='GT')
    colors={'BASE':'#737373','A5':'#1b9e77','CONSISTENCY_A5':'#d95f02','UNIFORM_A5':'#7570b3'}
    for arm,arr in arrays.items():
        p=arr['aligned_positions'];axes[0].plot(p[:,dims[0]],p[:,dims[1]],label=arm,color=colors[arm])
        axes[1].plot(ids,arr['position_errors'],label=arm,color=colors[arm])
    axes[0].set(title='One global Sim3 fit per complete trajectory',xlabel=f'Axis {dims[0]} (game units)',ylabel=f'Axis {dims[1]} (game units)')
    axes[0].axis('equal');axes[1].set(title='Offline position error',xlabel='Original RGB frame ID',ylabel='Game units')
    for ax in axes:ax.legend(fontsize=8);ax.grid(alpha=.2)
    fig.suptitle('Local RTX5060: cross-view depth-prior consistency pilot, one seed')
    fig.tight_layout();fig.savefig(output/'FOUR_ARM_TRAJECTORIES.png',dpi=170);fig.savefig(output/'FOUR_ARM_TRAJECTORIES.pdf');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for arm in ['CONSISTENCY_A5','UNIFORM_A5']:
        rs=[r for r in gate_rows if r['arm']==arm]
        axes[0].plot([r['rgb_id'] for r in rs],[r['attenuated_pixel_visits']/max(r['valid_prior_pixel_visits'],1) for r in rs],label=arm,color=colors[arm])
        axes[1].plot([r['rgb_id'] for r in rs],[r['spatial_mass']/max(r['mass_before'],1e-30) for r in rs],label=arm,color=colors[arm])
    axes[0].set(xlabel='Current RGB ID at BA entry',ylabel='Attenuated prior-support fraction',title='Repeated pixel visits, not independent samples')
    axes[1].set(xlabel='Current RGB ID at BA entry',ylabel='Counterfactual prior mass / A5 mass',title='Uniform control matches its own current state')
    for ax in axes:ax.legend(fontsize=8);ax.grid(alpha=.2)
    fig.tight_layout();fig.savefig(output/'GATE_DIAGNOSTIC.png',dpi=170);plt.close(fig)
    print(json.dumps(dict(results=rows,decision=decision,independent_mass_checks=len(mass_checks)),indent=2))

if __name__=='__main__':main()
