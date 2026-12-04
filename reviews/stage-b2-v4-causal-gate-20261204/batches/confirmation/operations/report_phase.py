"""Audit and judge a sealed Stage B2-v4 phase."""
import copy
import csv
import json
import math
import numpy as np
from collections import defaultdict
from pathlib import Path

import yaml

from control import HERE, write
from io_utils import sha
from score_pipeline import PAIR,COMMON,HISTORICAL_COMMON,STAGES
from validate_run import validate
from workflow_protocol import *

OUT=HERE/'scoring'
OWN='OWN_OUTPUT_SUPPORT'
SUPPORTS=(OWN,PAIR,COMMON)
FINAL='final_full'
ONLINE='online_keyframes'
VIPER={s:n for s,n in zip((s for s in standard.SEQUENCES if s.startswith('train_')),
                          ('Day004','Night010','Rain031','Snow034'))}
SHORT={CANDIDATE:CANDIDATE,PARENT:'M3D FocalFix',SAFE:'Stage 2C SafeP1'}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def csvread(path):
    with path.open(encoding='utf-8-sig',newline='') as fh:
        return list(csv.DictReader(fh))


def csvwrite(path,rows):
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w',encoding='utf-8-sig',newline='') as fh:
        writer=csv.DictWriter(fh,fields)
        writer.writeheader()
        writer.writerows(rows)


def jsonl(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s]


def audit(complete,metadata):
    runtime={n:r['sha256'] for n,r in read(HERE/'RUNTIME_DEPLOYMENT.json')['files'].items() if n.endswith('.py')}
    coverage={(r['sequence'],int(r['seed']),r['method']):r for r in csvread(OUT/'PREDICTION_COVERAGE_AUDIT.csv')
              if r['stage']==FINAL}
    configs={}
    diagnostics=[]
    receipts=[]
    for r in complete['runs']:
        sequence,seed,arm=r['sequence'],r['seed'],r['arm']
        folder=Path(r['directory'])
        cfg=yaml.safe_load((folder/'config.yaml').read_text(encoding='utf-8'))
        normalized=copy.deepcopy(cfg)
        for field in ('output','input_folder'):
            normalized['data'].pop(field)
        configs[sequence,seed,arm]=normalized
        c=coverage[sequence,seed,arm]
        if arm!=CANDIDATE:
            continue
        checked=validate(folder,{**metadata[sequence],'arm':arm,'seed':seed})
        attempt=read(folder/'attempt.json')
        identity,=jsonl(folder/'telemetry/RUNTIME_IDENTITY.jsonl')
        expected=runtime
        identity_ok=(attempt['runtime_sha256']==expected and 'RTX 3090' in attempt['GPU_identity']
            and PLAN['remote_gpu_uuid'] in attempt['GPU_identity']
            and identity['torch']=='2.1.0+cu118' and identity['cuda']=='11.8' and identity['arm']==RUNTIME_ARM
            and identity['extension_sha256']=='6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e')
        covered=c['full_input_index_coverage']=='True' and c['finite']=='True' and c['unique_and_monotone']=='True'
        metrics_ok=(attempt['status']=='COMPLETE' and attempt['GT_pose_read'] is False
                    and attempt['runtime_arm']==RUNTIME_ARM and checked['BA_calls']==19
                    and checked['CADP_final_calls']==7 and checked['native_final_calls']==12)
        receipt=dict(sequence=sequence,seed=seed,method=arm,reused=r['reused'],coverage=c['pose_coverage'],
            full_input_coverage=covered,identity_ok=identity_ok,dispatch_ok=metrics_ok,
            native_final_calls=checked['native_final_calls'],weighted_final_calls=checked['CADP_final_calls'],
            online_calls=checked['online_filter_calls'],runtime_seconds=attempt['elapsed_seconds'],
            peak_gpu_used_mib=attempt['peak_gpu_used_mib'],passed=covered and identity_ok and metrics_ok)
        receipts.append(receipt)
        tel=folder/'telemetry'
        final,=[x for x in jsonl(tel/'ROUTE2_FILTER_STATS.jsonl') if x['event']=='FINAL_EXIT']
        online=jsonl(tel/'ONLINE_BA_CALLS.jsonl')
        tau=np.asarray([x['consistency_tau'] for x in online])
        gamma=np.asarray([x['gamma_depth_effective'] for x in online])
        strength=np.asarray([x['mean_strength_valid'] for x in online])
        times=np.asarray([x['consistency_gate_seconds']*1000 for x in online])
        refresh_times=times[np.asarray([x['consistency_refreshed'] for x in online],dtype=bool)]
        anchored=[x for x in jsonl(tel/'BA_CALLS.jsonl') if 'call' in x and x['final_pass']==1]
        assert len(anchored)==7
        gamma_final=anchored[0]['gamma_depth_effective']
        assert all(x['gamma_depth_effective']==gamma_final for x in anchored)
        diagnostics.append(dict(sequence=sequence,seed=seed,method=arm,**{
            k:final[k] for k in ('pass1_steps','pass2_calls','gamma_depth_pass1','gamma_pass1_multiplier',
                'strength_mean','pass1_px_kept','gauge_anchor_px','gauge_t25_valid_pixels','gauge_cs_valid_pixels',
                's_t25','s_cs','gauge_abs_log_disagreement','gauge_selection_source','s_restore','applied_scale',
                'deadzone_skipped','final_over_pre_median_ratio')},
            online_tau_mean=float(tau.mean()),online_tau_min=float(tau.min()),online_tau_max=float(tau.max()),
            final_tau=final['consistency_tau'],final_rho=final['consistency_rho'],final_z90=final['consistency_z90'],
            final_tau_agree=final['consistency_tau_agree'],final_tau_range=final['consistency_tau_range'],
            final_confirmed_kf=final['consistency_confirmed_kf'],final_warmup=final['consistency_warmup'],
            online_gamma_mean=float(gamma.mean()),online_gamma_max=float(gamma.max()),
            online_mean_strength=float(strength.mean()),
            online_call_mean_gamma_x_strength=float((gamma*strength).mean()),
            final_pass1_gamma_depth_effective=gamma_final,final_gamma_cap=final['gamma_cap_eff'],
            online_gate_refreshes=len(refresh_times),online_gate_refresh_median_ms=float(np.median(refresh_times)),
            online_gate_refresh_max_ms=float(refresh_times.max()),online_gate_amortized_ms_per_BA=float(times.mean())))
    assert len(coverage)==TOTAL_COUNT and len(receipts)==CANDIDATE_COUNT
    pairs=[]
    for sequence,seed in CASES:
        a=configs[sequence,seed,CANDIDATE]
        p=configs[sequence,seed,PARENT]
        s=configs[sequence,seed,SAFE]
        pairs.append(dict(sequence=sequence,seed=seed,identical_with_parent_except_paths=a==p,
                          identical_with_safep1_except_paths=a==s))
    source=read(HERE/'SOURCE_FINAL_AUDIT.json')
    pre=read(HERE/'POST_SEAL_INTEGRITY_VERIFICATION.json')
    passed=(all(r['passed'] for r in receipts)
            and all(r['full_input_index_coverage']=='True' and r['finite']=='True' for r in coverage.values())
            and all(r['identical_with_parent_except_paths'] and r['identical_with_safep1_except_paths'] for r in pairs)
            and source['status']=='PASS' and pre['status']=='PASS' and not pre['mismatches'])
    csvwrite(OUT/'TELEMETRY_AUDIT.csv',receipts)
    csvwrite(OUT/'PAIRED_CONFIG_AUDIT.csv',pairs)
    csvwrite(OUT/'ROUTE2_DIAGNOSTICS.csv',diagnostics)
    write(OUT/'TELEMETRY_AUDIT.json',dict(status='PASS' if passed else 'FAIL',coverage_rows=len(coverage),
        candidate_runs=len(receipts),new_runs=NEW_COUNT,config_pairs=len(pairs),
        full_candidate_coverage=sum(r['full_input_coverage'] for r in receipts),
        native_final_calls=sum(r['native_final_calls'] for r in receipts),
        weighted_final_calls=sum(r['weighted_final_calls'] for r in receipts),
        peak_gpu_mib=max(r['peak_gpu_used_mib'] for r in receipts),
        runtime_source=source,sealed_output_verification=pre))
    return passed, receipts, diagnostics


def fmt(value,n=5):
    return '—' if value is None else f'{value:.{n}f}'


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |',
                      *['| '+' | '.join(map(str,r))+' |' for r in rows]])


def label(s):
    return VIPER.get(s,s)


def verdict(ok):
    return 'PASS' if ok else 'FAIL'


def value(by,s,a,z,metric,stage=FINAL,support=COMMON):
    return float(by[s,a,z,stage,support][metric])


def sentinel_checks(by,diagnostics):
    route={(r['sequence'],r['seed']):r for r in diagnostics}
    checks=[]
    regimes=[]
    for spec in PLAN['sentinel_bounds']:
        s,z=spec['sequence'],spec['seed']
        diag=route[s,z]
        tau=diag['final_tau']
        regimes.append(dict(sequence=s,seed=z,final_tau=tau,final_rho=diag['final_rho'],final_z90=diag['final_z90'],
            tau_min=spec.get('tau_min'),tau_max=spec.get('tau_max'),
            expected_regime=spec.get('tau_min',0.)<=tau<=spec.get('tau_max',1.),diagnostic_only=True))
        if 'anchor_range' in spec:
            low,high=spec['anchor_range']
            ratio=diag['final_over_pre_median_ratio']
            checks.append(dict(sequence=s,seed=z,support='INTERNAL',metric='final_over_pre_median_ratio',
                value=ratio,minimum=low,maximum=high,passed=low<ratio<high))
        for support in (PAIR,COMMON):
            for key,metric in (('se3','se3_ate_rmse'),('sim3','sim3_ate_rmse')):
                if key not in spec:
                    continue
                row=by.get((s,CANDIDATE,z,FINAL,support))
                observed=float(row[metric]) if row else None
                checks.append(dict(sequence=s,seed=z,support=support,metric=metric,value=observed,
                    minimum=None,maximum=spec[key],passed=observed is not None and observed<spec[key]))
    assert len(checks)==27
    assert set(SENTINEL)=={(r['sequence'],r['seed']) for r in checks}
    return checks,regimes


def formal_checks(by,diagnostics,receipts,contract):
    """Use the frozen Stage 2C rules on the cases and triplets admitted in this phase."""
    cases=CASES
    if PHASE=='confirmation':
        selected=set(PLAN['confirmation_real'])|{s for s in contract['viper']['anchor_sequences'] if (s,43) in CASES}
        cases=tuple((s,z) for s,z in CASES if s in selected)
        assert len(cases)==18
    real_cases=[(s,z) for s,z in cases if s not in VIPER]
    real=contract['real']
    viper=contract['viper']
    z_by_sequence=defaultdict(set)
    for s,z in cases:
        z_by_sequence[s].add(z)
    full_triples={s for s in z_by_sequence if z_by_sequence[s]==set(SEEDS)}
    del z_by_sequence
    selected=set(cases)
    rule_rows=[]
    for support in SUPPORTS:
        def check(gate,s,z,observed,cap,low=None):
            passed=(observed is not None and math.isfinite(observed)
                    and observed<=cap and (low is None or observed>=low))
            rule_rows.append(dict(support=support,gate=gate,sequence=s,seed=z,value=observed,
                minimum=low,maximum=cap,passed=passed,
                used_for_promotion=PHASE!='sentinel'))

        def observed(s,z,arm,metric):
            row=by.get((s,arm,z,FINAL,support))
            return float(row[metric]) if row else None

        def ratio(s,seeds,metric):
            c=[observed(s,z,CANDIDATE,metric) for z in seeds]
            p=[observed(s,z,PARENT,metric) for z in seeds]
            if None in c or None in p or sum(p)<=0:
                return None
            return float(np.mean(c)/np.mean(p))

        for receipt in receipts:
            s,z=receipt['sequence'],receipt['seed']
            if (s,z) in selected:
                check('Complete_finite_100pct_prediction_coverage',s,z,float(receipt['full_input_coverage']),1.,1.)
                kernel_ok=receipt['identity_ok'] and receipt['dispatch_ok']
                check('Hardware_and_dispatch_audit',s,z,float(kernel_ok),1.,1.)

        real_triples=sorted(full_triples-set(VIPER))
        for label,metric in (('SE3','se3_ate_rmse'),('Sim3','sim3_ate_rmse')):
            for s in real_triples:
                check(f'Real_{label}_three_seed_mean_parent_ratio',s,'mean',ratio(s,SEEDS,metric),
                      real[label+'_mean_parent_ratio_max'])
            for s,z in real_cases:
                check(f'Real_{label}_single_pair_parent_ratio',s,z,ratio(s,(z,),metric),
                      real[label+'_pair_parent_ratio_max'])
        for s,cap in real['absolute_caps_mean_and_worst'].items():
            if s in real_triples:
                errors=[observed(s,z,CANDIDATE,'se3_ate_rmse') for z in SEEDS]
                check('Canary_real_SE3_mean_absolute_cap',s,'mean',
                    float(np.mean(errors)) if None not in errors else None,cap)
                check('Canary_real_SE3_worst_seed_absolute_cap',s,'worst',
                    max(errors) if None not in errors else None,cap)
        lo,hi=viper['final_pre_disp_ratio_range']
        for diag in diagnostics:
            s,z=diag['sequence'],diag['seed']
            if (s,z) in selected and s in viper['anchor_sequences']:
                check('VIPER_internal_final_pre_anchor',s,z,diag['final_over_pre_median_ratio'],hi,lo)
        for s in viper['SE3_nonregression_sequences']:
            limit=viper['SE3_mean_and_pair_parent_ratio_max']
            if s in full_triples:
                check('VIPER_SE3_three_seed_mean_parent_ratio',s,'mean',ratio(s,SEEDS,'se3_ate_rmse'),limit)
            for ss,z in cases:
                if ss==s:
                    check('VIPER_SE3_single_pair_parent_ratio',s,z,ratio(s,(z,),'se3_ate_rmse'),limit)
    if PHASE in ('confirmation','full'):
        nreal=5 if PHASE=='confirmation' else 12
        for support in SUPPORTS:
            for label in ('SE3','Sim3'):
                assert sum(r['support']==support and r['gate']==f'Real_{label}_three_seed_mean_parent_ratio'
                           for r in rule_rows)==nreal
                assert sum(r['support']==support and r['gate']==f'Real_{label}_single_pair_parent_ratio'
                           for r in rule_rows)==nreal*3
            assert sum(r['support']==support and r['gate']=='VIPER_internal_final_pre_anchor'
                       for r in rule_rows)==(3 if PHASE=='confirmation' else 6)
    return rule_rows


def final_table(by):
    def formatted(s,z,method):
        row=by.get((s,method,z,FINAL,PAIR))
        return f"{float(row['se3_ate_rmse']):.6f} / {float(row['sim3_ate_rmse']):.6f}" if row else '—'
    return table(['Sequence','Seed','Parent SE3 / Sim3','SafeP1 SE3 / Sim3','Candidate SE3 / Sim3'],[
        [label(s),z,*[formatted(s,z,name) for name in METHODS]] for s,z in CASES])


def triple_summary(by):
    rows=[]
    for s in SEQUENCES:
        for metric in ('se3_ate_rmse','sim3_ate_rmse'):
            for arm in METHODS:
                values=[value(by,s,arm,z,metric,support=COMMON) for z in SEEDS]
                rows.append(dict(sequence=s,method=arm,metric=metric,
                    mean=float(np.mean(values)),sample_sd=float(np.std(values,ddof=1))))
    csvwrite(OUT/'THREE_SEED_SUMMARY.csv',rows)
    by_key={(r['sequence'],r['method'],r['metric']):r for r in rows}
    def cell(s,arm,metric):
        x=by_key[s,arm,metric]
        return f"{x['mean']:.6f} ± {x['sample_sd']:.6f}"
    return table(['Sequence','Metric',*[SHORT[a] for a in METHODS]],[
        [label(s),metric,*[cell(s,a,metric) for a in METHODS]] for s in SEQUENCES
        for metric in ('se3_ate_rmse','sim3_ate_rmse')])


def main():
    scoring=read(OUT/'SCORING_COMPLETE.json')
    complete=read(HERE/'MATRIX_COMPLETE.json')
    assert scoring['status']=='COMPLETE' and scoring['seal_sha256']==complete['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    historical=read(OUT/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
    assert historical['status']=='PASS' and historical['max_abs_difference']==0.
    rows=csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by={(r['sequence'],r['method'],int(r['seed']),r['stage'],r['support']):r for r in rows}
    assert len(by)==len(rows)==scoring['row_count']
    metadata={x['sequence']:x for x in read(HERE/'INPUTS_FROZEN.json')['sequences']}
    contract=read(HERE/'STAGE2C_FINAL_FULL_CONTRACT.json')
    engine,receipts,diagnostics=audit(complete,metadata)
    sentinel,regimes=sentinel_checks(by,diagnostics)
    csvwrite(OUT/'SENTINEL_COMPARISON.csv',sentinel)
    csvwrite(OUT/'SENTINEL_REGIME_DIAGNOSTICS.csv',regimes)
    formal=formal_checks(by,diagnostics,receipts,contract)
    csvwrite(OUT/'STAGE2C_FINAL_FULL_CHECKLIST.csv',formal)
    families=defaultdict(list)
    for row in formal:
        families[row['support'],row['gate']].append(row)
    counts=[dict(support=support,gate=gate,passed=sum(r['passed'] for r in items),total=len(items),
                 misses=' / '.join(f"{r['sequence']}/{r['seed']}" for r in items if not r['passed']))
        for (support,gate),items in families.items()]
    csvwrite(OUT/'FORMAL_GATE_SUMMARY.csv',counts)
    case_passed=sum(all(r['passed'] for r in sentinel if (r['sequence'],r['seed'])==(s,z))
                    for s,z in SENTINEL)
    applicable=[r for r in formal if r['used_for_promotion']]
    passed=engine and case_passed==len(SENTINEL) and all(r['passed'] for r in applicable)
    decision=dict(status=verdict(passed),phase=PHASE,candidate=CANDIDATE,engineering_pass=engine,
        newly_executed=NEW_COUNT,reused=len(REUSE_CASES),total_candidate_runs=CANDIDATE_COUNT,
        sentinel_cases_passed=case_passed,sentinel_cases_total=len(SENTINEL),
        sentinel_checks_passed=sum(r['passed'] for r in sentinel),sentinel_checks_total=len(sentinel),
        formal_metric_checks_passed=sum(r['passed'] for r in applicable),formal_metric_checks_total=len(applicable),
        expected_regimes_matched=sum(r['expected_regime'] for r in regimes),
        frozen_history_rows_reproduced=historical['rows'],pre_GT_seal_sha256=scoring['seal_sha256'])
    write(OUT/'PHASE_GATE.json',decision)
    lines=[f'# Stage B2-v4 {PHASE.title()}','',
        f'**{decision["status"]}**. This phase has {NEW_COUNT} new runs, {len(REUSE_CASES)} sealed reuses, '
        f'and {HISTORY_COUNT} frozen references. It passed {case_passed}/{len(SENTINEL)} sentinel cases.',
        '', '## Sentinel checks on final full trajectories','',
        table(['Sequence','Seed','Support','Metric','Measured','Lower','Upper','Result'],
        [[label(r['sequence']),r['seed'],r['support'],r['metric'],fmt(r['value'],7),
          fmt(r['minimum'],7),fmt(r['maximum'],7),verdict(r['passed'])] for r in sentinel]),
        '', '## Stage 2C checks','',
        'Phase 1 includes the applicable Stage 2C rows as diagnostics. Phase 2 and Phase 3 require their formal rows to pass.',
        '',
        table(['Support','Gate','Passed','Failed cases'],
          [[r['support'],r['gate'],f'{r["passed"]}/{r["total"]}',r['misses'] or '—'] for r in counts]),
        '', '## Causal agreement and effective gamma','',
        'The expected tau regimes are diagnostic. Online budgets use confirmed slots and Final Pass 1 includes every final keyframe.',
        '',
        table(['Sequence','Seed','Mean online tau','Final tau','Final rho','Final z90','Online mean gamma','Final Pass 1 gamma','Final / pre'],
          [[label(r['sequence']),r['seed'],*[fmt(r[key],6) for key in ('online_tau_mean','final_tau','final_rho','final_z90',
            'online_gamma_mean','final_pass1_gamma_depth_effective','final_over_pre_median_ratio')]] for r in diagnostics]),
        '', '## Final full comparison on pairwise common poses','',
        'Real ATE is in meters. VIPER ATE is in game units.',
        '',final_table(by)]
    if PHASE=='full':
        lines+=['','## Three-seed means and sample standard deviations','',triple_summary(by)]
    lines+=['','## Reproducibility','',
        f'{historical["rows"]} Stage 2C metric rows reproduced with zero numeric difference. '
        'The phase was sealed before scoring. The GT-free runtime audit checks slot exclusion, cached gate updates, dampings, '
        'frozen dispatch and restoration against the received logs.',
        '']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    print('PHASE_GATE',PHASE,decision['status'],f'{case_passed}/{len(SENTINEL)}',flush=True)


if __name__=='__main__':
    main()
