"""B1b preregistered gates, trajectory support and online/final ablations."""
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
from protocol import (ARMS, NEW_ARMS, PARENT, NORM, BUDGET, CONFLUENCE, RANGE_HISTORY,
                      SAFEP1, SEQUENCES, TARGET, CANARY)

OUT = HERE / 'scoring'
COMMON = 'INTERSECTION_OF_ALL_FOUR_METHODS'
FIVE = 'INTERSECTION_OF_ALL_FIVE_METHODS'
ORTH = 'ORTHOGONAL_PARENT_BUDGET_SAFEP1_CONFLUENCE'
SUPPORTS = ('OWN_OUTPUT_SUPPORT', COMMON, FIVE)
STAGES = ('online_keyframes', 'final_keyframes', 'final_full')
GATE_STAGES = ('online_keyframes', 'final_full')
SHORT = {PARENT:'Parent',NORM:'Norm98',BUDGET:'GammaBudget',CONFLUENCE:'Confluence',
         RANGE_HISTORY:'B1a Range',SAFEP1:'Stage 2C SafeP1'}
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
        if arm != CONFLUENCE:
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
                                norm98_median=statistics.median(row['norm98'] for row in depth) if arm==NORM else None,
                                median_gamma_multiplier=statistics.median(row['k_budget'] for row in online),
                                gamma_cap_fraction=sum(row['k_budget']==4. for row in online)/len(online),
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
    assert len(full) == 78 and all(row['full_input_index_coverage']=='True' and row['finite']=='True' for row in full)
    write(OUT / 'TELEMETRY_AUDIT.json', dict(status='PASS', runs=52, new_runs=39, reused_runs=13,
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
                    old_range = by[sequence, RANGE_HISTORY, stage, support] if support!=COMMON else None
                    for baseline, reference in [(PARENT,parent), (RANGE_HISTORY,old_range)]:
                        if reference is None:
                            continue
                        row = dict(sequence=sequence, method=arm, reference=baseline, stage=stage, support=support, unit=result['unit'])
                        for field in FIELDS:
                            new, old = float(result[field]), float(reference[field])
                            row.update({field+'_candidate':new, field+'_reference':old, field+'_delta':new-old,
                                        field+'_ratio':new/old if old else None})
                        row.update(candidate_abs_log_scale=abs(math.log(float(result['alignment_scale']))),
                                   reference_abs_log_scale=abs(math.log(float(reference['alignment_scale']))))
                        paired.append(row)
                    def add(gate, value, limit, strict=False):
                        checks.append(dict(sequence=sequence,method=arm,stage=stage,support=support,gate=gate,
                                           value=value,maximum=limit,passed=value<limit if strict else value<=limit))
                    se3 = float(result['se3_ate_rmse']) / float(parent['se3_ate_rmse'])
                    sim3 = float(result['sim3_ate_rmse']) / float(parent['sim3_ate_rmse'])
                    scale = float(result['alignment_scale'])
                    base_scale = float(parent['alignment_scale'])
                    if sequence in TARGET and stage in GATE_STAGES:
                        add('TARGET_SE3_IMPROVEMENT',se3,1.,strict=True)
                        add('TARGET_ABS_LOG_SCALE',abs(math.log(scale)),.90*abs(math.log(base_scale)))
                    if sequence in CANARY and stage in GATE_STAGES:
                        add('CANARY_SE3_NONREGRESSION',se3,1.05)
                        add('CANARY_SIM3_NONREGRESSION',sim3,1.05)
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
    eligible = [arm for arm in NEW_ARMS if all(not row['failed'] for row in counts if row['method']==arm)]
    write(OUT/'B1B_GATE_ASSESSMENT.json',dict(status='PASS' if eligible else 'FAIL', eligible=eligible,
          thresholds_from_preregistration=True, primary_support=COMMON,
          gates_by_method_and_support=counts, B1b_started=True, B2_started=False))
    return paired, counts, eligible

def review_metrics(by, weights, counts, eligible):
    comparison = []
    for sequence in SEQUENCES:
        for stage in STAGES:
            cells = {arm:by[sequence,arm,stage,ORTH] for arm in (PARENT,BUDGET,SAFEP1,CONFLUENCE)}
            row = dict(sequence=sequence,stage=stage,support=ORTH,unit=cells[PARENT]['unit'])
            for field in FIELDS + ('abs_log_scale',):
                values = {
                    arm:abs(math.log(float(item['alignment_scale']))) if field=='abs_log_scale' else float(item[field])
                    for arm,item in cells.items()
                }
                p, b, f, c = (values[arm] for arm in (PARENT,BUDGET,SAFEP1,CONFLUENCE))
                row.update({field+'_parent':p,field+'_budget':b,field+'_safep1':f,field+'_confluence':c,
                            field+'_online_only_delta':b-p,field+'_final_only_delta':f-p,
                            field+'_with_online_final_delta':c-b,field+'_with_final_online_delta':c-f,
                            field+'_interaction':c-b-f+p})
            comparison.append(row)
    csvwrite(OUT/'ORTHOGONAL_EFFECTS.csv',comparison)
    real = [s for s in SEQUENCES if s not in VIPER]
    real_counts = []
    for arm in NEW_ARMS+(SAFEP1,):
        support = FIVE if arm!=SAFEP1 else ORTH
        checks = {}
        for sequence in real:
            ref = by[sequence,PARENT,'final_full',support]
            res = by[sequence,arm,'final_full',support]
            checks[sequence] = dict(
                SE3=float(res['se3_ate_rmse'])<=float(ref['se3_ate_rmse']),
                Sim3=float(res['sim3_ate_rmse'])<=1.05*float(ref['sim3_ate_rmse']))
        real_counts.append(dict(method=arm,support=support,observed_real_total=len(real),
                                final_SE3_wins=sum(row['SE3'] for row in checks.values()),
                                final_Sim3_nonregressions=sum(row['Sim3'] for row in checks.values()),
                                sequence_checks=checks))
    report_status = dict(status='PASS' if eligible else 'FAIL',eligible_for_pilot_gate=eligible,
                         full_Stage2C_12_real_gate='NOT_ASSESSED_9_REAL_SEQUENCES_IN_B1B',
                         B2_started=False,real_9_diagnostics=real_counts,
                         missing_real_sequences=['bonn_balloon','downtown4','downtown5'])
    write(OUT/'B1B_ADVANCEMENT_ASSESSMENT.json',report_status)

    methods = (PARENT,RANGE_HISTORY,*NEW_ARMS)
    labels = [SHORT[arm] for arm in methods]
    def values(sequence,stage,support,field,arms):
        return [f"{float(by[sequence,arm,stage,support][field]):.5f}" for arm in arms]

    gate_rows = [[SHORT[row['method']],row['support'].split('INTERSECTION_OF_ALL_')[-1],
                  f"{row['passed']}/{row['total']}",
                  *[f"{row['groups'][key]['passed']}/{row['groups'][key]['total']}" for key in (
                    'TARGET_SE3_IMPROVEMENT','TARGET_ABS_LOG_SCALE','CANARY_SE3_NONREGRESSION',
                    'CANARY_SIM3_NONREGRESSION','STATIC_SCALE_RATIO','VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION')]]
                 for row in counts]
    runtime = []
    for arm in NEW_ARMS:
        group = [row for row in weights if row['method']==arm]
        for domain in ('real','VIPER'):
            selected = [row for row in group if (row['sequence'] in VIPER)==(domain=='VIPER')]
            runtime.append([SHORT[arm],domain,
                            f"{statistics.median(row['median_z0'] for row in selected):.3f}",
                            f"{statistics.mean(row['mean_valid_strength_per_BA'] for row in selected):.3f}",
                            f"{statistics.mean(row['mean_effective_strength'] for row in selected):.3f}",
                            f"{statistics.mean(row['gamma_cap_fraction'] for row in selected):.1%}",
                            f"{statistics.median(row['runtime_seconds'] for row in selected):.1f}",
                            max(row['peak_gpu_used_mib'] for row in selected)])
    entries = [
        '# Stage B1b · Adaptive depth prior and SafeP1 confluence',
        '',
        f"**{'Pilot gate passed by '+', '.join(SHORT[arm] for arm in eligible) if eligible else 'No arm passed all 41 pilot checks'}.** "
        'The matrix contains 39 new seed-43 runs and 13 frozen parents. The review also includes 13 B1a Range and 13 Stage 2C SafeP1 outputs.',
        '',
        'The three new arms use the native Metric3D depth with A5 and a per-frame distance factor. '
        'Norm98 divides by the 98th percentile on full-resolution valid pixels before native grid sampling. '
        'Its divisor falls back to one below 64 valid pixels. GammaBudget and Confluence apply the same unnormalized weights and multiply online gamma_depth by a factor capped at four. '
        'Their mean effective strength depends on how often the cap is reached. Both initialization stages use native BA. Confluence uses the frozen SafeP1 final backend with seven anchored and twelve free native calls.',
        '',
        '## Final full SE3 ATE · five-method common support',
        '',
        'Real-world units are meters. VIPER uses game units.',
        '',
        table(['Sequence',*labels],[[VIPER.get(sequence,sequence),*values(sequence,'final_full',FIVE,'se3_ate_rmse',methods)]
                                     for sequence in SEQUENCES]),
        '',
        '## Target scale and error',
        '',
        'Each cell lists alignment scale and SE3 ATE on the same five-method support. Alignment scale 1 means no rescaling is needed.',
        '',
        table(['Sequence','Stage',*labels],[[sequence,stage,*[
            a+' / '+b for a,b in zip(values(sequence,stage,FIVE,'alignment_scale',methods),
                                   values(sequence,stage,FIVE,'se3_ate_rmse',methods))]]
            for sequence in TARGET for stage in GATE_STAGES]),
        '',
        '## Downtown canary shape',
        '',
        table(['Sequence','Stage',*labels],[[sequence,stage,*values(sequence,stage,FIVE,'sim3_ate_rmse',methods)]
            for sequence in ('downtown1','downtown3') for stage in GATE_STAGES]),
        '',
        '## VIPER scale and shape',
        '',
        table(['Window','Metric',*labels],[[VIPER[sequence],field,*values(sequence,'final_full',FIVE,field,methods)]
            for sequence in VIPER for field in ('sim3_ate_rmse','alignment_scale','raw_path_ratio')]),
        '',
        '## GammaBudget and SafeP1 combination',
        '',
        'The four rows of the factorial comparison are Parent, GammaBudget, Stage 2C SafeP1, and Confluence. '
        'The interaction in the CSV is Confluence minus GammaBudget minus SafeP1 plus Parent on exactly the same timestamps. '
        'Online keyframe differences between GammaBudget and Confluence reflect run variation because their online algorithms are identical and Final BA occurs later.',
        '',
        table(['Sequence','Parent','GammaBudget','SafeP1','Confluence','SE3 interaction'],[
            [VIPER.get(row['sequence'],row['sequence']),*[f"{row['se3_ate_rmse_'+arm]:.5f}" for arm in ('parent','budget','safep1','confluence','interaction')]]
            for row in comparison if row['stage']=='final_full']),
        '',
        '## Original B1a gates',
        '',
        table(['Arm','Support','Total','Target SE3','Target scale','Canary SE3','Canary Sim3','Static scale','VIPER Day/Rain/Snow'],gate_rows),
        '',
        table(['Method','Real final SE3 <= Parent','Real final Sim3 <= 1.05x'],[
            [SHORT[row['method']],f"{row['final_SE3_wins']}/9",f"{row['final_Sim3_nonregressions']}/9"]
            for row in real_counts]),
        '',
        'The full Stage 2C real-world gate needs 12 sequences. The present pilot covers nine and excludes bonn_balloon, downtown4, and downtown5. B2 remained unstarted.',
        '',
        '## Runtime and effective strength',
        '',
        table(['Method','Domain','Median z0','Mean strength','Mean k × strength','Calls at cap','Median wall seconds','Peak MiB'],runtime),
        '',
        'The budget statistic summarizes all valid occupied prior slots in each call. The capped compensation and the underlying disparity regularizer determine the actual update. '
        'The results establish only the behavior at seed 43.',
        '',
        '## Verification',
        '',
        'The complete matrix and historical references passed post-delivery SHA256 verification before any GT scoring. '
        'The evaluator retains the B1a metrics, including raw and aligned RPE. The local and remote CPU checks and the isolated GPU probe are included. '
        'The remote RTX 3090 was left online and idle.',
        ''
    ]
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(entries),encoding='utf-8')


def main():
    scoring = read_json(OUT/'SCORING_COMPLETE.json')
    assert scoring['status']=='COMPLETE' and scoring['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    rows = csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by = {(row['sequence'],row['method'],row['stage'],row['support']):row for row in rows}
    assert len(rows)==len(by)==741
    metadata = {row['sequence']:row for row in read_json(HERE/'INPUTS_FROZEN.json')['sequences']}
    matrix = read_json(HERE/'MATRIX_COMPLETE.json')
    _, weights = audit(matrix,metadata)
    _, counts, eligible = compare(by)
    review_metrics(by,weights,counts,eligible)
    csvwrite(OUT/'NIGHT_DIAGNOSTICS.csv',[row for row in rows if row['sequence']==NIGHT])
    for row in counts:
        if row['support']==FIVE:
            print(row['method'],f"{row['passed']}/{row['total']}")
    print('B1B_REPORT_COMPLETE', 'PASS' if eligible else 'FAIL')


if __name__=='__main__':
    main()


