"""Offline-only new-vs-sealed comparisons; no GPU/model imports."""
import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.stats import t as student_t
from common import ROOT,TASK,sha,put,csvout
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate

LABELS={'BASE':'ORIGINAL','A5':'A5','A5_HI_GRID_JDSA':'A5_GRID5'}

def native_positions(z):
    pose=z['poses_w2c'].astype(np.float64)
    R=Rotation.from_quat(pose[:,3:]).as_matrix()
    return -(R.transpose(0,2,1)@pose[:,:3,None])[:,:,0]

def main():
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text())
    complete=json.loads((TASK/'reports/SCHEDULE_COMPLETE.json').read_text())
    assert complete['success']==12 and complete['automatic_retries']==0
    out=TASK/'evaluation/final';out.mkdir(exist_ok=False)
    runs=[]
    for ref in protocol['references']:
        runs.append(dict(**ref,label=LABELS[ref['arm']],reused=True))
    for spec in protocol['schedule']:
        runs.append(dict(**spec,folder=str(TASK/'outputs'/spec['run_id']),label='A5_GRID2',reused=False,
                         runtime_policy='Uniform bounded allocator',published_source='current study'))
    rows=[];stages=[];aux=[];segments=[];rngs={};configs={};keys={};diag=[];arrays={}
    for spec in runs:
        folder=Path(spec['folder']);w=next(x for x in protocol['windows'] if x['window']==spec['window'])
        receipt=json.loads((folder/'COMPLETE.json').read_text())
        assert receipt['status']=='COMPLETE' and receipt['frames']==64
        assert receipt['seed']==spec['seed'] and receipt['arm']==spec['arm']
        assert sha(folder/'trajectory.npz')==receipt['trajectory_sha256']
        with np.load(Path(w['data_root'])/'offline_gt.npz',allow_pickle=False) as z:
            truth=z['gt_c2w'].astype(np.float64);ids=z['rgb_ids'].copy()
            np.testing.assert_array_equal(z['camera_ids'],ids-1)
        with np.load(folder/'trajectory.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['rgb_ids'],ids);pred=z['c2w'].astype(np.float64)
        metrics,arr=evaluate(pred,truth,ids)
        metrics['raw_scale_log_error']=abs(math.log(metrics['raw_path_ratio']))
        sid=f"{spec['window']}__{spec['label']}_seed{spec['seed']}"
        np.savez_compressed(out/(sid+'_aligned.npz'),rgb_ids=ids,**arr)
        arrays[sid]=arr
        events=[json.loads(x) for x in (folder/'BA_CALLS.jsonl').read_text().splitlines() if x.strip()]
        required={'INITIALIZATION','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
        assert required.issubset({e['stage'] for e in events})
        assert not any((e['strength_active'] or e['jdsa_active']) and e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA' for e in events)
        assert any(e['strength_active'] for e in events)==(spec['label']!='ORIGINAL')
        assert any(e['jdsa_active'] for e in events)==('GRID' in spec['label'])
        assert all(e['gamma_depth']==.01 for e in events)
        seed=json.loads((folder/'SEED_RECEIPT.json').read_text());assert seed['seed']==spec['seed']
        block=(spec['window'],spec['seed'])
        checkkeys=['python_state_sha256','numpy_state_sha256','torch_cpu_state_sha256','torch_cuda_state_sha256','cudnn_deterministic','cudnn_benchmark']
        current={k:seed[k] for k in checkkeys}
        if block in rngs:assert rngs[block]==current,'Unpaired initial RNG state'
        rngs[block]=current
        import yaml
        config=yaml.safe_load((folder/'native_config.yaml').read_text())
        config['data']['output']='NORMALIZED';config['setup_seed']='PAIRED'
        if spec['window'] in configs:assert configs[spec['window']]==config,'Configuration mismatch beyond grid'
        configs[spec['window']]=config
        with np.load(folder/'keyframe_state.npz',allow_pickle=False) as z:
            ts=z['timestamps'].astype(int);np.testing.assert_array_equal(ts,z['timestamps'])
            kp=native_positions(z)
        keys[sid]=(ids[0]+ts).tolist()
        gtlen=float(np.linalg.norm(np.diff(truth[ts,:3,3],axis=0),axis=1).sum())
        postlen=float(np.linalg.norm(np.diff(kp,axis=0),axis=1).sum())
        with np.load(folder/'frontend_state.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamps'],ts);fp=native_positions(z)
        frontlen=float(np.linalg.norm(np.diff(fp,axis=0),axis=1).sum())
        fillerlen=float(np.linalg.norm(np.diff(pred[ts,:3,3],axis=0),axis=1).sum())
        stages.append(dict(id=sid,window=spec['window'],environment=w['environment'],label=spec['label'],seed=spec['seed'],
                           retained_keyframes=len(ts),frontend_kf_path_ratio=frontlen/gtlen,post_final_kf_path_ratio=postlen/gtlen,
                           filler_same_kf_path_ratio=fillerlen/gtlen,BA_calls=len(events),
                           jdsa_calls=sum(e['jdsa_active'] for e in events),phase_isolation=True))
        last=None
        for p in sorted((folder/'module_evidence').glob('jdsa_*.npz')):
            with np.load(p,allow_pickle=False) as z:
                nparams=4 if spec['label']=='A5_GRID2' else 25
                assert z['parameters_after'].shape[1]==nparams
                accepted=z['accepted'].astype(bool)
                assert np.isfinite(z['disparity_after']).all()
                np.testing.assert_array_equal(z['disparity_before'][~accepted],z['disparity_after'][~accepted])
                assert not (z['disparity_after'][accepted]<1e-5).any()
                last={k:z[k].copy() for k in ['parameters_after','conditions','accepted','raw_prior','source_timestamps']}
                aux.append(dict(id=sid,window=spec['window'],environment=w['environment'],label=spec['label'],seed=spec['seed'],file=p.name,
                                grid_parameters=nparams,sources=len(accepted),accepted=int(accepted.sum()),
                                condition_max=float(z['conditions'].max()),clamp_pixels=int(z['clamp_count'].sum()),
                                scale_min=float(z['parameters_after'].min()),scale_max=float(z['parameters_after'].max()),
                                scale_median=float(np.median(z['parameters_after']))))
        if not spec['reused']:
            d=TASK/'reports/diagnostics'/spec['run_id']
            observation=json.loads((d/'RECEIPT.json').read_text());assert observation['status']=='COMPLETE'
            assert observation['fraction']==.8 and observation['allocator']==protocol['allocator']
            before=set((d/'DMESG_BEFORE.txt').read_text().splitlines())
            new=[x for x in (d/'DMESG_AFTER.txt').read_text().splitlines() if 'dxgkio_make_resident: Ioctl failed: -12' in x and x not in before]
            diag.append(dict(id=sid,allocator=observation['allocator'],fraction=.8,new_residency_warnings=len(new),status='COMPLETE'))
        row=dict(id=sid,window=spec['window'],environment=w['environment'],label=spec['label'],seed=spec['seed'],
                 run_id=spec['run_id'],folder=str(folder),reused=spec['reused'],runtime_policy=spec['runtime_policy'],
                 frames=64,keyframes=receipt['keyframes'],runtime_seconds=receipt['seconds'],
                 peak_allocated_GiB=receipt['peak_allocated_bytes']/1024**3,
                 peak_reserved_GiB=receipt['peak_reserved_bytes']/1024**3,
                 negative_pixel_visits=sum(e['negative_before_clamp'] for e in events),
                 floor_pixel_visits=sum(e['clamp_below_1e5'] for e in events),
                 final_aux_scale_median=float(np.median(last['parameters_after'])) if last else None,
                 final_aux_scale_range=float(np.ptp(last['parameters_after'])) if last else None,**metrics)
        rows.append(row)
        for offset in [16,32]:
            for i in range(64-offset):
                gt=float(np.linalg.norm(truth[i+offset,:3,3]-truth[i,:3,3]))
                estimate=float(np.linalg.norm(pred[i+offset,:3,3]-pred[i,:3,3]))
                segments.append(dict(id=sid,window=spec['window'],environment=w['environment'],label=spec['label'],seed=spec['seed'],
                                     offset=offset,rgb_start=int(ids[i]),rgb_end=int(ids[i+offset]),gt_displacement=gt,
                                     raw_displacement=estimate,ratio=estimate/gt if gt>1e-8 else None))
    assert len(rows)==48 and len({r['id'] for r in rows})==48
    by={(r['window'],r['seed'],r['label']):r for r in rows}
    metrics=['ate_sim3_rmse','ate_se3_rmse','raw_path_ratio','raw_scale_log_error','ate_sim3_percent_gt_path',
             'rpe1_translation_rmse','rpe15_translation_rmse','rpe15_rotation_rmse_deg','runtime_seconds','keyframes']
    summaries=[];pairs=[];pairsummary=[]
    for w in protocol['windows']:
        for label in ['ORIGINAL','A5','A5_GRID5','A5_GRID2']:
            group=[r for r in rows if r['window']==w['window'] and r['label']==label]
            assert len(group)==3
            s=dict(window=w['window'],environment=w['environment'],label=label,n=3)
            for m in metrics:
                x=np.array([r[m] for r in group]);s[m+'_mean']=float(x.mean());s[m+'_sd']=float(x.std(ddof=1))
            summaries.append(s)
        for reference in ['A5_GRID5','A5','ORIGINAL']:
            group=[]
            for seed in [43,44,45]:
                a=by[w['window'],seed,'A5_GRID2'];b=by[w['window'],seed,reference]
                k1,k0=set(keys[a['id']]),set(keys[b['id']])
                r=dict(window=w['window'],environment=w['environment'],seed=seed,candidate='A5_GRID2',reference=reference,
                       keyframe_jaccard=len(k1&k0)/len(k1|k0))
                for m in metrics:r['delta_'+m]=a[m]-b[m]
                r['percent_sim3']=100*(a['ate_sim3_rmse']/b['ate_sim3_rmse']-1)
                group.append(r);pairs.append(r)
            summary=dict(window=w['window'],environment=w['environment'],reference=reference,n=3,
                         shape_wins=sum(r['delta_ate_sim3_rmse']<0 for r in group))
            for m in ['delta_'+m for m in metrics]+['percent_sim3']:
                x=np.asarray([r[m] for r in group]);mean=float(x.mean());sd=float(x.std(ddof=1))
                half=float(student_t.ppf(.975,2)*sd/np.sqrt(3))
                summary['mean_'+m]=mean;summary['sd_'+m]=sd;summary['ci95_low_'+m]=mean-half;summary['ci95_high_'+m]=mean+half
            summary['joint_screen']=bool(summary['shape_wins']>=2 and summary['mean_delta_ate_sim3_rmse']<0 and
                                          summary['mean_delta_ate_se3_rmse']<=0 and summary['mean_delta_raw_scale_log_error']<=0)
            pairsummary.append(summary)
    csvout(out/'ALL_48_RUN_METRICS.csv',rows);csvout(out/'WINDOW_SUMMARY.csv',summaries)
    csvout(out/'PAIRED_SEED_COMPARISONS.csv',pairs);csvout(out/'PAIRED_WINDOW_SUMMARY.csv',pairsummary)
    csvout(out/'BA_STAGE_COMPARISON.csv',stages);csvout(out/'JDSA_EVENT_DIAGNOSTICS.csv',aux)
    csvout(out/'RAW_SEGMENT_DISPLACEMENTS.csv',segments);csvout(out/'NEW_RUN_RUNTIME_DIAGNOSTICS.csv',diag)
    put(out/'KEYFRAME_IDS.json',keys)
    put(out/'RESULTS.json',dict(planned_new=12,completed_new=12,reused=36,scored=48,rows=rows,summaries=summaries,
                               pair_summaries=pairsummary,new_residency_warnings=sum(x['new_residency_warnings'] for x in diag),
                               automatic_retries=0,server_connections=0,all_windows_previously_observed=True))
    print(json.dumps(dict(new=12,reused=36,scored=48,summary=[{k:r[k] for k in ['environment','label','ate_sim3_rmse_mean','ate_se3_rmse_mean','raw_path_ratio_mean']} for r in summaries]),indent=2),flush=True)

if __name__=='__main__':main()
