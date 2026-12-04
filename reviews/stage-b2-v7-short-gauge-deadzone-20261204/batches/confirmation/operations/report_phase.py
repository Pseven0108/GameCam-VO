"""Audit and judge a sealed Stage B2-v7 phase."""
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
from online_prior import simplex_weights as algorithm_weights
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
        attempt=read(folder/'attempt.json')
        identity,=jsonl(folder/'telemetry/RUNTIME_IDENTITY.jsonl')
        source_arm=RUNTIME_ARM
        source_runtime=runtime
        bit_identical=bool(r.get('bit_identical_v4'))
        if bit_identical:
            proof_path=HERE/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json'
            assert sha(proof_path)==r['v4_reuse_receipt']
            proof=read(proof_path)
            verified,=[x for x in proof['runs'] if x['sequence']==sequence and x['seed']==seed]
            assert verified['admitted'] and verified['max_abs_diff']==0. and verified['max_ulp_diff']==0
            assert verified['nonzero_short_calls']==0 and verified['max_abs_strength_diff']==0.
            assert verified['max_strength_ulp_diff']==0
            assert verified['final_gauge_identical'] and verified['gauge_log_deadzone_v7']==.025
            assert verified['source_directory']==str(folder) and proof['candidate']==arm
            source_arm=r['source_arm']
            source_runtime=verified['runtime_sha256']
            checked=verified['source_validated_dispatch']
        else:
            checked=validate(folder,{**metadata[sequence],'arm':arm,'seed':seed})
        identity_ok=(attempt['runtime_sha256']==source_runtime and 'RTX 3090' in attempt['GPU_identity']
            and PLAN['remote_gpu_uuid'] in attempt['GPU_identity']
            and identity['torch']=='2.1.0+cu118' and identity['cuda']=='11.8' and identity['arm']==source_arm
            and identity['extension_sha256']=='6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e')
        covered=c['full_input_index_coverage']=='True' and c['finite']=='True' and c['unique_and_monotone']=='True'
        metrics_ok=(attempt['status']=='COMPLETE' and attempt['GT_pose_read'] is False
                    and attempt['runtime_arm']==source_arm and checked['BA_calls']==19
                    and checked['CADP_final_calls']==7 and checked['native_final_calls']==12)
        receipt=dict(sequence=sequence,seed=seed,method=arm,reused=r['reused'],coverage=c['pose_coverage'],
            full_input_coverage=covered,identity_ok=identity_ok,dispatch_ok=metrics_ok,
            native_final_calls=checked['native_final_calls'],weighted_final_calls=checked['CADP_final_calls'],
            online_calls=checked['online_filter_calls'],runtime_seconds=attempt['elapsed_seconds'],
            source_arm=source_arm,bit_identical_v4=bit_identical,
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
        def weights(row):
            return algorithm_weights(row['consistency_tau'],row['consistency_tau_agree'],row['consistency_tau_range'])
        f_conflict,f_short,f_long=weights(final)
        simplex=np.asarray([weights(row) for row in online])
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
            final_w_conflict=f_conflict,final_w_short=f_short,final_w_long=f_long,
            online_w_conflict_mean=float(simplex[:,0].mean()),online_w_short_mean=float(simplex[:,1].mean()),
            online_w_long_mean=float(simplex[:,2].mean()),bit_identical_v4=bit_identical,source_arm=source_arm,
            online_gamma_mean=float(gamma.mean()),online_gamma_max=float(gamma.max()),
            online_mean_strength=float(strength.mean()),
            online_call_mean_gamma_x_strength=float((gamma*strength).mean()),
            final_pass1_gamma_depth_effective=gamma_final,final_gamma_cap=final['gamma_cap_eff'],
            gauge_log_deadzone=final['gauge_log_deadzone'],
            gauge_log_deadzone_base=final.get('gauge_log_deadzone_base',final['gauge_log_deadzone']),
            final_min_budget_multiplier=final.get('min_budget_multiplier_eff',1.),
            pass1_unit_strength_pixels=final.get('pass1_unit_strength_pixels'),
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


def formal_checks(by,diagnostics,receipts,contract):
    """Use the frozen Stage 2C rules on the cases and triplets admitted in this phase."""
    cases=CASES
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
            strict=PHASE=='micro' and gate=='Real_SE3_three_seed_mean_parent_ratio'
            upper_ok=observed is not None and (observed<cap if strict else observed<=cap)
            passed=(upper_ok and math.isfinite(observed) and (low is None or observed>=low))
            rule_rows.append(dict(support=support,gate=gate,sequence=s,seed=z,value=observed,
                minimum=low,maximum=cap,strict_upper=strict,passed=passed))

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
            if (s,z) in selected and s not in VIPER:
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
    expected={'micro':42,'confirmation':291,'full':PLAN['full_checklist_rows']}
    assert len(rule_rows)==expected[PHASE],(PHASE,len(rule_rows))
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
    assert scoring['status']=='COMPLETE'
    assert scoring['seal_sha256']==complete['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    historical=read(OUT/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
    assert historical['status']=='PASS' and historical['max_abs_difference']==0.
    metadata={x['sequence']:x for x in read(HERE/'INPUTS_FROZEN.json')['sequences']}
    contract=read(HERE/'STAGE2C_FINAL_FULL_CONTRACT.json')
    rows=csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by={(r['sequence'],r['method'],int(r['seed']),r['stage'],r['support']):r for r in rows}
    assert len(by)==len(rows)==scoring['row_count']
    engine,receipts,diagnostics=audit(complete,metadata)
    formal=formal_checks(by,diagnostics,receipts,contract)
    csvwrite(OUT/'STAGE2C_FINAL_FULL_CHECKLIST.csv',formal)
    families=defaultdict(list)
    for row in formal:
        families[row['support'],row['gate']].append(row)
    counts=[dict(support=support,gate=gate,passed=sum(r['passed'] for r in items),total=len(items),
        misses=' / '.join(f"{r['sequence']}/{r['seed']}" for r in items if not r['passed']))
        for (support,gate),items in families.items()]
    csvwrite(OUT/'FORMAL_GATE_SUMMARY.csv',counts)
    passed=engine and all(r['passed'] for r in formal)
    decision=dict(status=verdict(passed),phase=PHASE,candidate=CANDIDATE,engineering_pass=engine,
        newly_executed=NEW_COUNT,reused=len(REUSE_CASES),total_candidate_runs=CANDIDATE_COUNT,
        bit_identical_v4=sum(r['bit_identical_v4'] for r in receipts),
        formal_metric_checks_passed=sum(r['passed'] for r in formal),formal_metric_checks_total=len(formal),
        frozen_history_rows_reproduced=historical['rows'],pre_GT_seal_sha256=scoring['seal_sha256'])
    lines=[f'# Stage B2-v7 {BATCH}','',
        f'**{decision["status"]}**. {NEW_COUNT} new trajectories and {len(REUSE_CASES)} sealed reuses. '
        f'{decision["bit_identical_v4"]} candidate trajectories reuse authenticated zero-ULP B2-v4 runs.',
        '', '## Stage 2C gate values','',
        table(['Support','Gate','Passed','Failed cases'],[
            [r['support'],r['gate'],f'{r["passed"]}/{r["total"]}',r['misses'] or '—'] for r in counts]),
        '', '## Final full comparison on pairwise common poses','',
        'Real ATE is in meters. VIPER ATE is in game units.',
        '',final_table(by),
        '', '## Simplex and budget telemetry','',
        table(['Sequence','Seed','Mean online tau','Final tau','Final conflict','Final short','Final long','Final Pass 1 gamma','Gauge log deadzone','Applied gauge scale'],
          [[label(r['sequence']),r['seed'],*[fmt(r[key],6) for key in ('online_tau_mean','final_tau','final_w_conflict',
            'final_w_short','final_w_long','final_pass1_gamma_depth_effective','gauge_log_deadzone','applied_scale')]] for r in diagnostics])]
    if PHASE=='micro':
        lines+=['','## Bonn Balloon mean SE3 by support','',
            'The threshold is the frozen parent mean at full precision. The SE3 mean requires a positive margin.',
            '',
            table(['Support','Parent mean (m)','Candidate mean (m)','Candidate / parent'],[
                [support,*[f"{np.mean([value(by,'bonn_balloon',a,z,'se3_ate_rmse',support=support) for z in SEEDS]):.10f}"
                            for a in (PARENT,CANDIDATE)],
                 f"{next(r['value'] for r in formal if r['support']==support and r['gate']=='Real_SE3_three_seed_mean_parent_ratio'):.10f}"]
                for support in SUPPORTS])]
    if PHASE=='full':
        lines+=['','## Three-seed means and sample standard deviations','',triple_summary(by)]
    lines+=['','## Reproducibility','',
        f'{historical["rows"]} frozen Stage 2C metric rows reproduced with zero numeric difference. '
        'The complete phase was sealed before metric evaluation. The raw telemetry preserves each run’s original arm identity.',
        '']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(OUT/'PHASE_GATE.json',decision)
    print('PHASE_GATE',BATCH,decision['status'],
          f'{decision["formal_metric_checks_passed"]}/{len(formal)}',flush=True)


if __name__=='__main__':
    main()
