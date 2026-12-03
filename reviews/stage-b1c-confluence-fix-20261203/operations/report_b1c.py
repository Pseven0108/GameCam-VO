"""B1c preregistered gates and matched-history comparison."""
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
from protocol import (NEW_ARMS, PARENT, NATIVE_FINAL, TOP25, LITE, TOP25_ARMS, HIST_NORM,
                      HIST_BUDGET, HIST_CONFLUENCE, HISTORICAL_ARMS, SAFEP1, SEQUENCES, TARGET, CANARY)

OUT = HERE / 'scoring'
FOUR = 'INTERSECTION_OF_ALL_FOUR_METHODS'
EIGHT = 'INTERSECTION_OF_ALL_EIGHT_METHODS'
SUPPORTS = ('OWN_OUTPUT_SUPPORT', FOUR, EIGHT)
STAGES = ('online_keyframes', 'final_keyframes', 'final_full')
GATE_STAGES = ('online_keyframes', 'final_full')
SHORT = {PARENT:'Parent',HIST_NORM:'B1b Norm98',HIST_BUDGET:'B1b GammaBudget',
         HIST_CONFLUENCE:'B1b Confluence',SAFEP1:'Stage 2C SafeP1',
         NATIVE_FINAL:'B1c NativeFinal',TOP25:'B1c Top25 7+12',LITE:'B1c Top25 4+15'}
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
        if arm not in TOP25_ARMS:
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
                                relative_2x_cap_fraction=sum(row['k_budget']==2. for row in online)/len(online),
                                gamma_0010_fraction=sum(row['gamma_depth_effective']==.010 for row in online)/len(online),
                                mean_effective_strength=statistics.mean(row['k_budget']*row['mean_strength_valid'] for row in online)))
        audit_rows.append(dict(sequence=sequence, method=arm, reused=run['reused'], online_weighted_calls=online_calls,
                               final_native_calls=len(final), runtime_seconds=attempt['elapsed_seconds'],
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
    assert len(full) == 104 and all(row['full_input_index_coverage']=='True' and row['finite']=='True' for row in full)
    write(OUT / 'TELEMETRY_AUDIT.json', dict(status='PASS', runs=52, new_runs=39, reused_runs=13, historical_comparisons=52,
          complete_finite_full_coverage=len(full), native_final_calls_new=39*19,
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
    """Collect the Final BA traces for both B1c schedules and the frozen comparators."""
    rows = []
    for run in matrix['runs'] + matrix['auxiliary']:
        arm = run['arm']
        if arm not in (*TOP25_ARMS, HIST_CONFLUENCE, SAFEP1):
            continue
        folder = Path(run['directory'])
        records = jsonl(folder/'telemetry/ROUTE2_FILTER_STATS.jsonl')
        exit_record, = [row for row in records if row['event']=='FINAL_EXIT']
        row = {key:exit_record.get(key) for key in (
            's_restore','gauge_applied','gauge_valid_pixels','pass1_frame_kept','pass1_px_kept',
            'pass1_px_cs_raw','pass1_z_med_cs_raw','pass1_z_med_filtered','pass1_steps',
            'pass2_calls','gamma_depth_pass1','actual_kernel_calls','final_over_pre_median_ratio')}
        row.update(sequence=run['sequence'],method=arm,
                   filter_mode=exit_record.get('filter_mode','clean_static'),
                   reused=run['reused'])
        if arm in TOP25_ARMS:
            assert row['actual_kernel_calls']==19 and row['pass1_px_kept']<=row['pass1_px_cs_raw']
        rows.append(row)
    assert len(rows)==52
    csvwrite(OUT/'FINAL_ANCHOR_DIAGNOSTICS.csv',rows)
    return {(row['sequence'],row['method']):row for row in rows}


def compare_shared_frontend(matrix):
    """Measure residual online variation before interpreting the Final BA-only contrast."""
    import numpy as np

    by = {(row['sequence'],row['arm']):Path(row['directory'])/'telemetry' for row in matrix['runs']}
    rows = []
    for sequence in SEQUENCES:
        for arm in TOP25_ARMS:
            folders = [by[sequence,name] for name in (NATIVE_FINAL,arm)]
            ts, poses = [], []
            for folder in folders:
                with np.load(folder/'causal_emissions.npz',allow_pickle=False) as data:
                    ts.append(data['timestamps'].copy())
                    poses.append(data['c2w'][:,:3,3].copy())
            shared,left,right = np.intersect1d(*ts,return_indices=True)
            assert len(shared)>=3
            differences = np.linalg.norm(poses[0][left]-poses[1][right],axis=1)
            rows.append(dict(sequence=sequence,method=arm,reference=NATIVE_FINAL,
                matching_first_release_timestamps=np.array_equal(*ts),common_online_poses=len(shared),
                pre_final_state_sha256_identical=sha(folders[0]/'pre_final_ba_state.npz')==sha(folders[1]/'pre_final_ba_state.npz'),
                raw_online_translation_rms=float(np.sqrt(np.mean(differences**2))),
                raw_online_translation_max=float(differences.max())))
    csvwrite(OUT/'MATCHED_FRONTEND_AUDIT.csv',rows)
    return rows


def evaluate_admission(by, checks, counts):
    viper_benchmark = []
    for arm in NEW_ARMS:
        for sequence in VIPER:
            if sequence==NIGHT:
                continue
            parent = float(by[sequence,PARENT,'final_full',EIGHT]['se3_ate_rmse'])
            safe = float(by[sequence,SAFEP1,'final_full',EIGHT]['se3_ate_rmse'])
            value = float(by[sequence,arm,'final_full',EIGHT]['se3_ate_rmse'])
            viper_benchmark.append(dict(sequence=sequence,method=arm,support=EIGHT,
                parent_se3=parent,safep1_se3=safe,se3=value,
                within_parent_5pct=value<=1.05*parent,meets_safep1=value<=safe,
                safep1_reduction_pct=100*(1-safe/parent),b1c_reduction_pct=100*(1-value/parent)))
    csvwrite(OUT/'VIPER_SAFEP1_BENCHMARK.csv',viper_benchmark)
    eligible = []
    millimetric = []
    for arm in TOP25_ARMS:
        failed = [row for row in checks if row['method']==arm and not row['passed']]
        bad_benchmark = [row for row in viper_benchmark if row['method']==arm and not row['meets_safep1']]
        if not failed and not bad_benchmark:
            eligible.append(arm)
        unique = {(row['sequence'],row['stage'],row['gate']) for row in failed}
        if (len(unique)==1 and not bad_benchmark and all(row['unit']=='m'
                and row['absolute_threshold_excess'] is not None
                and row['absolute_threshold_excess']<=.001 for row in failed)):
            millimetric.append(dict(method=arm,checks=failed,
                support_sensitive=len({r['support'] for r in failed})<len(SUPPORTS),
                interpretation='Near-threshold result. Explanation requires evidence; no automatic waiver.'))
    record = dict(status='PASS' if eligible else 'FAIL',B2_started=False,
        recommended_for_B2=eligible,near_threshold_diagnostics=millimetric,
        declared_scope=dict(real_sequences=9,viper_windows=4,seed=43),support_for_history=EIGHT,
        original_gates=counts,additional_viper_benchmark=viper_benchmark,
        Stage2C_full_real_gate='NOT_EVALUATED_ON_12_REAL_SEQUENCES')
    write(OUT/'B1C_GATE_ASSESSMENT.json',record)
    return record


def main():
    scoring = read_json(OUT/'SCORING_COMPLETE.json')
    assert scoring['status']=='COMPLETE' and scoring['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    rows = csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by = {(row['sequence'],row['method'],row['stage'],row['support']):row for row in rows}
    assert len(rows)==len(by)==780
    metadata = {row['sequence']:row for row in read_json(HERE/'INPUTS_FROZEN.json')['sequences']}
    matrix = read_json(HERE/'MATRIX_COMPLETE.json')
    audit_rows, weights = audit(matrix,metadata)
    _, checks, counts = compare(by)
    evidence = collect_anchor_evidence(matrix)
    matched_frontend = compare_shared_frontend(matrix)
    decision = evaluate_admission(by,checks,counts)
    csvwrite(OUT/'NIGHT_DIAGNOSTICS.csv',[row for row in rows if row['sequence']==NIGHT])
    methods = (PARENT,*HISTORICAL_ARMS,*NEW_ARMS)
    labels = [SHORT[arm] for arm in methods]

    def cell(sequence,stage,field,arm):
        return float(by[sequence,arm,stage,EIGHT][field])

    def values(sequence,stage,field):
        return [f'{cell(sequence,stage,field,arm):.5f}' for arm in methods]

    target_data = [
        dict(sequence=sequence,method=arm,stage=stage,
             **{field:cell(sequence,stage,field,arm) for field in FIELDS})
        for sequence in TARGET for stage in GATE_STAGES for arm in methods
    ]
    csvwrite(OUT/'TARGET_SCALE_AND_SHAPE.csv',target_data)
    gate_rows = []
    for row in counts:
        benchmark = [r for r in decision['additional_viper_benchmark'] if r['method']==row['method']]
        groups = row['groups']
        gate_rows.append([SHORT[row['method']], {FOUR:'Common 4',EIGHT:'Common 8'}.get(row['support'],'Own'),
          f'{row["passed"]}/41',
          *[f'{groups[k]["passed"]}/{groups[k]["total"]}' for k in (
            'TARGET_SE3_IMPROVEMENT','TARGET_ABS_LOG_SCALE','CANARY_SE3_NONREGRESSION',
            'CANARY_SIM3_NONREGRESSION','STATIC_SCALE_RATIO','VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION')],
          f'{sum(r["meets_safep1"] for r in benchmark)}/3'])
    real = [s for s in SEQUENCES if s not in VIPER]
    real_rows = []
    for arm in (*NEW_ARMS,SAFEP1):
        wins = sum(cell(s,'final_full','se3_ate_rmse',arm)<=cell(s,'final_full','se3_ate_rmse',PARENT) for s in real)
        sim3 = sum(cell(s,'final_full','sim3_ate_rmse',arm)<=1.05*cell(s,'final_full','sim3_ate_rmse',PARENT) for s in real)
        real_rows.append(dict(method=arm,real_sequences=len(real),final_SE3_at_or_better_than_parent=wins,
                             final_Sim3_within_5pct=sim3))
    csvwrite(OUT/'REAL_NINE_DIAGNOSTICS.csv',real_rows)

    admissions = decision['recommended_for_B2']
    heading = ('Recommend B2 for '+', '.join(SHORT[arm] for arm in admissions)+'.' if admissions
               else 'Neither Top25 schedule passed the full B2 admission checks.')
    all_calls = sum(row['online_weighted_calls'] for row in audit_rows)
    max_gpu = max(row['peak_gpu_used_mib'] for row in weights)
    anchors = []
    for sequence in (*TARGET, *VIPER):
        for arm in (SAFEP1,HIST_CONFLUENCE,TOP25,LITE):
            row = evidence[sequence,arm]
            def optional(value):
                return '—' if value is None else f'{value:.3f}'
            anchors.append([VIPER.get(sequence,sequence),SHORT[arm],row['filter_mode'],
                row['pass1_px_cs_raw'] if row['pass1_px_cs_raw'] is not None else row['pass1_px_kept'],
                row['pass1_px_kept'],optional(row['pass1_z_med_cs_raw']),optional(row['pass1_z_med_filtered']),
                f'{row["s_restore"]:.5f}'])
    report = [
        '# Stage B1c · Norm98SafeCap and Top25 Final BA',
        '',
        f'**{heading}** The experiment contains 39 new runs on seed 43, with 13 frozen parents. '
        'The eight-method comparison also includes 52 frozen B1b and Stage 2C outputs. B2 remains unstarted.',
        '',
        'All three new arms share A5, per-frame z₀ = max(3 m, 1.5 × Q25), a 0.12 range-factor floor, and the valid-pixel P98 normalization. '
        'The online gamma budget targets 0.60 with a 2× multiplier cap and an absolute 0.010 cap that never reduces the existing base. '
        'The two Top25 schedules use the same filtered CleanStatic anchors for both Pass 1 supervision and gauge restoration. '
        'They differ in the allocation of the 19 native Final BA calls and the Pass 1 ceiling.',
        '',
        '## Final full SE3 ATE on eight-method common support',
        '',
        'Real sequences are in meters, and VIPER uses game units.',
        '',
        table(['Sequence',*labels],[[VIPER.get(seq,seq),*values(seq,'final_full','se3_ate_rmse')] for seq in SEQUENCES]),
        '',
        '## Target sequences on eight-method common support',
        '',
        'Each cell gives alignment scale, SE3 ATE and Sim3 ATE in that order. The scale is the factor the evaluator applies to align predicted positions to GT.',
        '',
        table(['Sequence','Stage',*labels],[[seq,stage,*[
            f'{cell(seq,stage,"alignment_scale",arm):.5f} / {cell(seq,stage,"se3_ate_rmse",arm):.5f} / {cell(seq,stage,"sim3_ate_rmse",arm):.5f}'
            for arm in methods]] for seq in TARGET for stage in GATE_STAGES]),
        '',
        '## Canary SE3 and Sim3',
        '',
        'Each cell gives SE3 ATE followed by Sim3 ATE in meters on eight-method common support.',
        '',
        table(['Sequence','Stage',*labels],[[seq,stage,*[
            f'{cell(seq,stage,"se3_ate_rmse",arm):.5f} / {cell(seq,stage,"sim3_ate_rmse",arm):.5f}'
            for arm in methods]] for seq in CANARY for stage in GATE_STAGES]),
        '',
        '## VIPER shape and scale',
        '',
        table(['Window','Metric',*labels],[[VIPER[seq],metric,*values(seq,'final_full',metric)]
            for seq in VIPER for metric in ('sim3_ate_rmse','alignment_scale','raw_path_ratio')]),
        '',
        table(['Window','Candidate','SE3 vs Parent','SE3 vs SafeP1','B1c reduction','SafeP1 reduction'],[
            [VIPER[row['sequence']],SHORT[row['method']],f'{row["se3"]/row["parent_se3"]:.3f}×',
             f'{row["se3"]/row["safep1_se3"]:.3f}×',f'{row["b1c_reduction_pct"]:.1f}%',f'{row["safep1_reduction_pct"]:.1f}%']
            for row in decision['additional_viper_benchmark']]),
        '',
        '## Filtered anchor and gauge evidence',
        '',
        'Anchor depth medians come from reciprocal Metric3D disparity on the selected pixels. '
        's_restore rescales the map and camera translation after Final BA. It is an internal gauge correction, separate from the evaluator’s alignment scale. '
        'Historical CleanStatic rows report their selected count in both count columns. They did not record depth medians.',
        '',
        table(['Sequence','Method','Selection','CS pixels','Anchors','CS median depth','Anchor median depth','s_restore'],anchors),
        '',
        '## Preregistered gates and B2 recommendation',
        '',
        table(['Method','Support','Original 41','Target SE3','Target scale','Canary SE3','Canary Sim3','Static scale','Protected VIPER','Matches SafeP1 VIPER'],gate_rows),
        '',
        table(['Method','Real final SE3 ≤ Parent','Real final Sim3 ≤ 1.05× Parent'],[
            [SHORT[row['method']],f'{row["final_SE3_at_or_better_than_parent"]}/9',f'{row["final_Sim3_within_5pct"]}/9'] for row in real_rows]),
        '',
        'The primary report uses eight-method common support and retains the original four-method and own-support results. '
        'The B2 decision requires the original 41 checks and verifies the three protected VIPER outcomes against frozen SafeP1. '
        'Only nine of the twelve Stage 2C real sequences are present here. This design uses one seed.',
        '',
        '## Contract and paired-run checks',
        '',
        f'All 104 scored runs cover their full input. The 39 new runs completed {all_calls:,} weighted online BA calls and 741 native Final BA calls. '
        f'Peak GPU use was {max_gpu:,} MiB. The independently rescored 195 historical sequence/arm/stage rows reproduce their frozen metrics. '
        'Both schedules passed initialization passthrough, native Final dispatch, flipped-depth reproducibility, and extension parity on the GPU.',
        '',
        f'Matched frontend traces have bitwise-identical pre-Final states in '
        f'{sum(row["pre_final_state_sha256_identical"] for row in matched_frontend)}/{len(matched_frontend)} new NativeFinal–Top25 pairs. '
        'The matched-frontend audit records the raw online translation differences that remain when comparing final schedules.',
        '',
        'The output seal was verified before scoring. The remote RTX 3090 remained online, and its final receipt confirms cleanup and an idle GPU.',
        ''
    ]
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(report),encoding='utf-8')
    for row in counts:
        if row['support']==EIGHT:
            print(row['method'],f'{row["passed"]}/41',row['groups']['VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION'])
    print('B1C_REPORT_COMPLETE',decision['status'],flush=True)


if __name__=='__main__':
    main()
