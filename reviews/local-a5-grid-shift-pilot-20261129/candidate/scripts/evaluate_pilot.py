"""Offline-only one-time scoring; reuse, never overwrite, sealed control scores."""
from pathlib import Path
import csv
import hashlib
import json
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
BASE=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/candidate'
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate
from jdsa_math import bilinear_basis
ARM='A5_HI_GRID_SHIFT_JDSA'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save_csv(path,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fields);w.writeheader();w.writerows(rows)
def write(path,value):path.open('x',encoding='utf-8').write(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def main():
    output=TASK/'evaluation';output.mkdir(exist_ok=False)
    run=TASK/'outputs'/f'{ARM}_001';complete=json.loads((run/'COMPLETE.json').read_text())
    if complete['frames']!=64 or complete['status']!='COMPLETE':raise RuntimeError('Incomplete run')
    gt=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721/offline_gt.npz'
    with np.load(gt,allow_pickle=False) as z:truth=z['gt_c2w'].astype(np.float64);ids=z['rgb_ids'].copy()
    with np.load(run/'trajectory.npz',allow_pickle=False) as z:
        np.testing.assert_array_equal(z['rgb_ids'],ids);metrics,arr=evaluate(z['c2w'].astype(np.float64),truth,ids)
    events=[json.loads(line) for line in (run/'BA_CALLS.jsonl').read_text().splitlines()]
    required={'INITIALIZATION','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
    if not required.issubset({e['stage'] for e in events}):raise RuntimeError('Missing native stage')
    updated=[]
    for e in events:
        if abs(e['gamma_depth']-.01)>1e-12:raise RuntimeError('Prior strength drift')
        if (e['strength_active'] or e['jdsa_active']) and e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise RuntimeError('Phase escaped')
        if e['jdsa_active']:
            if e['jdsa_alignment_kind']!='hi_shift' or e['jdsa_parameter_count']!=26:raise RuntimeError('Wrong alignment')
            updated.append(e['local_input_timestamp'])
    if len(set(updated))!=len(updated):raise RuntimeError('More than one auxiliary solve per RGB')
    audit=[];shifts=[]
    for p in sorted((run/'module_evidence').glob('jdsa_*.npz')):
        with np.load(p,allow_pickle=False) as z:
            accepted=z['accepted'].astype(bool);params=z['parameters_after'];raw=z['raw_prior']
            if params.shape!=(len(accepted),26):raise RuntimeError('Not 26 parameters')
            h,w=raw.shape[-2:];grid=bilinear_basis(h,w)
            for i in range(len(accepted)):
                if not accepted[i]:
                    np.testing.assert_array_equal(z['disparity_after'][i],z['disparity_before'][i])
                    np.testing.assert_array_equal(params[i],z['parameters_before'][i])
                else:
                    if np.any(z['disparity_after'][i]<1e-5):raise RuntimeError('Accepted proposal below floor')
                m=raw[i].ravel()>0
                corrected=raw[i].ravel()*(grid@params[i,:25])+params[i,25]
                if not np.isfinite(corrected).all() or np.any(corrected[m]<=0):raise RuntimeError('Nonpositive corrected valid prior')
                shifts.append(float(params[i,25]))
            audit.append(dict(file=p.name,sources=len(accepted),accepted=int(accepted.sum()),rejected=int((~accepted).sum()),
                max_condition=float(z['conditions'].max()),clamp_count=int(z['clamp_count'].sum()),
                min_shift=float(params[:,-1].min()),max_shift=float(params[:,-1].max()),
                min_grid_scale=float(params[:,:25].min()),max_grid_scale=float(params[:,:25].max())))
    if len(audit)!=len(updated):raise RuntimeError('Missing auxiliary evidence')
    with np.load(run/'keyframe_state.npz',allow_pickle=False) as z:new_kf=ids[0]+z['timestamps'].astype(int)
    new=dict(arm=ARM,status='COMPLETE',frames=64,keyframes=complete['keyframes'],runtime_seconds=complete['seconds'],
        peak_allocated_GiB=complete['peak_allocated_bytes']/1024**3,peak_reserved_GiB=complete['peak_reserved_bytes']/1024**3,
        negative_before_clamp_pixel_visits=sum(e['negative_before_clamp'] for e in events),
        floor_pixel_visits=sum(e['clamp_below_1e5'] for e in events),**metrics)
    refs=json.loads((TASK/'configs/PROTOCOL.json').read_text())['controls_reused']
    with (BASE/'evaluation_v2/ALL_ARM_METRICS.csv').open(encoding='utf-8-sig',newline='') as f:
        controls=[]
        for row in csv.DictReader(f):
            if row['arm'] in refs:
                for key,val in row.items():
                    if key not in {'arm','status'} and val!='':row[key]=float(val)
                controls.append(row)
    rows=controls+[new];by={r['arm']:r for r in rows};pairs=[]
    for ref in ['A5_HI_GRID_JDSA','SPLAT_JDSA','A5','A5_SPLAT_JDSA']:
        with np.load(BASE/'outputs'/refs[ref]/'keyframe_state.npz',allow_pickle=False) as z:old_kf=ids[0]+z['timestamps'].astype(int)
        a,b=set(new_kf.tolist()),set(old_kf.tolist())
        pairs.append(dict(candidate=ARM,reference=ref,delta_sim3_ate=new['ate_sim3_rmse']-by[ref]['ate_sim3_rmse'],
            delta_se3_ate=new['ate_se3_rmse']-by[ref]['ate_se3_rmse'],
            sim3_change_percent=100*(new['ate_sim3_rmse']/by[ref]['ate_sim3_rmse']-1),
            se3_change_percent=100*(new['ate_se3_rmse']/by[ref]['ate_se3_rmse']-1),
            candidate_path_ratio=new['raw_path_ratio'],reference_path_ratio=by[ref]['raw_path_ratio'],
            keyframe_jaccard=len(a&b)/len(a|b)))
    save_csv(output/'ALL_COMPARISON_METRICS.csv',rows);save_csv(output/'PAIRED_COMPARISONS.csv',pairs)
    save_csv(output/'GRID_SHIFT_UPDATE_AUDIT.csv',audit)
    np.savez_compressed(output/f'{ARM}_aligned.npz',rgb_ids=ids,**arr)
    write(output/'RESULTS.json',dict(new_result=new,comparisons=pairs,controls_reused=refs,
        units='VIPER game units; not established physical metres',new_GPU_tracker_runs=1,
        auxiliary_calls=len(updated),source_updates=sum(r['sources'] for r in audit),
        accepted=sum(r['accepted'] for r in audit),rejected=sum(r['rejected'] for r in audit),
        max_condition=max(r['max_condition'] for r in audit),shift_min=min(shifts),shift_max=max(shifts),
        stage_isolation_pass=True,old_scores_reused_without_rerun=True,replicates=1,windows=1))
    names=['BASE','A5','SPLAT_JDSA','A5_HI_GRID_JDSA',ARM]
    labels=['Original','A5','Original + scale/shift','A5 + grid','A5 + grid/shift']
    fig,axes=plt.subplots(1,3,figsize=(14,4.8))
    for ax,key,label in zip(axes,['ate_sim3_rmse','ate_se3_rmse','raw_path_ratio'],['Sim3 ATE (game units)','SE3 ATE (game units)','Raw trajectory length / GT']):
        bars=ax.bar(np.arange(len(names)),[by[n][key] for n in names],color=['#87919a','#388f80','#477db5','#d39b3d','#b75d56'])
        ax.set_xticks(np.arange(len(names)),labels,rotation=30,ha='right',fontsize=8);ax.set_ylabel(label);ax.grid(axis='y',alpha=.2)
        for bar in bars:ax.text(bar.get_x()+bar.get_width()/2,bar.get_height(),f'{bar.get_height():.3f}',ha='center',va='bottom',fontsize=8)
        if key=='raw_path_ratio':ax.axhline(1,color='black',linestyle='--',linewidth=1)
    fig.suptitle('One new grid+shift candidate; sealed controls reused (Day004, 64 frames, seed43)')
    fig.tight_layout();fig.savefig(output/'COMPARISON.png',dpi=160);fig.savefig(output/'COMPARISON.pdf');plt.close(fig)
    gp=truth[:,:3,3];dims=np.argsort(np.var(gp,axis=0))[-2:];fig,ax=plt.subplots(figsize=(8,6))
    ax.plot(gp[:,dims[0]],gp[:,dims[1]],'k--',label='GT')
    for name,label in zip(names[2:],labels[2:]):
        if name==ARM:pos=arr['aligned_positions']
        else:
            with np.load(BASE/'evaluation_v2'/f'{name}_aligned.npz',allow_pickle=False) as z:pos=z['aligned_positions']
        ax.plot(pos[:,dims[0]],pos[:,dims[1]],label=label)
    ax.axis('equal');ax.grid(alpha=.2);ax.legend();ax.set_xlabel(f'Axis {dims[0]} (game units)');ax.set_ylabel(f'Axis {dims[1]} (game units)')
    ax.set_title('One global Sim3 alignment per full trajectory');fig.tight_layout();fig.savefig(output/'TRAJECTORIES.png',dpi=160);plt.close(fig)
    print(json.dumps(dict(new_result=new,comparisons=pairs),indent=2))

if __name__=='__main__':main()
