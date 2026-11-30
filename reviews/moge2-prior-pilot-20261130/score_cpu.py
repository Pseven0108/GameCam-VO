"""Three-arm matched online metrics; separate offline final64 scores."""
import json
import numpy as np
from common import ROOT,plan,read,write,sha,localpath,load,verify_lock,save_table


def main():
    if not (ROOT/'SCHEDULE_COMPLETE.json').exists():raise RuntimeError('Schedule incomplete;do not fabricate unstarted scores')
    if (ROOT/'results/SCORING_COMPLETE.json').exists():raise RuntimeError('Scores already sealed')
    p=plan();evaluation=load('reused_frozen_evaluator',localpath(p['sources']['evaluation']))
    pose_math=load('reused_pose_conversion',localpath(p['sources']['pose_math']))
    rows=[];resources=[];audits=[];gt_inputs=[]
    def metrics(poses,truth,ids):
        result,_=evaluation.evaluate(poses.astype(float),truth.astype(float),ids)
        adjacent=evaluation.rpe(poses[:,:3,3],poses[:,:3,:3],truth[:,:3,3],truth[:,:3,:3],np.arange(len(ids)),1)
        result.update({'adjacent_common_kf_raw_'+k:v for k,v in adjacent.items()})
        for offset in [1,15,60]:
            raw=evaluation.rpe(poses[:,:3,3],poses[:,:3,:3],truth[:,:3,3],truth[:,:3,:3],ids,offset)
            result.update({f'raw_rpe{offset}_'+k:v for k,v in raw.items()})
        result['absolute_log_path_error']=float(abs(np.log(result['raw_path_ratio'])))
        return result
    for w in p['windows']:
        gtp=localpath(w['data'])/'offline_gt.npz';gt_inputs.append(dict(path=str(gtp),sha256=sha(gtp)))
        manifest=read(localpath(w['data'])/'INPUT_MANIFEST.json')
        with np.load(gtp,allow_pickle=False) as data:
            truth=data['gt_c2w'].copy();ids=data['rgb_ids'].copy()
            if not np.array_equal(ids,[f['rgb_id'] for f in manifest['frames']]) or not np.array_equal(data['camera_ids'],ids-1):
                raise RuntimeError('GT/RGB mapping mismatch')
        records={}
        for arm in p['arms']:
            out=ROOT/'outputs'/(w['window']+'__'+arm+'_seed43_001')
            complete=read(out/'COMPLETE.json');seal=read(out/'ONLINE_SEAL.json')
            if seal['GT_read'] or seal['future_cache_reads'] or seal['final_BA_run'] or seal['filler_run']:
                raise RuntimeError('Invalid online seal')
            for filename,key in [('causal_emissions.npz','causal_emissions_sha256'),('frontend_state.npz','frontend_state_sha256')]:
                if sha(out/filename)!=seal[key]:raise RuntimeError('Sealed online state changed')
            if complete['trajectory_sha256']!=sha(out/'trajectory.npz'):raise RuntimeError('Trajectory drift')
            records[arm]={}
            for filename in ['causal_emissions.npz','frontend_state.npz','trajectory.npz']:
                with np.load(out/filename,allow_pickle=False) as data:records[arm][filename]={k:data[k].copy() for k in data.files}
            calls=[json.loads(line) for line in (out/'BA_CALLS.jsonl').read_text().splitlines()]
            if any(c['intervention']!='NONE_NATIVE_BA_UNCHANGED' or c['gamma_depth']!=.01 for c in calls):
                raise RuntimeError('Unexpected optimization intervention')
            reads=read(out/'CACHE_READ_AUDIT.json')
            if any(r['index']>r['current'] for r in reads):raise RuntimeError('Future tensor consumed')
            emitted=records[arm]['causal_emissions.npz']
            if (emitted['emitted_at']<emitted['timestamps']).any():raise RuntimeError('Pose emitted before source input')
            max_prior_error=0.
            state=records[arm]['frontend_state.npz']
            registry=read(ROOT/'CACHE_REGISTRY.json') if arm!='BASE' else None
            files={int(r['index']):r for r in registry[w['window']][arm]['frames']} if registry else None
            for position,index in enumerate(state['timestamps'].astype(int)):
                path=localpath(files[int(index)]['path']) if files else localpath(w['common_cache'])/'depth'/f'{index:05d}.npz'
                with np.load(path,allow_pickle=False) as data:depth=data['depth' if files else 'native_depth'][3::8,3::8]
                expected=np.divide(1.,depth,out=np.zeros_like(depth),where=depth>0)
                max_prior_error=max(max_prior_error,float(np.max(np.abs(expected-state['native_mono_disps'][position]))))
            if max_prior_error>1e-6:raise RuntimeError('Depth prior input overwritten or transformed')
            audits.append(dict(window=w['window'],environment=w['environment'],arm=arm,future_reads=0,GT_runtime_reads=0,
               native_BA_only=True,max_prior_disparity_error=max_prior_error,online_emissions=len(emitted['timestamps']),
               initialization_emission_delay=seal['bootstrap_emission_input'],native_calls=len(calls)))
            resources.append(complete)
        common={}
        for stage,filename in [('CAUSAL_EMITTED_COMMON_KF','causal_emissions.npz'),('FRONTEND_RETAINED_COMMON_KF','frontend_state.npz')]:
            timestamps=sorted(set.intersection(*[set(r[filename]['timestamps'].astype(int).tolist()) for r in records.values()]))
            times=np.asarray(timestamps,dtype=int)
            common[stage]=dict(timestamps=timestamps,frame_pair_intervals=np.diff(times).tolist(),points=len(times))
            for arm,record in records.items():
                data=record[filename];lookup={int(v):i for i,v in enumerate(data['timestamps'])};select=[lookup[v] for v in timestamps]
                if filename=='causal_emissions.npz':poses=data['c2w'][select]
                else:
                    rotations,centres=pose_math.camera_centres(data['poses_w2c'][select])
                    poses=np.repeat(np.eye(4)[None],len(select),axis=0);poses[:,:3,:3]=rotations;poses[:,:3,3]=centres
                row=dict(window=w['window'],environment=w['environment'],arm=arm,stage=stage,points=len(times))
                try:row.update(scored=True,**metrics(poses,truth[times],ids[times]))
                except ValueError as exc:row.update(scored=False,score_error=str(exc))
                rows.append(row)
        write(ROOT/'results'/(w['window']+'_COMMON_TIMESTAMPS.json'),common)
        for arm,record in records.items():
            data=record['trajectory.npz']
            if not np.array_equal(data['rgb_ids'],ids):raise RuntimeError('Final64 identity mismatch')
            row=dict(window=w['window'],environment=w['environment'],arm=arm,stage='OFFLINE_FINAL64',points=64)
            try:row.update(scored=True,**metrics(data['c2w'],truth,ids))
            except ValueError as exc:row.update(scored=False,score_error=str(exc))
            rows.append(row)
        print('SCORED',w['environment'],flush=True)
    primary=[r for r in rows if r['stage']=='CAUSAL_EMITTED_COMMON_KF']
    comparisons=[]
    for w in p['windows']:
        by={r['arm']:r for r in primary if r['window']==w['window']}
        if not all(r['scored'] for r in by.values()):
            comparisons.append(dict(window=w['window'],environment=w['environment'],scored=False));continue
        a,b,c=[by[key] for key in ['BASE','BASE_COMMON','MOGE_COMMON']]
        k='adjacent_common_kf_raw_translation_rmse';shape='ate_sim3_rmse'
        comparisons.append(dict(window=w['window'],environment=w['environment'],scored=True,points=c['points'],
           moge_beats_masked=c[k]<b[k],moge_not_worse_base=c[k]<=a[k],
           base_local=a[k],masked_local=b[k],moge_local=c[k],
           local_ratio_moge_vs_masked=c[k]/b[k],local_ratio_moge_vs_base=c[k]/a[k],
           shape_ratio_moge_vs_masked=c[shape]/b[shape],shape_ratio_moge_vs_base=c[shape]/a[shape],
           severe_degradation=any(c[key]>1.1*ref[key] for key in [k,shape] for ref in [a,b])))
    passed=all(r['scored'] for r in comparisons) and sum(r.get('moge_beats_masked',False) for r in comparisons)>=3 and sum(r.get('moge_not_worse_base',False) for r in comparisons)>=3 and not any(r.get('severe_degradation',True) for r in comparisons)
    save_table(ROOT/'results/ALL_METRICS.csv',rows);save_table(ROOT/'results/ONLINE_PRIMARY.csv',primary)
    save_table(ROOT/'results/RESOURCES.csv',resources);save_table(ROOT/'results/CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv',audits)
    verify_lock()
    write(ROOT/'results/GT_EVALUATION_INPUTS.json',gt_inputs)
    write(ROOT/'results/SCORING_COMPLETE.json',dict(status='COMPLETE',tracking_conditions=12,scored_rows=sum(r['scored'] for r in rows),
       total_metric_rows=len(rows),comparisons=comparisons,exploratory_gate_passed=bool(passed),
       native_BA_and_prior_audits_passed=len(audits),all_original_inputs_preserved=True,
       GT_only_in_CPU_scorer=True,seed_count=1,formal_generalization_established=False,end_to_end_realtime_established=False,remote_connections=0))
    print(json.dumps(read(ROOT/'results/SCORING_COMPLETE.json'),indent=2))


if __name__=='__main__':main()
