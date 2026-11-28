"""CPU-only scoring after frozen module implementation; never imported by Tracker."""
import csv,json,sys,pathlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.spatial.transform import Rotation
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate

def csvout(path,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)

def main():
    output=TASK/'evaluation_v2';output.mkdir(exist_ok=False)
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text());rows=[];kf={};arrays={};stage_checks=[];aux=[]
    gt=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721/offline_gt.npz'
    with np.load(gt,allow_pickle=False) as z:truth=z['gt_c2w'].astype(np.float64);ids=z['rgb_ids'].copy()
    for arm in protocol['order']:
        run=TASK/'outputs'/f'{arm}_{"002" if arm=="BASE" else "001"}'
        if not (run/'COMPLETE.json').exists():
            rows.append(dict(arm=arm,status='FAILED_OR_BLOCKED' if run.exists() else 'NOT_RUN',frames=None));continue
        complete=json.loads((run/'COMPLETE.json').read_text())
        with np.load(run/'trajectory.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['rgb_ids'],ids);metrics,arr=evaluate(z['c2w'].astype(np.float64),truth,ids)
        arrays[arm]=arr
        with np.load(run/'keyframe_state.npz',allow_pickle=False) as z:
            stamps=z['timestamps'].copy();assert np.array_equal(stamps,np.round(stamps));kf[arm]=(ids[0]+stamps.astype(int)).tolist()
        events=[json.loads(line) for line in (run/'BA_CALLS.jsonl').read_text().splitlines()]
        stages={e['stage'] for e in events}
        required={'INITIALIZATION','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
        if not required.issubset(stages):raise RuntimeError('Missing original stages '+arm)
        for e in events:
            if (e['strength_active'] or e['jdsa_active']) and e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise RuntimeError('Module escaped local phase')
        for p in sorted((run/'module_evidence').glob('jdsa_*.npz')):
            with np.load(p,allow_pickle=False) as z:
                accepted=z['accepted'].astype(bool);n=len(accepted)
                if not np.isfinite(z['disparity_after']).all():raise RuntimeError('Invalid JDSA evidence')
                if np.any(z['disparity_after'][accepted]<1e-5):raise RuntimeError('Accepted auxiliary proposal below float64 floor')
                if np.any(z['disparity_after'][~accepted]<float(np.float32(1e-5))):raise RuntimeError('Rejected unchanged native value below its float32 floor')
                for i in range(n):
                    if not accepted[i]:np.testing.assert_array_equal(z['disparity_after'][i],z['disparity_before'][i])
                aux.append(dict(arm=arm,file=p.name,sources=n,accepted=int(accepted.sum()),rejected=int((~accepted).sum()),
                    max_condition=float(z['conditions'].max()),clamp_count=int(z['clamp_count'].sum()),
                    disparity_update_l2=float(np.linalg.norm(z['disparity_after']-z['disparity_before']))))
        stage_checks.append(dict(arm=arm,BA_calls=len(events),strength_calls=sum(e['strength_active'] for e in events),
            jdsa_calls=sum(e['jdsa_active'] for e in events),phase_isolation=True))
        row=dict(arm=arm,status='COMPLETE',frames=64,keyframes=complete['keyframes'],runtime_seconds=complete['seconds'],
            peak_allocated_GiB=complete['peak_allocated_bytes']/1024**3,peak_reserved_GiB=complete['peak_reserved_bytes']/1024**3,
            negative_before_clamp_pixel_visits=sum(e['negative_before_clamp'] for e in events),floor_pixel_visits=sum(e['clamp_below_1e5'] for e in events),**metrics)
        rows.append(row);np.savez_compressed(output/f'{arm}_aligned.npz',rgb_ids=ids,**arr)
    by={r['arm']:r for r in rows if r['status']=='COMPLETE'}
    for r in by.values():
        for ref in ['BASE','A5']:
            r[f'ate_change_vs_{ref}_percent']=100*(r['ate_sim3_rmse']/by[ref]['ate_sim3_rmse']-1)
    pairs=[]
    for arm in by:
        if arm in ['BASE','A5']:continue
        ref='A5' if arm.startswith('A5_') else ('UNIDEPTH' if arm in {'UNIDEPTH_RANK','UNIDEPTH_UNIFORM'} else ('VDA_STREAM' if arm in {'VDA_TTA','VDA_UNIFORM'} else 'BASE'))
        a,b=set(kf[arm]),set(kf[ref]);pairs.append(dict(arm=arm,reference=ref,keyframe_jaccard=len(a&b)/len(a|b),
            delta_sim3_ate=by[arm]['ate_sim3_rmse']-by[ref]['ate_sim3_rmse'],delta_se3_ate=by[arm]['ate_se3_rmse']-by[ref]['ate_se3_rmse']))
    csvout(output/'ALL_ARM_METRICS.csv',rows);csvout(output/'PAIRED_COMPARISONS.csv',pairs)
    csvout(output/'BA_STAGE_CHECKS.csv',stage_checks)
    if aux:csvout(output/'JDSA_TIMELINE.csv',aux)
    (output/'KEYFRAME_IDS.json').write_text(json.dumps(kf,indent=2)+'\n')
    decision=dict(completed=len(by),planned=len(rows),replicates=1,windows=1,units='VIPER game units, not verified physical metres',
        conclusion='LOCAL_DEVELOPMENT_SCREEN_ONLY',no_promotion=True,
        limitations=['Single Train window and one seed; no generalization/significance claim',
        'Control trajectories vary with native floating-point reductions',
        'Replacement-model initialization also changes, so this is total replacement effect',
        'Auxiliary JDSA schedule is a concept transfer, not author-system reproduction',
        'Model-specific error ranks/TTA are not calibrated confidence or covariance',
        'Online module failures preserved; no trajectory GT used to tune parameters'])
    (output/'RESULTS.json').write_text(json.dumps(dict(results=rows,decision=decision),indent=2)+'\n')
    names=list(by);x=np.arange(len(names));fig,axes=plt.subplots(3,1,figsize=(12,10),sharex=True)
    for ax,key,label in zip(axes,['ate_sim3_rmse','ate_se3_rmse','raw_path_ratio'],['Sim3 ATE (game units)','SE3 ATE (game units)','Raw path / GT path']):
        vals=[by[a][key] for a in names];ax.bar(x,vals,color=['#616161' if a=='BASE' else '#18856f' if a=='A5' else '#4777b7' for a in names]);ax.set_ylabel(label);ax.grid(axis='y',alpha=.2)
        if key=='raw_path_ratio':ax.axhline(1,color='black',linestyle='--')
    axes[-1].set_xticks(x,names,rotation=40,ha='right');fig.suptitle('Sequential local module screen: one Train Day004 window, one seed')
    fig.tight_layout();fig.savefig(output/'MODULE_COMPARISON.png',dpi=160);fig.savefig(output/'MODULE_COMPARISON.pdf');plt.close(fig)
    groups=[['BASE','A5','UNIDEPTH','UNIDEPTH_RANK','UNIDEPTH_UNIFORM'],['BASE','A5','SPLAT_JDSA','A5_SPLAT_JDSA'],['BASE','A5','HI_GRID_JDSA','A5_HI_GRID_JDSA'],['BASE','A5','VDA_SINGLE','VDA_STREAM','VDA_TTA','VDA_UNIFORM']]
    fig,axes=plt.subplots(2,2,figsize=(13,10));gp=truth[:,:3,3];dims=np.argsort(np.var(gp,axis=0))[-2:]
    for ax,group in zip(axes.ravel(),groups):
        ax.plot(gp[:,dims[0]],gp[:,dims[1]],'k--',label='GT')
        for arm in group:
            if arm not in arrays:continue
            p=arrays[arm]['aligned_positions'];ax.plot(p[:,dims[0]],p[:,dims[1]],label=arm,alpha=.9)
        ax.set_xlabel('Axis '+str(dims[0])+' (game units)');ax.set_ylabel('Axis '+str(dims[1])+' (game units)');ax.axis('equal');ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('One global Sim3 fit for each complete 64-frame trajectory');fig.tight_layout();fig.savefig(output/'MODULE_TRAJECTORIES.png',dpi=160);plt.close(fig)
    print(json.dumps(dict(results=rows,decision=decision),indent=2))
if __name__=='__main__':main()
