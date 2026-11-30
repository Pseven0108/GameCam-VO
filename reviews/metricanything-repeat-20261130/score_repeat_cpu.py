"""Reuse the sealed evaluator; score all 24 terminal conditions, not selected successes."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json
import numpy as np
from scipy.spatial.transform import Rotation
from common import ROOT, plan, read, write, sha, localpath, load, verify_lock, save_table


def output(w,arm,seed):
    return ROOT/'outputs'/(w['window']+'__'+arm+'_seed'+str(seed)+'_001')


def export_pose(path,timestamps,rgb_ids,poses,emitted_at=None):
    quaternion=Rotation.from_matrix(poses[:,:3,:3]).as_quat()
    rows=[]
    for i,(stamp,rgb,pose,q) in enumerate(zip(timestamps,rgb_ids,poses,quaternion)):
        row=dict(timestamp=int(stamp),rgb_id=int(rgb),x=float(pose[0,3]),y=float(pose[1,3]),z=float(pose[2,3]),
            qx=float(q[0]),qy=float(q[1]),qz=float(q[2]),qw=float(q[3]))
        if emitted_at is not None:row['emitted_at']=int(emitted_at[i])
        rows.append(row)
    save_table(path,rows)


def compute_metrics(evaluation,poses,truth,ids):
    # Same metric calls and offset semantics as the parent score_cpu.py.
    result,_=evaluation.evaluate(poses.astype(float),truth.astype(float),ids)
    adjacent=evaluation.rpe(poses[:,:3,3],poses[:,:3,:3],truth[:,:3,3],truth[:,:3,:3],np.arange(len(ids)),1)
    result.update({'adjacent_common_kf_raw_'+key:value for key,value in adjacent.items()})
    for offset in [1,15,60]:
        raw=evaluation.rpe(poses[:,:3,3],poses[:,:3,:3],truth[:,:3,3],truth[:,:3,:3],ids,offset)
        result.update({f'raw_rpe{offset}_'+key:value for key,value in raw.items()})
    result['absolute_log_path_error']=float(abs(np.log(result['raw_path_ratio'])))
    return result


def independent_translation_rmse(poses,truth):
    errors=[]
    for i in range(len(poses)-1):
        a=poses[i,:3,:3].T@(poses[i+1,:3,3]-poses[i,:3,3])
        b=truth[i,:3,:3].T@(truth[i+1,:3,3]-truth[i,:3,3])
        errors.append(float(np.dot(a-b,a-b)))
    return float(np.sqrt(sum(errors)/len(errors)))


def main():
    terminal=read(ROOT/'SCHEDULE_COMPLETE.json')
    if terminal['tracking_conditions']!=24 or len(terminal['outcomes'])!=24:
        raise RuntimeError('All 24 terminal conditions required before any GT read')
    if (ROOT/'results/SCORING_COMPLETE.json').exists():raise RuntimeError('Scores already sealed')
    p=plan(); verify_lock()
    lock=read(ROOT/'EXECUTION_CODE_LOCK.json')
    assert sha(ROOT/'PROTOCOL.json')==lock['protocol_sha256']
    for row in lock['files']:assert sha(ROOT/row['path'])==row['sha256']
    evaluation=load('reused_frozen_evaluator',localpath(p['sources']['evaluation']))
    pose_math=load('reused_pose_conversion',localpath(p['sources']['pose_math']))
    all_rows=[];audits=[];resources=[];pairs=[];checks=[];gt_inputs=[];coverage=[]
    stage_files=[('CAUSAL_EMITTED_COMMON_KF','causal_emissions.npz'),('FRONTEND_RETAINED_COMMON_KF','frontend_state.npz')]
    registry=read(ROOT/'CACHE_REGISTRY.json')
    for w in p['windows']:
        manifest=read(localpath(w['data'])/'INPUT_MANIFEST.json')
        gt_path=localpath(w['data'])/'offline_gt.npz'
        gt_inputs.append(dict(path=str(gt_path),sha256=sha(gt_path)))
        with np.load(gt_path,allow_pickle=False) as d:
            truth=d['gt_c2w'].copy();ids=d['rgb_ids'].copy()
            assert np.array_equal(ids,[f['rgb_id'] for f in manifest['frames']])
            assert np.array_equal(d['camera_ids'],ids-1)
        for seed in p['seeds']:
            records={}; pair_audits={}
            for arm in p['arms']:
                out=output(w,arm,seed);status=read(out/'TERMINAL.json')['status']
                if status!='COMPLETE':
                    resources.append(dict(window=w['window'],environment=w['environment'],arm=arm,seed=seed,status=status))
                    continue
                complete=read(out/'COMPLETE.json');seal=read(out/'ONLINE_SEAL.json')
                assert complete['seed']==seed and not complete['GT_read'] and not complete['remote_connections']
                assert not seal['GT_read'] and not seal['future_cache_reads'] and not seal['final_BA_run'] and not seal['filler_run']
                for filename,key in [('causal_emissions.npz','causal_emissions_sha256'),('frontend_state.npz','frontend_state_sha256')]:
                    assert sha(out/filename)==seal[key]
                assert sha(out/'trajectory.npz')==complete['trajectory_sha256']
                records[arm]={}
                for filename in ['causal_emissions.npz','frontend_state.npz','trajectory.npz']:
                    with np.load(out/filename,allow_pickle=False) as data:records[arm][filename]={k:data[k].copy() for k in data.files}
                calls=[json.loads(line) for line in (out/'BA_CALLS.jsonl').read_text().splitlines()]
                assert calls and all(c['intervention']=='NONE_NATIVE_BA_UNCHANGED' and c['gamma_depth']==.01 and 'pre_update' in c for c in calls)
                assert all(r['index']<=r['current'] for r in read(out/'CACHE_READ_AUDIT.json'))
                state=records[arm]['frontend_state.npz'];max_error=0.
                by={int(r['index']):r for r in registry[w['window']]['frames']}
                for pos,index in enumerate(state['timestamps'].astype(int)):
                    path=localpath(by[index]['path']) if arm=='MA' else localpath(w['common_cache'])/'depth'/f'{index:05d}.npz'
                    field='depth' if arm=='MA' else 'native_depth'
                    if arm=='MA':assert by[index]['maximum_input_index']==index and by[index]['rgb_id']==int(ids[index])
                    with np.load(path,allow_pickle=False) as d:depth=d[field][3::8,3::8]
                    expected=np.divide(1.,depth,out=np.zeros_like(depth),where=depth>0)
                    max_error=max(max_error,float(np.max(np.abs(expected-state['native_mono_disps'][pos]))))
                assert max_error<=1e-6
                emitted=records[arm]['causal_emissions.npz'];delays=emitted['emitted_at']-emitted['timestamps']
                assert np.all(delays>=0)
                audit=dict(window=w['window'],environment=w['environment'],arm=arm,seed=seed,
                    online_emissions=len(emitted['timestamps']),initialization_input=seal['bootstrap_emission_input'],
                    mean_emission_delay=float(delays.mean()),max_emission_delay=int(delays.max()),
                    max_prior_disparity_error=max_error,future_reads=0,runtime_GT_reads=0,native_BA_only=True,native_calls=len(calls))
                audits.append(audit);pair_audits[arm]=audit;resources.append(complete)
                export_pose(ROOT/'trajectory_exports'/(out.name+'_online.csv'),emitted['timestamps'],emitted['rgb_ids'],emitted['c2w'],emitted['emitted_at'])
                final=records[arm]['trajectory.npz'];assert np.array_equal(final['rgb_ids'],ids)
                export_pose(ROOT/'trajectory_exports'/(out.name+'_final64.csv'),np.arange(64),ids,final['c2w'])
                row=dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm,stage='OFFLINE_FINAL64',points=64)
                try:row.update(scored=True,**compute_metrics(evaluation,final['c2w'],truth,ids))
                except ValueError as error:row.update(scored=False,score_error=str(error))
                all_rows.append(row)
            for arm in set(p['arms'])-set(records):
                all_rows.append(dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm,stage='OFFLINE_FINAL64',points=0,scored=False,score_error='Algorithm failure'))
            common_info={}
            for stage,filename in stage_files:
                times=np.asarray(sorted(set.intersection(*[set(r[filename]['timestamps'].astype(int)) for r in records.values()])),dtype=int) if len(records)==2 else np.array([],dtype=int)
                common_info[stage]=dict(timestamps=times.tolist(),frame_pair_intervals=np.diff(times).tolist(),points=len(times))
                for arm in p['arms']:
                    row=dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm,stage=stage,points=len(times))
                    if len(records)!=2 or len(times)<3:
                        row.update(scored=False,score_error='Missing paired trajectory or insufficient common emissions')
                    else:
                        data=records[arm][filename];lookup={int(t):i for i,t in enumerate(data['timestamps'])}
                        select=[lookup[int(t)] for t in times]
                        if filename=='causal_emissions.npz':poses=data['c2w'][select]
                        else:
                            rotations,centres=pose_math.camera_centres(data['poses_w2c'][select])
                            poses=np.repeat(np.eye(4)[None],len(times),axis=0);poses[:,:3,:3]=rotations;poses[:,:3,3]=centres
                        try:
                            row.update(scored=True,**compute_metrics(evaluation,poses,truth[times],ids[times]))
                            if stage=='CAUSAL_EMITTED_COMMON_KF':
                                independent=independent_translation_rmse(poses,truth[times])
                                assert abs(independent-row['adjacent_common_kf_raw_translation_rmse'])<1e-10
                                checks.append(dict(window=w['window'],seed=seed,arm=arm,independent_rmse=independent))
                        except ValueError as error:row.update(scored=False,score_error=str(error))
                    all_rows.append(row)
            write(ROOT/'results'/(w['window']+'_seed'+str(seed)+'_COMMON_TIMESTAMPS.json'),common_info)
            current=[r for r in all_rows if r['window']==w['window'] and r['seed']==seed]
            online={r['arm']:r for r in current if r['stage']=='CAUSAL_EMITTED_COMMON_KF'}
            offline={r['arm']:r for r in current if r['stage']=='OFFLINE_FINAL64'}
            pair=dict(window=w['window'],environment=w['environment'],seed=seed,scored=False)
            if len(records)==2:
                receipts=[read(output(w,a,seed)/'SEED_RECEIPT.json') for a in p['arms']]
                assert receipts[0]==receipts[1]
                pair['paired_initial_RNG_exact']=True
            if all(r.get('scored') for r in [*online.values(),*offline.values()]):
                base,ma=online['BASE'],online['MA'];bo,mo=offline['BASE'],offline['MA']
                b=base['adjacent_common_kf_raw_translation_rmse'];a=ma['adjacent_common_kf_raw_translation_rmse']
                if b<=1e-12:raise RuntimeError('Near-zero primary baseline; cannot silently compute percentage')
                protected=[('online_sim3_ate',base['ate_sim3_rmse'],ma['ate_sim3_rmse']),('offline_se3_ate',bo['ate_se3_rmse'],mo['ate_se3_rmse']),('offline_raw_rpe15',bo['raw_rpe15_translation_rmse'],mo['raw_rpe15_translation_rmse'])]
                reasons=[name for name,bv,av in protected if av>1.1*bv and av-bv>1e-12]
                emission_ratio=pair_audits['MA']['online_emissions']/pair_audits['BASE']['online_emissions']
                pair.update(scored=True,common_keyframes=base['points'],base_local_rmse=b,ma_local_rmse=a,improvement_fraction=1-a/b,
                    protected_regression_over_10_percent=bool(reasons),protected_regression_metrics=';'.join(reasons),
                    emission_coverage_ratio=emission_ratio,coverage_pass=emission_ratio>=.9,
                    base_online_sim3=base['ate_sim3_rmse'],ma_online_sim3=ma['ate_sim3_rmse'],
                    base_final_se3=bo['ate_se3_rmse'],ma_final_se3=mo['ate_se3_rmse'],
                    base_final_raw_rpe15=bo['raw_rpe15_translation_rmse'],ma_final_raw_rpe15=mo['raw_rpe15_translation_rmse'])
            pairs.append(pair)
            print('SCORED',w['environment'],seed,flush=True)
    gates=[]
    for w in p['windows']:
        group=[r for r in pairs if r['window']==w['window']]
        good=all(r['scored'] for r in group)
        changes=[r['improvement_fraction'] for r in group if r['scored']]
        safe=good and not any(r['protected_regression_over_10_percent'] or not r['coverage_pass'] for r in group)
        positive=sum(v>0 for v in changes);five=sum(v>=.05 for v in changes)
        median=float(np.median(changes)) if changes else None
        benefit=(good and positive==3 and median>=.2) if w['environment']=='Day' else (good and five>=2 and median>=.05) if w['environment']=='Rain' else None
        gates.append(dict(window=w['window'],environment=w['environment'],scored_pairs=len(changes),planned_pairs=3,
            positive_seeds=positive,at_least_5_percent_seeds=five,median_improvement_fraction=median,
            protected_and_coverage_pass=safe,benefit_reproduced=benefit,
            eligible_for_further_research=(bool(benefit and safe) if benefit is not None else False),
            role='benefit_repeatability' if benefit is not None else 'negative_control'))
    save_table(ROOT/'results/ALL_METRICS.csv',all_rows)
    save_table(ROOT/'results/ONLINE_PRIMARY.csv',[r for r in all_rows if r['stage']=='CAUSAL_EMITTED_COMMON_KF'])
    save_table(ROOT/'results/PAIRED_NEW_SEEDS.csv',pairs)
    save_table(ROOT/'results/ENVIRONMENT_GATES.csv',gates)
    save_table(ROOT/'results/CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv',audits)
    save_table(ROOT/'results/RESOURCES.csv',resources)
    write(ROOT/'results/GT_EVALUATION_INPUTS.json',gt_inputs)
    verify_lock()
    write(ROOT/'results/INDEPENDENT_REVIEW_CHECK.json',dict(status='PASS',independent_online_RMSE_checks=checks,
        all_paired_initial_RNG_exact=all(r.get('paired_initial_RNG_exact',False) for r in pairs if r['scored']),additional_GPU_runs=0))
    write(ROOT/'results/SCORING_COMPLETE.json',dict(status='COMPLETE',tracking_conditions=24,completed=terminal['completed'],algorithm_failures=terminal['algorithm_failures'],
        new_seeds=p['seeds'],historical_seed43_in_gate=False,metric_rows=len(all_rows),scored_rows=sum(r['scored'] for r in all_rows),
        online_and_native_prior_audits=len(audits),environment_gates=gates,GT_only_in_CPU_scorer=True,
        original_pilot_gate_changed=False,acceptance_module_implemented=False,held_out_stage_started=False,remote_connections=0))
    print('SCORING_COMPLETE',len(all_rows),len(checks),flush=True)


if __name__=='__main__':main()
