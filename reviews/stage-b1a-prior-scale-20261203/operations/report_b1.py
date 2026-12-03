"""B1a comparison on each arm's output and common timestamps."""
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
from protocol import ARMS, NEW_ARMS, PARENT, UNIFORM, A5, RANGE, SEQUENCES, TARGET, CANARY

OUT = HERE / 'scoring'
COMMON = 'INTERSECTION_OF_ALL_FOUR_METHODS'
SUPPORTS = ('OWN_OUTPUT_SUPPORT', COMMON)
STAGES = ('online_keyframes', 'final_keyframes', 'final_full')
GATE_STAGES = ('online_keyframes', 'final_full')
SHORT = {PARENT: 'Parent', UNIFORM: 'Uniform', A5: 'A5', RANGE: 'A5 + Range'}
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
        assert len(final) == 19 and all(not row['metric_depth_reg'] for row in final)
        assert all(row['gamma_depth_effective'] == params['gamma_depth'] and
                   row['gamma_prior_effective'] == params['gamma_prior'] for row in final)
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
                                peak_gpu_used_mib=attempt['peak_gpu_used_mib']))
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
    assert len(full) == 52 and all(row['full_input_index_coverage']=='True' and row['finite']=='True' for row in full)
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
                    uniform = by[sequence, UNIFORM, stage, support]
                    for baseline, reference in [(PARENT,parent), (UNIFORM,uniform)]:
                        if baseline == arm:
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
    eligible = [arm for arm in (A5,RANGE) if all(not row['failed'] for row in counts if row['method']==arm)]
    write(OUT/'B1A_GATE_ASSESSMENT.json',dict(status='PASS' if eligible else 'FAIL', eligible=eligible,
          thresholds_from_preregistration=True, primary_support=COMMON,
          gates_by_method_and_support=counts, B1b_started=False, B2_started=False))
    return paired, counts, eligible


def main():
    scoring = read_json(OUT / 'SCORING_COMPLETE.json')
    assert scoring['status']=='COMPLETE' and scoring['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    rows = csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by = {(row['sequence'],row['method'],row['stage'],row['support']):row for row in rows}
    assert len(rows)==len(by)==312
    metadata = {row['sequence']:row for row in read_json(HERE/'INPUTS_FROZEN.json')['sequences']}
    matrix = read_json(HERE/'MATRIX_COMPLETE.json')
    audit_rows, weights = audit(matrix, metadata)
    paired, counts, eligible = compare(by)
    csvwrite(OUT/'NIGHT_DIAGNOSTICS.csv',[row for row in rows if row['sequence']==NIGHT])
    headers = ['Sequence','Parent','Uniform','A5','A5 + Range']
    full = []
    for seq in SEQUENCES:
        full.append([VIPER.get(seq,seq), *[f"{float(by[seq,arm,'final_full',COMMON]['se3_ate_rmse']):.5f}" for arm in ARMS]])
    target = []
    for seq in TARGET:
        for stage in GATE_STAGES:
            target.append([seq,stage,*[f"{float(by[seq,arm,stage,COMMON]['alignment_scale']):.4f}" for arm in ARMS]])
    comparison = []
    for seq in SEQUENCES:
        uniform = by[seq,UNIFORM,'final_full',COMMON]
        baseline = float(uniform['se3_ate_rmse'])
        comparison.append([VIPER.get(seq,seq),*[f"{100*(float(by[seq,arm,'final_full',COMMON]['se3_ate_rmse'])/baseline-1):+.1f}%" for arm in (A5,RANGE)]])
    gate_rows = [[SHORT[row['method']], 'Common' if row['support']==COMMON else 'Own',
                  f"{row['passed']}/{row['total']}",
                  *[f"{row['groups'][key]['passed']}/{row['groups'][key]['total']}" for key in (
                    'TARGET_SE3_IMPROVEMENT','TARGET_ABS_LOG_SCALE','CANARY_SE3_NONREGRESSION',
                    'CANARY_SIM3_NONREGRESSION','STATIC_SCALE_RATIO','VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION')]]
                 for row in counts]
    runtime = []
    for arm in NEW_ARMS:
        group = [row for row in weights if row['method']==arm]
        city = [row for row in group if row['sequence'].startswith('downtown')]
        runtime.append([SHORT[arm],f"{statistics.mean(row['mean_valid_strength_per_BA'] for row in group):.3f}",
                        f"{min(row['mean_valid_strength_per_BA'] for row in group):.3f}–{max(row['mean_valid_strength_per_BA'] for row in group):.3f}",
                        f"{statistics.median(row['runtime_seconds'] for row in city):.1f}",
                        max(row['peak_gpu_used_mib'] for row in group)])
    elapsed = sum(row['runtime_seconds'] for row in audit_rows if not row['reused']) / 3600
    peak = max(row['peak_gpu_used_mib'] for row in weights)
    probe = read_json(HERE/'GPU_CONTRACT_PROBES_PASS.json')
    worst = max(row['max_abs'] for row in probe['BA']['comparisons'])
    nightly = [by[NIGHT,a,'final_full',COMMON] for a in ARMS]
    night_rows = [[SHORT[a],*[f"{float(row[k]):.4f}" for k in FIELDS]] for a,row in zip(ARMS,nightly)]
    report = [
        '# Stage B1a · Online Metric3D prior weighting',
        '',
        '**All 39 new runs completed. No candidate cleared the preregistered gates.** A5 + Range lowered final SE3 ATE on all three target Downtown sequences. For walking_halfsphere, it increased online SE3 ATE by 19.4% and moved the alignment scale farther from 1. The three protected VIPER windows failed the 5% SE3 margin for all new arms. B1b and B2 remain unstarted.',
        '',
        'The comparison uses one seed (43), 13 frozen M3D_FocalFix references, and three new arms. Uniform uses prior strength 0.36. A5 uses TASK011B ValidityAwareMax on Metric3D confidence and horizontal flip disagreement. A5 + Range multiplies A5 by a distance factor using z₀ = 3 m and a 0.05 floor on the factor. The floor and numerical interpretations of material scale improvement and canary regression were chosen and sealed before GPU runs. Online weighting covers both initialization stages and the frontend main loop. Native U/W, prior-free Final BA (7 + 12), and Filler are inherited.',
        '',
        '## Final full trajectory SE3 ATE',
        '',
        'All four methods share scored timestamps. Units are meters for real-world sequences and game units for VIPER.',
        '',
        table(headers,full),
        '',
        '## Target alignment scale',
        '',
        'An alignment scale of 1 means no global rescaling is needed. The target gate requires a reduction of at least 10% in absolute log-scale error and a lower SE3 ATE on every target at both stages.',
        '',
        table(['Sequence','Stage',*headers[1:]],target),
        '',
        '## Comparison with Uniform 0.36',
        '',
        'Final SE3 ATE change on common support. Negative values indicate lower error. A5 brings mixed changes against Uniform. Range gives a stronger improvement on the target Downtown sequences and larger SE3 losses on Day, Rain, and Snow. Actual average weights differ across the arms, so this design does not isolate the effect of spatial selection at equal weight.',
        '',
        table(['Sequence','A5 vs Uniform','A5 + Range vs Uniform'],comparison),
        '',
        table(['Method','Mean valid strength','Sequence range','Median Downtown wall seconds','Peak MiB'],runtime),
        '',
        'The strength summary averages the online BA receipts over the valid prior pixels of current keyframe slots. Each BA call has equal weight within its sequence. The wall clock includes the full run from process launch through output saving. These runs test causal processing. They do not establish real-time throughput.',
        '',
        '## Preregistered gates',
        '',
        table(['Arm','Support','Total','Target SE3','Target scale','Canary SE3','Canary Sim3','Static scale','VIPER Day/Rain/Snow'],gate_rows),
        '',
        'Canary gates apply to downtown1, downtown3, bonn_crowd, walking_xyz and sitting_static at online_keyframes and final_full. The upper relative margin is 5% for SE3 and Sim3. sitting_static also requires its scale ratio to stay in [0.5, 2]. The CSV contains every gate decision and threshold. Night010 is reported separately.',
        '',
        '## Night010',
        '',
        table(['Arm','SE3 ATE','Sim3 ATE','Alignment scale','Raw path ratio'],night_rows),
        '',
        'Range reduced both Night errors and improved global scale. The remaining alignment scale is about 8.95 and the raw path remains much shorter than the reference. Rain shows an opposite effect across metrics: Range improves shape after rescaling to 0.09158 Sim3 ATE, while SE3 rises to 10.7267 and the required scale reaches about 6.01.',
        '',
        '## Verification',
        '',
        f'Local and remote CPU tests passed 10/10 each. The isolated GPU check used actual first-local-BA input. Its worst absolute difference was {worst:.3g}, with rtol 1e-4 and atol 1e-5. The first Metric3D probe returned zero depth and low-resolution disparity difference and restored CPU/CUDA/Python/NumPy RNG states. All 39 new outputs passed dispatch and configuration audits, and all 52 trajectories cover every frozen input frame. The complete GPU runs totaled {elapsed:.2f} hours and peaked at {peak:,} MiB.',
        '',
        f'The 1,529-file pre-GT seal was reverified before scoring. The {scoring["historical_reproduction_rows"]} parent sequence/stage rows reproduced the historical metrics with zero difference. The expanded packet includes 312 rows on own and four-method common support, all three stages, aligned and raw RPE, trajectory coverage, weight and resource telemetry, and the independent CPU scoring code. Downtown2/6/7 retain the frozen RGB time interval and the historical 0.1 s one-to-one GT match.',
        '',
        'The RTX 3090 instance was kept online. The power receipt records GPU idle and cleanup status.',
        ''
    ]
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(report),encoding='utf-8')
    print('B1A_REPORT_COMPLETE', 'PASS' if eligible else 'FAIL')
    for row in counts:
        print(row['method'],row['support'],f"{row['passed']}/{row['total']}")


if __name__=='__main__':
    main()
