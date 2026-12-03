"""CPU scoring after the complete B1b and reference output seal; historical metric functions unchanged."""
import ast
import hashlib
import importlib.util
import json
import os
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath
import numpy as np
from scipy.spatial.transform import Rotation
from control import HERE,write
from protocol import ARMS,SEEDS,SEQUENCES,CANARY,LONG,PARENT,RANGE_HISTORY,SAFEP1,BUDGET,CONFLUENCE
SUPPORT_GROUPS = {
    'INTERSECTION_OF_ALL_FOUR_METHODS': ARMS,
    'INTERSECTION_OF_ALL_FIVE_METHODS': (PARENT, RANGE_HISTORY, *ARMS[1:]),
    'ORTHOGONAL_PARENT_BUDGET_SAFEP1_CONFLUENCE': (PARENT, BUDGET, SAFEP1, CONFLUENCE),
}
SCORING_ARMS = (*ARMS, RANGE_HISTORY, SAFEP1)

ROOT=HERE.parent.parent
CLEAN=HERE.parent/'CLEAN_LATEST_REALWORLD_E1_20261201'
V4=HERE.parent/'STAGE2B_V4_ROUTE2_CANARY_20261202'
R3=Path('D:/aaa/GameCam-VO-ONLINE-LOCAL-SCALE-20261130-R3')
VIPER_PATH=Path('D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/candidate/src/evaluation.py')
OUT=HERE/os.environ.get('B1_SCORING_OUTPUT','scoring')
STAGES=('online_keyframes','final_keyframes','final_full')

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def gate_seal():
    complete=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
    verified=json.loads((HERE/'POST_SEAL_INTEGRITY_VERIFICATION.json').read_text(encoding='utf-8'))
    assert complete['status']=='ALL52_DELIVERED_AND_VERIFIED' and len(complete['runs'])==52
    assert verified['status']=='PASS' and not verified['mismatches']
    assert sha(HERE/'PRE_GT_SEAL.json')==complete['seal_sha256']==verified['pre_GT_seal_sha256']
    assert len(complete['auxiliary'])==26
    assert len({(r['sequence'],r['arm'],r['seed']) for r in complete['runs']+complete['auxiliary']})==78
    assert json.loads((HERE/'PRE_GT_SEAL.json').read_text(encoding='utf-8'))['auxiliary_runs']==26
    for row in json.loads((HERE/'B1_FROZEN_SCORER_REFERENCE.json').read_text(encoding='utf-8'))['files'].values():
        assert sha(row['path'])==row['sha256']
    for name in ['FROZEN_SCORER_SHA256.json','ADDITIONAL_FROZEN_SCORER_HASHES.json']:
        for p,row in json.loads((HERE/name).read_text(encoding='utf-8'))['files'].items():
            assert Path(p).stat().st_size==row['bytes'] and sha(p)==row['sha256']
    return complete

def real_reference(meta,native_reference,load_trajectory,match_timestamps):
    seq=meta['sequence']
    if seq not in LONG:
        ref=native_reference(seq)
        assert len(ref['times'])==meta['frames']
        return ref
    # Only the new data routing differs: exact frozen RGB names, official
    # GT selector, and the historical one-to-one 0.1 s timestamp association.
    names=[PurePosixPath(r['member']) for r in meta['images']]
    times=np.array([float(p.stem) for p in names])
    gtname='traj_gt_fastlivo.txt' if seq=='downtown2' else 'traj_gt.txt'
    member=f'DROID-W/{seq}/{gtname}'
    cache=HERE/'post_seal/gt_cache'/seq/gtname;cache.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(ROOT/'datasets/DROID-W/archives/DROID-W.zip') as archive:
        blob=archive.read(member)
    if cache.exists():assert cache.read_bytes()==blob
    else:cache.write_bytes(blob)
    gt_times,gt=load_trajectory(cache)
    # The official GT logs can continue beyond the frozen RGB clip. Restrict
    # reference samples to the actual input time domain before the unchanged
    # strict matcher; never duplicate the endpoint prediction for outside GT.
    raw_gt_total=len(gt_times)
    overlap=(gt_times>=times[0]) & (gt_times<=times[-1])
    excluded_before=int((gt_times<times[0]).sum());excluded_after=int((gt_times>times[-1]).sum())
    gt_times=gt_times[overlap];gt=gt[overlap]
    association,errors=match_timestamps(gt_times,times,.1)
    valid=association>=0;idx=association[valid]
    assert valid.all(),(seq,'Historical GT admission requires all GT samples matched',int(valid.sum()),len(valid))
    pairs=[dict(rgb_index=int(k),rgb_timestamp=float(times[k]),gt_timestamp=float(gt_times[i]),
        gt_index=i,absolute_dt_s=float(errors[i]),rgb_file=names[k].name) for i,k in enumerate(idx)]
    return dict(times=times,gt=gt[valid],gt_rgb_indices=idx,association=pairs,gt_file=str(cache),
        tolerance=.1,gt_total=raw_gt_total,gt_correction='NONE',raw_gt_sha256=sha(cache),
        archive_member=member,GT_time_support='STRICT_FROZEN_RGB_TIME_INTERVAL',
        gt_samples_excluded_before_rgb=excluded_before,gt_samples_excluded_after_rgb=excluded_after)

def main():
    complete=gate_seal()
    assert not (OUT/'SCORING_COMPLETE.json').exists(),'Preserve an already completed scoring pass'
    sys.path.insert(0,str(CLEAN));sys.path.insert(0,str(ROOT))
    import score_part2
    import evaluate_canary
    import gamecam_vo.evaluation as real_eval
    from gamecam_vo.sync import match_timestamps
    legacy=module('stage2c_legacy_v4',V4/'score_stage2bv4.py')
    vip=module('stage2c_frozen_viper_evaluation',VIPER_PATH)
    csvwrite=legacy.csvwrite
    meta=json.loads((HERE/'INPUTS_FROZEN.json').read_text(encoding='utf-8'))
    byseq={r['sequence']:r for r in meta['sequences']}
    vmeta={r['window']:r for r in json.loads((R3/'PROTOCOL.json').read_text(encoding='utf-8'))['windows']}
    OUT.mkdir(exist_ok=True)
    dependencies=[CLEAN/'score_part2.py',CLEAN/'evaluate_canary.py',ROOT/'gamecam_vo/evaluation.py',
        ROOT/'gamecam_vo/geometry.py',ROOT/'gamecam_vo/sync.py',VIPER_PATH,V4/'score_stage2bv4.py']
    write(OUT/'SCORER_ADAPTATION_AUDIT.json',dict(status='HISTORICAL_FUNCTIONS_IMPORTED_UNMODIFIED',
        dependencies={str(p):sha(p) for p in dependencies},
        core_functions=['score_part2.metric','evaluate_canary.raw_rpe','gamecam_vo.evaluation.evaluate',
            'gamecam_vo.evaluation.fit_alignment','VIPER.evaluate','VIPER.fit_alignment','VIPER.rpe',
            'score_stage2bv4.quaternion_poses'],
        adaptations=['52-run primary matrix plus 26 sealed historical references, seed43','new Downtown GT routing using frozen RGB names',
            'new Downtown GT samples restricted to frozen RGB time interval before unchanged strict one-to-one matcher',
            'four primary, five historical-range comparison, and four factorial-method intersections','single-seed pilot with frozen B1a gates',
            'lazy NPZ pose-only reads; numeric pose data unchanged',
            'real aligned RPE at RGB and associated-GT lags 1/15 using unchanged global fit and relative-error function'],
        metric_function_edits=False,gate_threshold_relaxed=False,
        complete_seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),scorer_first_read_after_complete_seal=True,time=time.time()))
    predictions={};attempts={};coverage=[];run_dirs={}
    for r in complete['runs']+complete['auxiliary']:
        seq,arm,seed=r['sequence'],r['arm'],r['seed'];folder=Path(r['directory'])
        a=json.loads((folder/'attempt.json').read_text(encoding='utf-8'));assert a['status']=='COMPLETE'
        assert a['seed']==seed and a['sequence']==seq and a['arm']==arm
        m=byseq[seq];scene=folder/'outputs'/m['config']['scene']
        with np.load(folder/'telemetry/causal_emissions.npz',allow_pickle=False) as z:
            ts=z['timestamps'].copy();poses=z['c2w'].copy();emitted=z['emitted_at'].copy()
        assert np.all(ts<=emitted)
        with np.load(scene/'video.npz',allow_pickle=False) as z:
            fts=z['timestamps'].copy();fposes=z['poses'].copy()
        full=np.loadtxt(scene/'traj/est_poses_full.txt',ndmin=2)
        stages=[('online_keyframes',ts,poses),('final_keyframes',fts,fposes),
                ('final_full',full[:,0],legacy.quaternion_poses(full))]
        for stage,ids,pp in stages:
            ids=np.asarray(ids);assert np.all(ids==ids.astype(int))
            ids=ids.astype(int);pp=np.asarray(pp,float)
            assert pp.shape==(len(ids),4,4) and len(ids)>=3
            assert np.all(np.diff(ids)>0) and np.isfinite(pp).all() and ids.min()>=0 and ids.max()<m['frames']
            predictions[(seq,arm,seed,stage)]=(ids,pp)
            full_covered=stage=='final_full' and np.array_equal(ids,np.arange(m['frames']))
            coverage.append(dict(sequence=seq,method=arm,seed=seed,stage=stage,rows=len(ids),
                input_frames=m['frames'],pose_coverage=len(ids)/m['frames'],finite=True,
                unique_and_monotone=True,full_input_index_coverage=full_covered if stage=='final_full' else None))
            # Lightweight prediction-only TUM exports; original sealed files stay intact.
            q=Rotation.from_matrix(pp[:,:3,:3]).as_quat()
            path=OUT/'predictions'/f'{seq}__{arm}__s{seed}__{stage}.txt';path.parent.mkdir(exist_ok=True)
            np.savetxt(path,np.c_[ids,pp[:,:3,3],q],fmt='%.17g',header='input_frame tx ty tz qx qy qz qw; derived post-seal from unchanged prediction')
        attempts[(seq,arm,seed)]=a;run_dirs[(seq,arm,seed)]=folder
    csvwrite(OUT/'PREDICTION_COVERAGE_AUDIT.csv',coverage)
    refs={};gtfiles=[];rows=[]

    def score(seq,arm,seed,stage,ids,pp,support):
        m=byseq[seq];ref=refs[seq]
        if m['domain']=='real':
            result,detail=score_part2.metric(seq,arm,stage,ids,pp,ref)
            result.update(se3_ate_rmse=result['se3_ate_rmse_m'],sim3_ate_rmse=result['sim3_ate_rmse_m'],
                unit='m',path_ratio=result['raw_path_ratio'])
            # Retain the framework's aligned RPE too, without changing the
            # historical metric function or its raw lag-1/15 RPE fields.
            lookup={int(t):i for i,t in enumerate(ids)}
            selected=[(j,lookup[int(t)]) for j,t in enumerate(ref['gt_rgb_indices']) if int(t) in lookup]
            gi,pi=np.asarray(selected,int).T;gt=ref['gt'][gi];pred=pp[pi]
            aligned,alignment_details=real_eval.evaluate(np.arange(len(gt)),gt,np.arange(len(gt)),pred,tolerance=0,
                time_axis='frame_index',scale_status='external_depth_scaled' if 'SCALE' in arm or 'CLEAN' in arm else 'native_unscaled_output',unit='meter')
            for ar in aligned:
                mode=ar['alignment'].lower()
                assert ar['ATE_RMSE']==result[mode+'_ate_rmse_m']
                for key in ['RPE_translation_RMSE','RPE_rotation_RMSE_degrees','RotErr_RMSE_degrees']:
                    result['aligned_'+mode+'_'+key]=ar[key]
                fit=alignment_details['alignments'][ar['alignment']]
                rotation=np.asarray(fit['rotation'])
                estimated=pred.copy()
                estimated[:,:3,3]=fit['scale']*(pred[:,:3,3]@rotation.T)+np.asarray(fit['translation'])
                estimated[:,:3,:3]=rotation@pred[:,:3,:3]
                input_index={int(ref['gt_rgb_indices'][g]):i for i,g in enumerate(gi)}
                associated_index={int(g):i for i,g in enumerate(gi)}
                for lag in (1,15):
                    for time_axis,lookup in [('input_rgb',input_index),('associated_gt',associated_index)]:
                        lag_pairs=[(i,lookup[t+lag]) for t,i in lookup.items() if t+lag in lookup]
                        prefix=f'aligned_{mode}_rpe{lag}_{time_axis}_'
                        result.update({prefix+k:v for k,v in evaluate_canary.raw_rpe(gt,estimated,lag_pairs).items()})
        else:
            gt=ref['gt_c2w'][ids].astype(float);rgbids=ref['rgb_ids'][ids]
            result,detail=vip.evaluate(pp,gt,rgbids)
            result.update(se3_ate_rmse=result['ate_se3_rmse'],sim3_ate_rmse=result['ate_sim3_rmse'],
                alignment_scale=result['global_sim3_scale'],path_ratio=result['raw_path_ratio'],
                unit='game_units',gt_matched_pose_count=len(ids),predicted_pose_rows=len(ids))
            index={int(t):i for i,t in enumerate(ids)}
            for lag in (1,15):
                pairs=[(j,index[int(t)+lag]) for j,t in enumerate(ids) if int(t)+lag in index]
                for key,value in evaluate_canary.raw_rpe(gt,pp,pairs).items():
                    result[f'raw_rpe{lag}_input_rgb_'+key.replace('_m','_game_units')]=value
        a=attempts[(seq,arm,seed)]
        result.update(sequence=seq,method=arm,seed=seed,stage=stage,support=support,
            domain=m['domain'],input_frames=m['frames'],pose_coverage=len(ids)/m['frames'],
            runtime_seconds=a['elapsed_seconds'],wall_fps=m['frames']/a['elapsed_seconds'],
            peak_gpu_used_mib=a['peak_gpu_used_mib'],final_keyframe_count=a['validation']['final_keyframes'],
            online_first_release_count=a['validation']['online_first_releases'],
            canary_or_OOD=('VIPER' if m['domain']=='viper' else ('Canary_or_Static' if seq in CANARY else 'Target_Real')))
        if support in SUPPORT_GROUPS:result['common_methods']='|'.join(SUPPORT_GROUPS[support])
        return result

    for seq in SEQUENCES:
        m=byseq[seq]
        if m['domain']=='real':
            refs[seq]=real_reference(m,evaluate_canary.reference,real_eval.load_trajectory,match_timestamps)
            r=refs[seq];gtfiles.append(dict(sequence=seq,path=r['gt_file'],sha256=r['raw_gt_sha256'],
                input_frames=len(r['times']),gt_matched_rows=len(r['gt']),selector=r.get('archive_member',r['gt_file']),
                tolerance_seconds=r['tolerance'],correction=r['gt_correction'],
                raw_gt_rows=r['gt_total'],GT_time_support=r.get('GT_time_support','HISTORICAL_REFERENCE_UNCHANGED'),
                gt_samples_excluded_before_rgb=r.get('gt_samples_excluded_before_rgb',0),
                gt_samples_excluded_after_rgb=r.get('gt_samples_excluded_after_rgb',0)))
            csvwrite(OUT/'gt_associations'/f'{seq}.csv',r['association'])
        else:
            p=Path(vmeta[seq]['data'])/'offline_gt.npz'
            with np.load(p,allow_pickle=False) as z:refs[seq]={k:z[k].copy() for k in ('gt_c2w','rgb_ids')}
            gtfiles.append(dict(sequence=seq,path=str(p),sha256=sha(p),input_frames=m['frames']))
        for seed in SEEDS:
            for stage in STAGES:
                for arm in SCORING_ARMS:
                    ids,pp=predictions[(seq,arm,seed,stage)]
                    rows.append(score(seq,arm,seed,stage,ids,pp,'OWN_OUTPUT_SUPPORT'))
                for support, methods in SUPPORT_GROUPS.items():
                    shared=np.asarray(sorted(set.intersection(*(set(predictions[(seq,a,seed,stage)][0]) for a in methods))),int)
                    assert len(shared)>=3,(seq,seed,stage,support,'Insufficient common support')
                    for arm in methods:
                        ids,pp=predictions[(seq,arm,seed,stage)]
                        index={int(t):i for i,t in enumerate(ids)}
                        rows.append(score(seq,arm,seed,stage,shared,pp[[index[int(t)] for t in shared]],support))
        print('SCORED',seq,'seed43; own and three common-support groups',flush=True)
    own=[r for r in rows if r['support']=='OWN_OUTPUT_SUPPORT']
    assert len(own)==234 and len(rows)==741
    csvwrite(OUT/'ALL_TRAJECTORY_METRICS.csv',own)
    csvwrite(OUT/'COMMON_SUPPORT_METRICS.csv',[r for r in rows if r['support']=='INTERSECTION_OF_ALL_FOUR_METHODS'])
    csvwrite(OUT/'FIVE_METHOD_COMMON_SUPPORT.csv',[r for r in rows if r['support']=='INTERSECTION_OF_ALL_FIVE_METHODS'])
    csvwrite(OUT/'ORTHOGONAL_COMMON_SUPPORT.csv',[r for r in rows if r['support']=='ORTHOGONAL_PARENT_BUDGET_SAFEP1_CONFLUENCE'])
    csvwrite(OUT/'ALL_SUPPORTS_METRICS.csv',rows)
    import csv
    old_by={}
    for folder, methods in [('STAGE_B1_PRIOR_SCALE_20261203',(PARENT,RANGE_HISTORY)),
                            ('STAGE2C_STANDARD_ROBUSTNESS_20261202',(SAFEP1,))]:
        with (HERE.parent/folder/'scoring/ALL_TRAJECTORY_METRICS.csv').open(encoding='utf-8-sig',newline='') as f:
            old_by.update({(r['sequence'],r['method'],r['stage']):r for r in csv.DictReader(f)
                           if r['method'] in methods and int(r['seed'])==43 and r['sequence'] in SEQUENCES})
    errors=[];diffs=[];checked=0
    for r in own:
        key=(r['sequence'],r['method'],r['stage'])
        if r['seed']!=43 or key not in old_by:continue
        checked+=1;b=old_by[key]
        for field in ['se3_ate_rmse','sim3_ate_rmse','alignment_scale','path_ratio']+[k for k in b if k.startswith(('raw_rpe','rpe1_','rpe15_')) and k!='rpe_scale']:
            if field not in r:continue
            if b[field] in ('','None'):assert r[field] is None;continue
            try:value=float(b[field])
            except ValueError:continue
            actual=float(r[field]);delta=abs(actual-value);diffs.append(delta)
            if not np.isclose(actual,value,atol=1e-12,rtol=1e-10):errors.append(dict(key=key,field=field,old=value,new=actual))
    assert checked==117 and not errors,(checked,errors)
    write(OUT/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json',dict(status='PASS',rows=checked,numeric_fields=len(diffs),max_abs_difference=max(diffs),mismatches=errors))
    write(OUT/'SCORING_COMPLETE.json',dict(status='COMPLETE',runs=52,new_runs=39,reused_runs=13,own_support_trajectories=234,
        four_method_support_trajectories=156, five_method_support_trajectories=195, orthogonal_support_trajectories=156, auxiliary_reference_runs=26,ground_truth_files=gtfiles,scoring_after_complete52_seal=True,
        seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),historical_reproduction_rows=checked,time=time.time()))
    print('SCORING_ALL52_COMPLETE',len(rows),'rows, historical117 reproduced, maxdiff',max(diffs),flush=True)

if __name__=='__main__':main()
