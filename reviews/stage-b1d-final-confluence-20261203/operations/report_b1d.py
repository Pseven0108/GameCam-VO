"""B1d preregistered gates and matched-history comparison."""
import copy
import csv
import json
import math
from pathlib import Path
import statistics
import time

import yaml

from control import HERE, write
from io_utils import sha
from protocol import (NEW_ARMS, PARENT, TOP50, SOFT_GENTLE, SOFT_PURE, BUDGET_MAX,
                      HIST_NORM, HIST_BUDGET, HIST_CONFLUENCE, HISTORICAL_ARMS,
                      HIST_C_NATIVE, HIST_C_TOP25, HIST_C_LITE, SAFEP1, SEQUENCES, TARGET, CANARY)

OUT = HERE / 'scoring'
FOUR = 'INTERSECTION_OF_ALL_FOUR_METHODS'
ELEVEN = 'INTERSECTION_OF_ALL_ELEVEN_METHODS'
SUPPORTS = ('OWN_OUTPUT_SUPPORT', FOUR, ELEVEN)
STAGES = ('online_keyframes', 'final_keyframes', 'final_full')
GATE_STAGES = ('online_keyframes', 'final_full')
SHORT = {PARENT:'Parent',HIST_NORM:'B1b Norm98',HIST_BUDGET:'B1b GammaBudget',
         HIST_CONFLUENCE:'B1b Confluence',SAFEP1:'Stage 2C SafeP1',
         HIST_C_NATIVE:'B1c NativeFinal',HIST_C_TOP25:'B1c Top25 7+12',HIST_C_LITE:'B1c Top25 4+15',
         TOP50:'B1d Top50',SOFT_GENTLE:'B1d Soft GentleCap',SOFT_PURE:'B1d Soft PureNorm98'}
VIPER = dict(zip(SEQUENCES[-4:], ('Day004', 'Night010', 'Rain031', 'Snow034')))
NIGHT = SEQUENCES[-3]
FIELDS = ('se3_ate_rmse','sim3_ate_rmse','alignment_scale','raw_path_ratio')


def csvread(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def csvwrite(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fields)
        writer.writeheader()
        writer.writerows(rows)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line]


def audit(matrix, metadata):
    from validate_run import validate

    runtime = read_json(HERE / 'RUNTIME_DEPLOYMENT.json')['files']
    runtime_hashes = {name: row['sha256'] for name, row in runtime.items() if name.endswith('.py')}
    expected_native = '6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e'
    audit_rows, weights, configs = [], [], {}
    for run in matrix['runs']:
        sequence, arm = run['sequence'], run['arm']
        folder = Path(run['directory'])
        telemetry = folder / 'telemetry'
        attempt = read_json(folder / 'attempt.json')
        config = yaml.safe_load((folder / 'config.yaml').read_text(encoding='utf-8'))
        params = config['tracking']['uncertainty_params']
        identity, = jsonl(telemetry / 'RUNTIME_IDENTITY.jsonl')
        assert identity['torch'] == '2.1.0+cu118' and identity['cuda'] == '11.8'
        assert identity['extension_sha256'] == expected_native
        assert attempt['status'] == 'COMPLETE' and not attempt['GT_pose_read']
        final = [row for row in jsonl(telemetry / 'BA_CALLS.jsonl') if row.get('phase') == 'FINAL_GLOBAL_BA' and 'call' in row]
        assert len(final) == 19
        if arm == PARENT:
            assert all(not row['metric_depth_reg'] and
                       row['gamma_depth_effective']==params['gamma_depth'] for row in final)
        assert all(row['gamma_prior_effective'] == params['gamma_prior'] for row in final)
        online_calls = 0
        if not run['reused']:
            assert attempt['runtime_sha256'] == runtime_hashes
            assert 'RTX 3090' in attempt['GPU_identity']
            checked = validate(folder, {**metadata[sequence], 'arm': arm, 'seed': 43})
            online_calls = checked['online_filter_calls']
            online = jsonl(telemetry / 'ONLINE_BA_CALLS.jsonl')
            depth = jsonl(telemetry / 'DEPTH_PREDICTIONS.jsonl')
            strength = [row['mean_strength_valid'] for row in online]
            counts = [row['eligible_pixels'] for row in online]
            extra = sum(row['extra_flip_seconds'] for row in depth)
            weights.append(dict(sequence=sequence, method=arm, calls=len(online), depth_predictions=len(depth),
                                mean_valid_strength_per_BA=statistics.mean(strength),
                                mean_weighted_by_valid_slots=sum(s*n for s,n in zip(strength, counts))/sum(counts),
                                min_call_mean=min(strength), max_call_mean=max(strength),
                                flip_forward_seconds=extra, runtime_seconds=attempt['elapsed_seconds'],
                                peak_gpu_used_mib=attempt['peak_gpu_used_mib'],
                                median_z_q25=statistics.median(row['z_q25'] for row in depth if row['z_q25'] is not None),
                                median_z0=statistics.median(row['range_z0'] for row in depth),
                                z0_share_above3=sum(row['range_z0']>3. for row in depth)/len(depth),
                                norm98_median=statistics.median(row['norm98'] for row in depth) ,
                                median_gamma_multiplier=statistics.median(row['k_budget'] for row in online),
                                min_gamma_effective=min(row['gamma_depth_effective'] for row in online),
                                max_gamma_effective=max(row['gamma_depth_effective'] for row in online),
                                relative_cap_fraction=sum(row['k_budget']==BUDGET_MAX for row in online)/len(online),
                                gamma_0010_fraction=sum(row['gamma_depth_effective']==.010 for row in online)/len(online),
                                mean_effective_strength=statistics.mean(row['k_budget']*row['mean_strength_valid'] for row in online)))
        audit_rows.append(dict(sequence=sequence, method=arm, reused=run['reused'], online_weighted_calls=online_calls,
                               final_native_calls=sum(row.get('dispatch','FROZEN_NATIVE')=='FROZEN_NATIVE' for row in final),
                               final_soft_calls=sum(row.get('dispatch')=='CADP_DR_FINAL_PASS1' for row in final), runtime_seconds=attempt['elapsed_seconds'],
                               peak_gpu_used_mib=attempt['peak_gpu_used_mib'], status='PASS'))
        normalized = copy.deepcopy(config)
        for key in ('input_folder','output'):
            del normalized['data'][key]
        configs[sequence, arm] = normalized
    paired_configs = []
    for sequence in SEQUENCES:
        matches = all(configs[sequence, arm] == configs[sequence, PARENT] for arm in NEW_ARMS)
        assert matches, sequence
        paired_configs.append(dict(sequence=sequence, seed=43, identical_except_input_output_paths=matches))
    csvwrite(OUT / 'TELEMETRY_AUDIT.csv', audit_rows)
    csvwrite(OUT / 'PAIRED_CONFIG_AUDIT.csv', paired_configs)
    csvwrite(OUT / 'ONLINE_STRENGTH_AND_RUNTIME.csv', weights)
    coverage = csvread(OUT / 'PREDICTION_COVERAGE_AUDIT.csv')
    full = [row for row in coverage if row['stage'] == 'final_full']
    assert len(full) == 143 and all(row['full_input_index_coverage']=='True' and row['finite']=='True' for row in full)
    write(OUT / 'TELEMETRY_AUDIT.json', dict(status='PASS', runs=52, new_runs=39, reused_runs=13, historical_comparisons=91,
          complete_finite_full_coverage=len(full),
          native_final_calls_new=sum(r['final_native_calls'] for r in audit_rows if not r['reused']),
          soft_final_calls_new=sum(r['final_soft_calls'] for r in audit_rows if not r['reused']),
          online_weighted_calls_new=sum(row['online_weighted_calls'] for row in audit_rows),
          numeric_config_identical_per_sequence=True, remote_source=read_json(HERE/'SOURCE_FINAL_AUDIT.json')))
    return audit_rows, weights


def table(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |', '| '+' | '.join(['---']*len(headers))+' |',
                      *['| '+' | '.join(map(str,r))+' |' for r in rows]])


def compare(by):
    paired, checks = [], []
    for support in SUPPORTS:
        for sequence in SEQUENCES:
            for stage in STAGES:
                for arm in NEW_ARMS:
                    result = by[sequence, arm, stage, support]
                    parent = by[sequence, PARENT, stage, support]
                    baselines = (PARENT,*HISTORICAL_ARMS) if support!=FOUR else (PARENT,)
                    for baseline in baselines:
                        reference=by[sequence,baseline,stage,support]
                        row = dict(sequence=sequence, method=arm, reference=baseline, stage=stage, support=support, unit=result['unit'])
                        for field in FIELDS:
                            new, old = float(result[field]), float(reference[field])
                            row.update({field+'_candidate':new, field+'_reference':old, field+'_delta':new-old,
                                        field+'_ratio':new/old if old else None})
                        row.update(candidate_abs_log_scale=abs(math.log(float(result['alignment_scale']))),
                                   reference_abs_log_scale=abs(math.log(float(reference['alignment_scale']))))
                        paired.append(row)
                    def add(gate, value, limit, strict=False, absolute_reference=None):
                        metric_excess=None if absolute_reference is None else max(0.,value-limit)*absolute_reference
                        checks.append(dict(sequence=sequence,method=arm,stage=stage,support=support,gate=gate,
                                           value=value,maximum=limit,unit=result['unit'],
                                           absolute_threshold_excess=metric_excess,
                                           passed=value<limit if strict else value<=limit))
                    se3 = float(result['se3_ate_rmse']) / float(parent['se3_ate_rmse'])
                    sim3 = float(result['sim3_ate_rmse']) / float(parent['sim3_ate_rmse'])
                    scale = float(result['alignment_scale'])
                    base_scale = float(parent['alignment_scale'])
                    if sequence in TARGET and stage in GATE_STAGES:
                        add('TARGET_SE3_IMPROVEMENT',se3,1.,strict=True,absolute_reference=float(parent['se3_ate_rmse']))
                        add('TARGET_ABS_LOG_SCALE',abs(math.log(scale)),.90*abs(math.log(base_scale)))
                    if sequence in CANARY and stage in GATE_STAGES:
                        add('CANARY_SE3_NONREGRESSION',se3,1.05,absolute_reference=float(parent['se3_ate_rmse']))
                        add('CANARY_SIM3_NONREGRESSION',sim3,1.05,absolute_reference=float(parent['sim3_ate_rmse']))
                        if sequence=='sitting_static':
                            add('STATIC_SCALE_RATIO',max(scale/base_scale,base_scale/scale),2.)
                    if sequence in VIPER and sequence!=NIGHT and stage=='final_full':
                        add('VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION',se3,1.05)
    csvwrite(OUT/'PAIRED_COMPARISONS.csv', paired)
    csvwrite(OUT/'PREREGISTERED_GATES.csv', checks)
    counts = []
    for support in SUPPORTS:
        for arm in NEW_ARMS:
            subset = [row for row in checks if row['support']==support and row['method']==arm]
            count = dict(method=arm,support=support,total=len(subset),passed=sum(row['passed'] for row in subset),
                         groups={},failed=[f"{row['sequence']}/{row['stage']}/{row['gate']}" for row in subset if not row['passed']])
            for gate in dict.fromkeys(row['gate'] for row in subset):
                group = [row for row in subset if row['gate']==gate]
                count['groups'][gate] = dict(passed=sum(row['passed'] for row in group),total=len(group))
            counts.append(count)
    assert all(row['total']==41 for row in counts)
    return paired, checks, counts



def collect_anchor_evidence(matrix):
    rows = []
    anchored = (*NEW_ARMS, HIST_C_TOP25, HIST_C_LITE, HIST_CONFLUENCE, SAFEP1)
    fields = ('s_restore','s_restore_raw','applied_scale','gauge_applied','deadzone_skipped',
              'gauge_filter_mode','gauge_anchor_px','gauge_valid_pixels','pass1_frame_kept',
              'pass1_px_kept','pass1_px_cs_raw','pass1_z_med_cs_raw','pass1_z_med_filtered',
              'strength_positive_px','strength_mean','pass1_steps','pass2_calls',
              'gamma_depth_pass1','actual_kernel_calls','final_over_pre_median_ratio')
    for run in matrix['runs'] + matrix['auxiliary']:
        arm = run['arm']
        if arm not in anchored:
            continue
        telemetry = Path(run['directory'])/'telemetry'
        exit_record, = [row for row in jsonl(telemetry/'ROUTE2_FILTER_STATS.jsonl')
                        if row['event']=='FINAL_EXIT']
        row = {field: exit_record.get(field) for field in fields}
        row.update(sequence=run['sequence'], method=arm, reused=run['reused'],
                   filter_mode=exit_record.get('filter_mode','clean_static'))
        if arm in NEW_ARMS:
            assert row['actual_kernel_calls']==19 and row['pass1_px_kept']<=row['pass1_px_cs_raw']
        rows.append(row)
    assert len(rows)==13*len(anchored)
    csvwrite(OUT/'FINAL_ANCHOR_DIAGNOSTICS.csv',rows)
    return {(row['sequence'],row['method']):row for row in rows}


def compare_shared_frontend(matrix):
    """Check how closely the matched schedules shared their online state."""
    import numpy as np

    by={(row['sequence'],row['arm']):Path(row['directory'])/'telemetry'
        for row in matrix['runs']+matrix['auxiliary']}
    rows=[]
    for sequence in SEQUENCES:
        for reference,arm in ((TOP50,SOFT_GENTLE),(HIST_NORM,SOFT_PURE)):
            folders=[by[sequence,method] for method in (reference,arm)]
            ts,poses=[],[]
            for folder in folders:
                with np.load(folder/'causal_emissions.npz',allow_pickle=False) as data:
                    ts.append(data['timestamps'].copy())
                    poses.append(data['c2w'].copy())
            shared,left,right=np.intersect1d(*ts,return_indices=True)
            assert len(shared)>=3
            a,b=poses[0][left],poses[1][right]
            delta=np.linalg.norm(a[:,:3,3]-b[:,:3,3],axis=1)
            rows.append(dict(sequence=sequence,method=arm,reference=reference,
                matching_first_release_timestamps=bool(np.array_equal(*ts)),
                shared_online_poses_bitwise_equal=bool(np.array_equal(a,b)),
                common_online_poses=len(shared),
                pre_final_state_sha256_identical=sha(folders[0]/'pre_final_ba_state.npz')==sha(folders[1]/'pre_final_ba_state.npz'),
                raw_online_translation_rms=float(np.sqrt(np.mean(delta**2))),
                raw_online_translation_max=float(delta.max())))
    csvwrite(OUT/'MATCHED_FRONTEND_AUDIT.csv',rows)
    return rows


def evaluate_final_full(cell, evidence, audit_rows):
    mandate=read_json(HERE/'STAGE2C_FINAL_FULL_CONTRACT.json')
    real=mandate['real']
    viper=mandate['viper']
    pairs={(r['sequence'],r['method']):r for r in audit_rows}
    checks=[]
    for method in NEW_ARMS:
        for sequence in SEQUENCES:
            def add(gate,value,upper,unit,lower=None):
                checks.append(dict(method=method,sequence=sequence,stage='final_full',
                    support=ELEVEN,gate=gate,value=value,lower=lower,maximum=upper,unit=unit,
                    passed=(lower is None or value>=lower) and value<=upper))
            if sequence not in VIPER:
                se3=cell(sequence,'final_full','se3_ate_rmse',method)
                se3_ratio=se3/cell(sequence,'final_full','se3_ate_rmse',PARENT)
                sim3_ratio=(cell(sequence,'final_full','sim3_ate_rmse',method)
                            /cell(sequence,'final_full','sim3_ate_rmse',PARENT))
                add('Real SE3 mean proxy',se3_ratio,real['SE3_mean_parent_ratio_max'],'ratio')
                add('Real SE3 seed pair',se3_ratio,real['SE3_pair_parent_ratio_max'],'ratio')
                add('Real Sim3 mean proxy',sim3_ratio,real['Sim3_mean_parent_ratio_max'],'ratio')
                add('Real Sim3 seed pair',sim3_ratio,real['Sim3_pair_parent_ratio_max'],'ratio')
                caps=real['absolute_caps_mean_and_worst']
                if sequence in caps:
                    add('Real SE3 absolute cap',se3,caps[sequence],'m')
                audited=all(pairs[sequence,a]['status']=='PASS' for a in (method,PARENT))
                add('Complete coverage and runtime contract',float(audited),1.,'boolean',lower=1.)
            elif sequence in viper['anchor_sequences']:
                low,high=viper['final_pre_disp_ratio_range']
                add('VIPER internal disparity',evidence[sequence,method]['final_over_pre_median_ratio'],
                    high,'ratio',lower=low)
            if sequence in viper['SE3_nonregression_sequences']:
                ratio=(cell(sequence,'final_full','se3_ate_rmse',method)
                       /cell(sequence,'final_full','se3_ate_rmse',PARENT))
                add('VIPER SE3 seed pair',ratio,viper['SE3_mean_and_pair_parent_ratio_max'],'ratio')
    csvwrite(OUT/'STAGE2C_FINAL_FULL_CHECKLIST.csv',checks)
    return checks


def focus_comparisons(cell):
    focus=[]
    for method in NEW_ARMS:
        def add(sequence,stage,field,reference,upper=1.,strict=False):
            value=cell(sequence,stage,field,method)
            base=cell(sequence,stage,field,reference)
            ratio=value/base
            focus.append(dict(method=method,sequence=sequence,stage=stage,field=field,
                reference=reference,value=value,reference_value=base,ratio=ratio,maximum=upper,
                passed=ratio<upper if strict else ratio<=upper))
        for field in ('se3_ate_rmse','sim3_ate_rmse'):
            add('bonn_crowd','online_keyframes',field,PARENT,1.05)
        add('walking_halfsphere','final_full','se3_ate_rmse',PARENT)
        add('downtown3','final_full','sim3_ate_rmse',PARENT,1.05)
        for sequence in ('downtown1','downtown2','downtown6','downtown7'):
            best=min((HIST_C_TOP25,HIST_C_LITE),
                     key=lambda arm:cell(sequence,'final_full','se3_ate_rmse',arm))
            add(sequence,'final_full','se3_ate_rmse',best)
        for sequence in VIPER:
            if sequence!=NIGHT:
                add(sequence,'final_full','se3_ate_rmse',PARENT,strict=True)
                add(sequence,'final_full','se3_ate_rmse',SAFEP1)
    csvwrite(OUT/'B2_FOCUS_COMPARISONS.csv',focus)
    return focus


def main():
    scoring=read_json(OUT/'SCORING_COMPLETE.json')
    assert scoring['status']=='COMPLETE' and scoring['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    rows=csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by={(r['sequence'],r['method'],r['stage'],r['support']):r for r in rows}
    assert len(rows)==len(by)==1014
    metadata={r['sequence']:r for r in read_json(HERE/'INPUTS_FROZEN.json')['sequences']}
    matrix=read_json(HERE/'MATRIX_COMPLETE.json')
    audit_rows,weights=audit(matrix,metadata)
    _, checks, counts=compare(by)
    evidence=collect_anchor_evidence(matrix)
    matches=compare_shared_frontend(matrix)
    csvwrite(OUT/'NIGHT_DIAGNOSTICS.csv',[r for r in rows if r['sequence']==NIGHT])
    methods=(PARENT,*HISTORICAL_ARMS,*NEW_ARMS)

    def cell(sequence,stage,field,arm,support=ELEVEN):
        return float(by[sequence,arm,stage,support][field])

    for sequence in SEQUENCES:
        for field in FIELDS:
            for arm in methods:
                value=cell(sequence,'final_full',field,arm)
                assert value==cell(sequence,'final_full',field,arm,'OWN_OUTPUT_SUPPORT')
                if arm in (PARENT,*NEW_ARMS):
                    assert value==cell(sequence,'final_full',field,arm,FOUR)

    full=evaluate_final_full(cell,evidence,audit_rows)
    focus=focus_comparisons(cell)
    admitted=[arm for arm in NEW_ARMS if all(r['passed'] for r in (*checks,*full,*focus) if r['method']==arm)]
    full_counts={arm:dict(passed=sum(r['passed'] for r in full if r['method']==arm),
                          total=sum(r['method']==arm for r in full)) for arm in NEW_ARMS}
    decisions=dict(status='PASS' if admitted else 'FAIL',B2_started=False,recommended_for_B2=admitted,
        scope=dict(real_sequences=9,viper_windows=4,seed=43,reference_support=ELEVEN),
        original_gate_counts=counts,Stage2C_final_full=full_counts,focus_comparisons=focus,
        admission_rule='Original 41 on all supports, seed-43 Stage 2C projection, and recorded focus benchmarks')
    write(OUT/'B1D_GATE_ASSESSMENT.json',decisions)
    write(OUT/'B2_RECOMMENDATION.json',dict(status=decisions['status'],eligible=admitted,B2_started=False,
        approved_for_execution=False,proposed_seeds=[43,44,45],proposed_sequences=[*SEQUENCES,
            'downtown4','downtown5','bonn_balloon'],proposed_runs_per_eligible_arm=48))
    runtime=read_json(OUT/'TELEMETRY_AUDIT.json')

    def label(seq):
        return VIPER.get(seq,seq)

    def verdict(row):
        return 'PASS' if row['passed'] else 'FAIL'

    def check_table(records):
        entries={(r['sequence'],r['stage'],r['gate'],r['method']):r for r in records}
        def entry(s,p,g,a):
            x=entries[s,p,g,a]
            interval=f'[{x["lower"]:.5g}, {x["maximum"]:.5g}]' if x.get('lower') is not None else f'{x["maximum"]:.5g}'
            return f'{verdict(x)} {x["value"]:.5g} / {interval}'
        keys=list(dict.fromkeys((r['sequence'],r['stage'],r['gate']) for r in records))
        return table(['Sequence','Stage','Check',*[SHORT[a] for a in NEW_ARMS]],
            [[label(seq),stage,gate,*[entry(seq,stage,gate,a) for a in NEW_ARMS]] for seq,stage,gate in keys])

    bonn_baseline=[f'{cell("bonn_crowd","online_keyframes",f,HIST_NORM)/cell("bonn_crowd","online_keyframes",f,PARENT):.5f}×'
                   for f in ('se3_ate_rmse','sim3_ate_rmse')]
    anchors=[[label(s),SHORT[a],r['filter_mode'],r['pass1_px_kept'],r['gauge_filter_mode'],
        r['gauge_anchor_px'],f'{r["s_restore"]:.5f}',f'{r["applied_scale"]:.5f}',
        'skip' if r['deadzone_skipped'] else ('apply' if r['gauge_applied'] else 'insufficient support')]
        for (s,a),r in evidence.items() if a in NEW_ARMS]
    metrics_headers=['Sequence',*[SHORT[a] for a in methods]]
    summary=('Recommend Stage B2 for '+', '.join(SHORT[a] for a in admitted)+'.'
             if admitted else 'Stage B1d did not qualify an arm for Stage B2.')
    report=[
        '# Stage B1d · Continuous Final BA weighting and deadzone gauge',
        '',
        f'**{summary}** The seed-43 evaluation includes 39 new runs, 13 frozen parents and 91 other frozen comparisons. '
        'All 143 scored runs cover every input frame in the full trajectory.',
        '',
        'All arms use A5, z₀ = max(3 m, 1.5 × Q25), a range-factor floor of 0.05, and valid-pixel Norm98. '
        'Top50 and Soft GentleCap target 0.50 online, with multiplier capped at 1.5 and effective gamma capped at max(base, 0.01). '
        'Soft PureNorm98 uses k = 1. Both initialization phases use the native kernel.',
        '',
        'Top50 uses 7 native anchored calls at min(base, 0.005). The Soft arms use 7 CADP calls at the original gamma on '
        'all CleanStatic pixels with continuous strength. Every arm then uses 12 native free calls. '
        'Gauge estimation uses independent Top25 anchors with the frozen Top50 and CleanStatic fallbacks. '
        'The map and translations are scaled together only when |log(s)| exceeds 0.025.',
        '',
        '## Final full trajectory error',
        '',
        'Each cell gives SE3 and Sim3 ATE RMSE on eleven-method common support. Real errors are in meters and VIPER errors are in game units.',
        '',
        table(metrics_headers,[[label(s),*[f'{cell(s,"final_full","se3_ate_rmse",a):.5f} / {cell(s,"final_full","sim3_ate_rmse",a):.5f}'
            for a in methods]] for s in SEQUENCES]),
        '',
        '## B2 focus comparisons',
        '',
        f'The Bonn historical Norm98 online ratios are {bonn_baseline[0]} SE3 and {bonn_baseline[1]} Sim3 on eleven-method common support. '
        'The four Downtown comparisons use the better of the two B1c Top25 references for each sequence. '
        'The table reports the exact SafeP1 gap for each protected VIPER window.',
        '',
        table(['Method','Sequence','Stage','Metric','Reference','Candidate','Reference value','Ratio','Limit','Result'],
            [[SHORT[r['method']],label(r['sequence']),r['stage'],r['field'],SHORT[r['reference']],
             f'{r["value"]:.6f}',f'{r["reference_value"]:.6f}',f'{r["ratio"]:.5f}',f'{r["maximum"]:.2f}',verdict(r)] for r in focus]),
        '',
        table(['VIPER','Candidate','Candidate SE3 reduction','SafeP1 SE3 reduction','Candidate / SafeP1'],[
            [label(s),SHORT[a],
             f'{100*(1-cell(s,"final_full","se3_ate_rmse",a)/cell(s,"final_full","se3_ate_rmse",PARENT)):.2f}%',
             f'{100*(1-cell(s,"final_full","se3_ate_rmse",SAFEP1)/cell(s,"final_full","se3_ate_rmse",PARENT)):.2f}%',
             f'{cell(s,"final_full","se3_ate_rmse",a)/cell(s,"final_full","se3_ate_rmse",SAFEP1):.5f}×']
             for s in VIPER if s!=NIGHT for a in NEW_ARMS]),
        '',
        '## Gauge and Night diagnostics',
        '',
        'The estimated disparity ratio and applied gauge factor are separate from the GT alignment scale. '
        'Night and Snow internal disparity ratios use the same median final-to-pre disparity statistic as Stage 2C.',
        '',
        table(['Sequence','Arm','Pass 1 filter','Pass 1 pixels','Gauge filter','Gauge pixels','Estimated s','Applied s','Decision'],anchors),
        '',
        table(['Night method','SE3','Sim3','Alignment scale','Raw path ratio','Final / pre disparity'],[
            [SHORT[a],*[f'{cell(NIGHT,"final_full",f,a):.5f}' for f in FIELDS],
             f'{evidence[NIGHT,a]["final_over_pre_median_ratio"]:.5f}' if (NIGHT,a) in evidence else '—'] for a in methods]),
        '',
        '## B2 admission and 41-check list',
        '',
        table(['Arm','Support','Preregistered gates'],[
            [SHORT[r['method']],r['support'],f'{r["passed"]}/41'] for r in counts]),
        '',
        'The checklist uses eleven-method common support. The CSV contains each value and threshold for all three supports.',
        '',
        check_table([r for r in checks if r['support']==ELEVEN]),
        '',
        '## Stage 2C final-full checklist at seed 43',
        '',
        'This evaluates the nine present real sequences and four VIPER windows. Each mean check uses seed 43 as a proxy, '
        'and the observed SE3 is compared with the absolute cap where applicable. The full Stage 2C protocol uses 12 real sequences and three seeds. '
        'The dispatch audit verifies the B1d contract of 19 native calls or 7 weighted and 12 native calls.',
        '',
        table(['Arm','Applicable checks passed'],[[SHORT[a],f'{full_counts[a]["passed"]}/{full_counts[a]["total"]}'] for a in NEW_ARMS]),
        '',
        check_table(full),
        '',
        '## Runtime and evidence',
        '',
        f'The 39 new runs made {runtime["online_weighted_calls_new"]:,} weighted online calls, '
        f'{runtime["native_final_calls_new"]} native Final calls and {runtime["soft_final_calls_new"]} weighted Final calls. '
        f'Peak GPU use was {max(r["peak_gpu_used_mib"] for r in weights):,} MiB. The local and remote CPU checks and all three RTX 3090 probes passed before the matrix.',
        '',
        f'{sum(r["shared_online_poses_bitwise_equal"] for r in matches if r["reference"]==TOP50)}/13 matched Top50 and Soft GentleCap pairs '
        'had bitwise-equal causal poses on common timestamps. MATCHED_FRONTEND_AUDIT.csv includes raw differences and the corresponding PureNorm98 comparison with frozen B1b Norm98.',
        '',
        f'The output seal was verified before scoring. All {scoring["historical_reproduction_rows"]} historical sequence/arm/stage rows were reproduced. '
        'The scoring directory contains RPE, three output stages, three support sets, coverage, and every individual gate.',
        '',
        'The remote instance remains online under KEEP_REMOTE_ONLINE. POWER_POLICY_FINAL_CHECK.json carries the final idle and cleanup result. '
        'Stage B2 remains unstarted.',
        '',
    ]
    if admitted:
        report.extend(('For Stage B2 use the eligible frozen adapter with seeds 43, 44 and 45. '
                       'Add downtown4, downtown5 and bonn_balloon to the 13-sequence matrix for 48 runs per approved arm. '
                       'B2_RECOMMENDATION.json contains the exact sequence and seed list.',''))
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(report),encoding='utf-8')
    for arm in NEW_ARMS:
        group=next(r for r in counts if r['support']==ELEVEN and r['method']==arm)
        print(arm,f'{group["passed"]}/41',full_counts[arm],flush=True)
    print('B1D_REPORT_COMPLETE',decisions['status'],flush=True)


if __name__=='__main__':
    main()
