"""Audit observation information and frozen-motion scalar actions on CPU.

This never runs or modifies SLAM. The native BA response is NOT approximated
as a validated pose update: s*v is an explicitly labelled information probe.
"""
import csv
import json
import sys
from collections import Counter
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.stats import spearmanr
from common import ROOT, HISTORY, read, write, sha, load, table
from audit_math import motion_statistics, bounded_scale, grade, cost


def main():
    if (ROOT/'results/COMPLETE.json').exists():
        raise RuntimeError('Audit already sealed; preserve results')
    if read(ROOT/'results/CPU_TESTS.json')['status'] != 'PASS':
        raise RuntimeError('Missing math checks')
    protocol = read(HISTORY/'PROTOCOL.json')
    with (HISTORY/'deliveries/expanded/SHA256_MANIFEST.csv').open(encoding='utf-8-sig', newline='') as handle:
        manifest = list(csv.DictReader(handle))
    published = {str((HISTORY/r['path']).resolve()).casefold():r['sha256'] for r in manifest}
    for row in read(HISTORY/'deliveries/expanded/LOCAL_DENSE_EVIDENCE_MANIFEST.json')['files']:
        published[str(__import__('pathlib').Path(row['path']).resolve()).casefold()] = row['sha256']
    original = {str(__import__('pathlib').Path(r['path']).resolve()).casefold():r['sha256'] for r in read(HISTORY/'INPUT_LOCK.json')['files']}
    inputs = {}

    def protect(path, kind='sealed'):
        path = __import__('pathlib').Path(path)
        key = str(path.resolve()).casefold()
        if key not in inputs:
            value = sha(path)
            expected = published.get(key) if kind == 'sealed' else original.get(key)
            if kind != 'new_GT' and (expected is None or value != expected):
                raise RuntimeError('Sealed input missing/hash mismatch: ' + str(path))
            inputs[key] = dict(path=str(path), sha256=value, historical_hash_verified=expected == value, kind=kind)
        return path

    protect(HISTORY/'PROTOCOL.json')
    geometry = load('reused_audit_scale_math', protect(protocol['reuse']['scale_math'], 'asset'))
    state_math = load('reused_audit_scale_state', protect(HISTORY/'scale_state.py'))
    evaluator = load('reused_audit_frozen_metrics', protect(protocol['reuse']['evaluation'], 'asset'))
    protect(HISTORY/'online_controller.py')
    protect(HISTORY/'run_native.py')
    baseline_metrics = list(csv.DictReader(protect(HISTORY/'results/ALL_METRICS.csv').open(encoding='utf-8-sig')))
    cases, actions, events, calibrations, compatibility, integrity = [], [], [], [], [], []
    skip = Counter()
    maximum_inverse_error = 0.
    maximum_direct_cost_error = 0.
    settings = protocol['scale']

    def relation(poses, times, truth, source_position, target_position):
        rotations, centres = geometry.camera_centres(poses)
        a, b = int(times[source_position]), int(times[target_position])
        v = rotations[source_position].T @ (centres[target_position]-centres[source_position])
        g = truth[a,:3,:3].T @ (truth[b,:3,3]-truth[a,:3,3])
        return a, b, v, g, motion_statistics(v,g)

    for window in protocol['windows']:
        name, environment = window['window'], window['environment']
        run = HISTORY/'outputs'/(name+'__BASE_seed43_001')
        gt_path = protect(__import__('pathlib').Path(window['data'])/'offline_gt.npz', 'new_GT')
        data_manifest = read(protect(__import__('pathlib').Path(window['data'])/'INPUT_MANIFEST.json', 'asset'))
        with np.load(gt_path, allow_pickle=False) as data:
            truth, rgb_ids = data['gt_c2w'].copy(), data['rgb_ids'].copy()
            if not np.array_equal(rgb_ids-1, data['camera_ids']) or not np.array_equal(rgb_ids, [f['rgb_id'] for f in data_manifest['frames']]):
                raise RuntimeError('Camera/RGB identity mismatch')
        with np.load(protect(run/'trajectory.npz'),allow_pickle=False) as data:
            full = data['c2w'].copy()
        reproduced, _ = evaluator.evaluate(full,truth,rgb_ids)
        raw = evaluator.rpe(full[:,:3,3],full[:,:3,:3],truth[:,:3,3],truth[:,:3,:3],rgb_ids,15)
        old = next(r for r in baseline_metrics if r['window']==name and r['arm']=='BASE' and r['stage']=='OFFLINE_FINAL64')
        differences = [abs(reproduced[k]-float(old[k])) for k in ['ate_sim3_rmse','ate_se3_rmse']]
        differences.append(abs(raw['translation_rmse']-float(old['raw_rpe15_translation_rmse'])))
        if max(differences) > 1e-8:
            raise RuntimeError('GT/frozen evaluator differs from the published scores')
        compatibility.append(dict(environment=environment, max_original_metric_difference=max(differences)))
        cache = {}
        seen = {'LATEST_SETTLED':set(), 'NEXT_RETAINED_OUTPUT':set()}
        calibration = None
        for path in sorted((run/'observations').glob('*.json')):
            event = read(protect(path))
            with np.load(protect(path.with_suffix('.npz')),allow_pickle=False) as data:
                snap = {k:data[k].copy() for k in data.files}
            times = snap['timestamps'].astype(int)
            current = int(event['input_timestamp'])
            if int(times.max()) >= current or not np.all(np.diff(times)>0):
                raise RuntimeError('Noncausal observation snapshot')
            # Matrix inversion provides an independent w2c->c2w check.
            poses = snap['poses_w2c']
            rotation, centre = geometry.camera_centres(poses)
            matrix = np.repeat(np.eye(4)[None],len(times),axis=0)
            matrix[:,:3,:3] = Rotation.from_quat(poses[:,3:]).as_matrix()
            matrix[:,:3,3] = poses[:,:3]
            inverse = np.linalg.inv(matrix)
            inverse_error = max(float(np.max(np.abs(inverse[:,:3,3]-centre))),float(np.max(np.abs(inverse[:,:3,:3]-rotation))))
            maximum_inverse_error = max(maximum_inverse_error,inverse_error)
            if inverse_error > 1e-8:
                raise RuntimeError('Pose convention/inverse discrepancy')
            estimate, uni_rows, _, valid = geometry.estimate_scale(snap['disps'],snap['unidepth'],snap['geometry_support'],times,protocol['geometry_support'])
            if estimate['status'] != event['observation']['status']:
                raise RuntimeError('Sealed observation admission mismatch')
            replay_error = abs(estimate['log_scale']-event['observation']['log_scale']) if estimate['status']=='ESTIMATED' else 0.
            if replay_error > 1e-5:
                raise RuntimeError('Scale observation numerical replay mismatch')
            metric_depth = []
            for stamp in times:
                stamp = int(stamp)
                if stamp not in cache:
                    cached = protect(__import__('pathlib').Path(window['common_cache'])/'depth'/f'{stamp:05d}.npz','asset')
                    with np.load(cached,allow_pickle=False) as data:
                        cache[stamp] = data['native_depth'][3::8,3::8].copy()
                metric_depth.append(cache[stamp])
            metric_estimate, metric_rows, _, _ = geometry.estimate_scale(snap['disps'],np.asarray(metric_depth),snap['geometry_support'],times,protocol['geometry_support'])
            fit = {}
            for label, rows, mode in [('uni_shared',uni_rows,'SHARED_SCALE'),('uni_temporal',uni_rows,'TEMPORAL_SCALE'),('metric_shared',metric_rows,'SHARED_SCALE')]:
                try:
                    fit[label] = state_math.fit_log_scales(times,rows,mode,settings)
                except RuntimeError:
                    fit[label] = None
                    skip['state_solver_failed_'+label] += 1
            by_uni = {int(row['index']):row for row in uni_rows}
            if calibration is None:
                stats = [relation(poses,times,truth,i,i+1)[-1] for i in range(len(times)-1)]
                stats = [s for s in stats if s is not None]
                pooled = sum(s['b'] for s in stats)/sum(s['a'] for s in stats) if stats else 0.
                raw0 = estimate.get('log_scale')
                available = bool(pooled>0 and raw0 is not None)
                calibration = dict(window=name,environment=environment,input_timestamp=current,
                      last_training_timestamp=int(times[-1]), vector_oracle_scale=pooled,
                      raw_initial_observation=raw0, offset=np.log(pooled)-raw0 if available else None,
                      available=available, uses_GT=True, deployable=False)
                calibrations.append(calibration)
            events.append(dict(window=name,environment=environment,input_timestamp=current,maximum_observed_timestamp=int(times.max()),
                event_id=event['event'],replay_log_error=replay_error,
                unidepth_log_scale=estimate.get('log_scale'),metric3d_log_scale=metric_estimate.get('log_scale'),
                geometry_support_fraction=float(snap['geometry_support'].mean()),
                uni_admitted_frames=sum(r['admitted'] for r in uni_rows),metric_admitted_frames=sum(r['admitted'] for r in metric_rows)))
            candidates = [('LATEST_SETTLED',poses,times,len(times)-2,len(times)-1)]
            post = run/'prefixes'/f'input_{current:03d}_frontend.npz'
            if not post.exists():
                skip['missing_post_prefix'] += 1
            else:
                with np.load(protect(post),allow_pickle=False) as data:
                    post_times = data['timestamps'].astype(int)
                    post_poses = data['poses_w2c'].copy()
                if len(post_times)>=2 and post_times[-1]==current and post_times[-2]==times[-1]:
                    candidates.append(('NEXT_RETAINED_OUTPUT',post_poses,post_times,len(post_times)-2,len(post_times)-1))
                else:
                    skip[environment+'_current_candidate_not_retained_or_predecessor_changed'] += 1
            for cohort, candidate_poses, candidate_times, ai, bi in candidates:
                a,b,v,g,stat = relation(candidate_poses,candidate_times,truth,ai,bi)
                if (a,b) in seen[cohort]:
                    skip[environment+'_'+cohort+'_duplicate_pair'] += 1
                    continue
                seen[cohort].add((a,b))
                if stat is None:
                    skip[environment+'_'+cohort+'_near_zero_motion'] += 1
                    continue
                source = int(np.nonzero(times==a)[0][0])
                source_row = by_uni[a]
                source_admitted = bool(source_row['admitted'])
                rawz = estimate.get('log_scale')
                heldout = a > calibration['last_training_timestamp']
                case_id = name+'|'+cohort+f'|{a}-{b}'
                current_case = dict(case_id=case_id,window=name,environment=environment,cohort=cohort,
                    observation_input=current,latest_observed_timestamp=int(times[-1]),source_timestamp=a,target_timestamp=b,
                    source_rgb_id=int(rgb_ids[a]),target_rgb_id=int(rgb_ids[b]),frame_interval=b-a,
                    calibration_holdout=heldout,source_uni_admitted=source_admitted,
                    source_uni_log_scale=source_row['log_scale'],source_uni_log_mad=source_row['log_mad'],
                    source_uni_pixels=source_row['pixels'],window_raw_uni_log_scale=rawz,
                    window_support_fraction=float(snap['geometry_support'].mean()),
                    **stat)
                cases.append(current_case)
                policies = {
                    'HOLD':(1.,False),
                    'UNI_WINDOW_MEDIAN':(bounded_scale(rawz) if rawz is not None else 1.,False),
                    'UNI_SHARED':(float(np.exp(fit['uni_shared']['log_scales'][0])) if fit['uni_shared'] is not None else 1.,False),
                    'UNI_TEMP_SOURCE':(float(np.exp(fit['uni_temporal']['log_scales'][source])) if fit['uni_temporal'] is not None and source_admitted else 1.,False),
                    'UNI_FRAME_RATIO':(bounded_scale(source_row['log_scale']) if source_admitted else 1.,False),
                    'METRIC_SHARED':(float(np.exp(fit['metric_shared']['log_scales'][0])) if fit['metric_shared'] is not None else 1.,False),
                    'GT_NORM_ORACLE_DIAGNOSTIC':(float(np.clip(stat['norm_ratio'],.8,1.25)),True),
                    'GT_VECTOR_ORACLE_DIAGNOSTIC':(stat['bounded_optimum'],True),
                }
                if heldout and calibration['available']:
                    policies['INITIAL_ORACLE_CONSTANT_DIAGNOSTIC'] = (float(np.clip(calibration['vector_oracle_scale'],.8,1.25)),True)
                    policies['UNI_INITIAL_ORACLE_BIAS_DIAGNOSTIC'] = (bounded_scale(rawz+calibration['offset']) if rawz is not None else 1.,True)
                for policy,(scale,oracle) in policies.items():
                    score = grade(stat,scale)
                    direct = float(np.sum((scale*v-g)**2))
                    maximum_direct_cost_error = max(maximum_direct_cost_error,abs(direct-score['corrected_error2']))
                    if abs(direct-score['corrected_error2'])>1e-9*max(1.,direct):
                        raise RuntimeError('Scalar sufficient-statistic cost differs from actual vector error')
                    actions.append(dict(case_id=case_id,window=name,environment=environment,cohort=cohort,
                        policy=policy,uses_GT_in_proposal=oracle,calibration_holdout=heldout,
                        a=stat['a'],b=stat['b'],c=stat['c'],base_error2=stat['base_error2'],
                        positive_oracle_error2=stat['positive_oracle_error2'],**score))
        print('AUDITED',environment,'events',len([r for r in events if r['window']==name]),flush=True)
    case_map = {r['case_id']:r for r in cases}
    summaries, quality, associations = [], [], []
    for window in protocol['windows']:
        name, environment = window['window'],window['environment']
        for cohort in ['LATEST_SETTLED','NEXT_RETAINED_OUTPUT']:
            subset = [c for c in cases if c['window']==name and c['cohort']==cohort]
            if not subset:
                continue
            q25 = float(np.percentile([c['gt_norm'] for c in subset],25))
            mad_values = [c['source_uni_log_mad'] for c in subset if c['source_uni_log_mad'] is not None]
            mad25,mad75 = np.percentile(mad_values,[25,75]) if mad_values else (None,None)
            def qualified(c,group):
                return {'ALL':True,'INITIAL_CALIBRATION_HOLDOUT':c['calibration_holdout'],
                    'ANGLE_LE10':c['angle_degrees']<=10,'ANGLE_10_TO30':10<c['angle_degrees']<=30,
                    'ANGLE_GT30':c['angle_degrees']>30,'MOTION_BOTTOM_QUARTILE':c['gt_norm']<=q25,
                    'MOTION_ABOVE_BOTTOM_QUARTILE':c['gt_norm']>q25,
                    'PIXEL_MAD_LOW_QUARTILE':mad25 is not None and c['source_uni_log_mad'] is not None and c['source_uni_log_mad']<=mad25,
                    'PIXEL_MAD_HIGH_QUARTILE':mad75 is not None and c['source_uni_log_mad'] is not None and c['source_uni_log_mad']>=mad75}[group]
            for group in ['ALL','INITIAL_CALIBRATION_HOLDOUT','ANGLE_LE10','ANGLE_10_TO30','ANGLE_GT30','MOTION_BOTTOM_QUARTILE','MOTION_ABOVE_BOTTOM_QUARTILE','PIXEL_MAD_LOW_QUARTILE','PIXEL_MAD_HIGH_QUARTILE']:
                ids = {c['case_id'] for c in subset if qualified(c,group)}
                for policy in sorted({a['policy'] for a in actions}):
                    relevant = [a for a in actions if a['window']==name and a['cohort']==cohort and a['policy']==policy and a['case_id'] in ids]
                    if not relevant:
                        continue
                    before = np.asarray([a['base_error2'] for a in relevant])
                    after = np.asarray([a['corrected_error2'] for a in relevant])
                    directional = [a for a in relevant if a['gradient_direction_correct'] is not None]
                    row = dict(window=name,environment=environment,cohort=cohort,stratum=group,policy=policy,
                        samples=len(relevant),active=sum(a['active'] for a in relevant),
                        direction_samples=len(directional),direction_accuracy=float(np.mean([a['gradient_direction_correct'] for a in directional])) if directional else None,
                        benefit_fraction=float(np.mean([a['improves'] for a in relevant])),harm_fraction=float(np.mean([a['worsens'] for a in relevant])),
                        before_rmse=float(np.sqrt(before.mean())),after_rmse=float(np.sqrt(after.mean())),
                        rmse_change_percent=float(100*(np.sqrt(after.mean()/before.mean())-1)) if before.mean()>1e-14 else None,
                        bounded_oracle_rmse=float(np.sqrt(np.mean([a['bounded_oracle_error2'] for a in relevant]))),
                        positive_scale_repairable_SSE_fraction=float(1-sum(a['positive_oracle_error2'] for a in relevant)/before.sum()) if before.sum()>1e-14 else None,
                        median_motion_angle=float(np.median([case_map[a['case_id']]['angle_degrees'] for a in relevant])),
                        uses_GT_in_proposal=bool(relevant[0]['uses_GT_in_proposal']))
                    (summaries if group in {'ALL','INITIAL_CALIBRATION_HOLDOUT'} else quality).append(row)
            raw = [c for c in subset if c['window_raw_uni_log_scale'] is not None]
            positive = [c for c in raw if c['vector_optimum']>0]
            def corr(x,y):
                return float(spearmanr(x,y).statistic) if len(x)>=4 and np.std(x)>1e-10 and np.std(y)>1e-10 else None
            associations.append(dict(environment=environment,cohort=cohort,unique_pairs=len(subset),
                initial_calibration_holdout=sum(c['calibration_holdout'] for c in subset),
                median_motion_angle=float(np.median([c['angle_degrees'] for c in subset])),
                opposite_motion_pairs=sum(c['vector_optimum']<=0 for c in subset),
                median_predicted_norm=float(np.median([c['pred_norm'] for c in subset])),
                median_gt_norm=float(np.median([c['gt_norm'] for c in subset])),
                median_frame_interval=float(np.median([c['frame_interval'] for c in subset])),
                depth_vs_norm_spearman=corr([c['window_raw_uni_log_scale'] for c in raw],[np.log(c['norm_ratio']) for c in raw]),
                depth_vs_positive_vector_spearman=corr([c['window_raw_uni_log_scale'] for c in positive],[np.log(c['vector_optimum']) for c in positive]),
                norm_and_vector_recommend_opposite=sum((c['norm_ratio']-1)*(c['vector_optimum']-1)<0 for c in subset)))
    table(ROOT/'results/CASES.csv',cases)
    table(ROOT/'results/POLICY_ACTIONS.csv',actions)
    table(ROOT/'results/SUMMARY.csv',summaries)
    table(ROOT/'results/STRATA.csv',quality)
    table(ROOT/'results/ASSOCIATIONS.csv',associations)
    table(ROOT/'results/EVENTS.csv',events)
    write(ROOT/'results/INITIAL_GT_CALIBRATION_DIAGNOSTIC.json',calibrations)
    write(ROOT/'results/COMPATIBILITY_CHECKS.json',dict(original_scores=compatibility,
        maximum_camera_inverse_error=maximum_inverse_error,maximum_vector_vs_scalar_cost_error=maximum_direct_cost_error))
    for row in inputs.values():
        if sha(row['path']) != row['sha256']:
            raise RuntimeError('Input changed during CPU audit')
    write(ROOT/'INPUT_LOCK.json',dict(files=list(inputs.values()),old_review_commit='db98c6c4cd64a0bfea60a4df10b8265649e69584'))
    write(ROOT/'EXECUTION_CODE_LOCK.json',dict(files=[dict(path=str(p.relative_to(ROOT)),sha256=sha(p)) for p in sorted(ROOT.glob('*.py'))],protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    if 'torch' in sys.modules:
        raise RuntimeError('Unexpected model framework import')
    write(ROOT/'results/COMPLETE.json',dict(status='COMPLETE',windows=4,baseline_events=len(events),unique_pair_cases=len(cases),
        scalar_action_evaluations=len(actions),input_files=len(inputs),inputs_unchanged=True,
        historical_inputs_hash_verified=sum(r['historical_hash_verified'] for r in inputs.values()),
        old_metric_compatibility_passed=True,math_checks_passed=True,skipped=dict(skip),
        GPU_runs=0,new_tracking_runs=0,torch_imported=False,GT_used_only_for_offline_audit=True,
        native_BA_causal_response_established=False))
    print(json.dumps(read(ROOT/'results/COMPLETE.json'),indent=2))


if __name__ == '__main__':
    main()
