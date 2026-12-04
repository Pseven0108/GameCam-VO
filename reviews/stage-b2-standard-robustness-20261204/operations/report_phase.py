"""Audit the admitted phase, apply its gates and prepare complete review tables."""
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
VIPER={s:n for s,n in zip((s for s in SEQUENCES if s.startswith('train_')),
                          ('Day004','Night010','Rain031','Snow034'))}
SHORT={CANDIDATE:'B1e Consensus',PARENT:'M3D FocalFix',SAFE:'Stage 2C SafeP1',RUNTIME_ARM:'B1d GentleCap'}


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
    upstream_runtime=None
    if B2:
        previous=HERE.parent/B1E_TASK
        upstream_runtime={n:r['sha256'] for n,r in read(previous/'RUNTIME_DEPLOYMENT.json')['files'].items() if n.endswith('.py')}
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
        expected=upstream_runtime if r['reused'] else runtime
        identity_ok=(attempt['runtime_sha256']==expected and 'RTX 3090' in attempt['GPU_identity']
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
        final,=[x for x in jsonl(folder/'telemetry/ROUTE2_FILTER_STATS.jsonl') if x['event']=='FINAL_EXIT']
        diagnostics.append(dict(sequence=sequence,seed=seed,method=arm,**{
            k:final[k] for k in ('pass1_steps','pass2_calls','gamma_depth_pass1','gamma_pass1_multiplier',
                'strength_mean','pass1_px_kept','gauge_anchor_px','gauge_t25_valid_pixels','gauge_cs_valid_pixels',
                's_t25','s_cs','gauge_abs_log_disagreement','gauge_selection_source','s_restore','applied_scale',
                'deadzone_skipped','final_over_pre_median_ratio')}))
    assert len(coverage)==TOTAL_COUNT and len(receipts)==CANDIDATE_COUNT
    pairs=[]
    for sequence in SEQUENCES:
        for seed in SEEDS:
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


def phase1(by,diagnostics,receipts,engine,contract,scoring):
    auditmap={r['sequence']:r for r in receipts}
    route={r['sequence']:r for r in diagnostics}
    checks=[]
    real,viper=contract['real'],contract['viper']
    for sequence in SEQUENCES:
        def add(check,val,upper,lower=None):
            checks.append(dict(sequence=sequence,seed=43,method=CANDIDATE,stage=FINAL,support=COMMON,
                gate=check,value=val,lower=lower,maximum=upper,passed=(lower is None or val>=lower) and val<=upper))
        def metric(field):
            return value(by,sequence,CANDIDATE,43,field)
        def ratio(field):
            return metric(field)/value(by,sequence,PARENT,43,field)
        if sequence not in VIPER:
            se3,sim3=ratio('se3_ate_rmse'),ratio('sim3_ate_rmse')
            add('Real SE3 mean proxy',se3,real['SE3_mean_parent_ratio_max'])
            add('Real SE3 seed pair',se3,real['SE3_pair_parent_ratio_max'])
            add('Real Sim3 mean proxy',sim3,real['Sim3_mean_parent_ratio_max'])
            add('Real Sim3 seed pair',sim3,real['Sim3_pair_parent_ratio_max'])
            if sequence in real['absolute_caps_mean_and_worst']:
                add('Real SE3 absolute cap',metric('se3_ate_rmse'),real['absolute_caps_mean_and_worst'][sequence])
            add('Complete coverage and runtime contract',float(auditmap[sequence]['passed']),1.,lower=1.)
        if sequence in viper['anchor_sequences']:
            low,high=viper['final_pre_disp_ratio_range']
            add('VIPER internal disparity',route[sequence]['final_over_pre_median_ratio'],high,lower=low)
        if sequence in viper['SE3_nonregression_sequences']:
            add('VIPER SE3 seed pair',ratio('se3_ate_rmse'),viper['SE3_mean_and_pair_parent_ratio_max'])
    assert len(checks)==54
    csvwrite(OUT/'STAGE2C_FINAL_FULL_CHECKLIST.csv',checks)
    bonn='bonn_crowd'
    bonn_rows=[]
    for f in ('se3_ate_rmse','sim3_ate_rmse'):
        for support in SUPPORTS:
            key=(bonn,CANDIDATE,43,ONLINE,support)
            if key not in by:
                continue
            candidate=value(by,bonn,CANDIDATE,43,f,ONLINE,support)
            parent=value(by,bonn,PARENT,43,f,ONLINE,support)
            ratio=candidate/parent
            bonn_rows.append(dict(sequence=bonn,seed=43,stage=ONLINE,field=f,support=support,candidate=candidate,
                parent=parent,parent_ratio=ratio,maximum=1.05,passed=ratio<=1.05))
    csvwrite(OUT/'BONN_ONLINE_ADMISSION.csv',bonn_rows)
    primary=[r for r in bonn_rows if r['support']==PAIR]
    bonn_ok=len(primary)==2 and all(r['passed'] for r in primary)
    passed=sum(r['passed'] for r in checks)
    admitted=passed==54 and bonn_ok and engine
    decision=dict(status=verdict(admitted),practical_B2_admission=admitted,stage2c_passes=passed,stage2c_total=54,
        bonn_online_pass=bonn_ok,bonn_primary_support=PAIR,bonn_checks=primary,engineering_pass=engine,
        failed_final_full=[r for r in checks if not r['passed']],B2_status='AUTHORIZED_BY_GATES' if admitted else 'NOT_STARTED',
        pre_GT_seal_sha256=scoring['seal_sha256'])
    write(OUT/'B2_ADMISSION.json',decision)
    lines=[
        f'**{verdict(admitted)} for automatic B2 admission.** Stage 2C final-full checks passed {passed}/54. '
        f'Bonn online and engineering audit results were {verdict(bonn_ok)} and {verdict(engine)}.',
        '',
        '## Full trajectories on common support',
        '',
        'Each cell gives SE3 ATE followed by Sim3 ATE. Real sequences use meters and VIPER uses game units.',
        '',
        table(['Sequence',*[SHORT[a] for a in (PARENT,SAFE,RUNTIME_ARM,CANDIDATE)]],[
            [label(s),*[f'{value(by,s,a,43,"se3_ate_rmse"):.5f} / {value(by,s,a,43,"sim3_ate_rmse"):.5f}'
                       for a in (PARENT,SAFE,RUNTIME_ARM,CANDIDATE)]] for s in SEQUENCES]),
        '',
        '## Bonn online checks',
        '',
        'Admission uses the candidate-parent timestamp intersection. Own and all-method common support results are retained.',
        '',
        table(['Metric','Support','SE3 or Sim3 ATE','Parent','Ratio','Pass'],[
            [r['field'],r['support'],fmt(r['candidate']),fmt(r['parent']),fmt(r['parent_ratio']),verdict(r['passed'])]
            for r in bonn_rows]),
        '',
        '## Gauge and Pass 1',
        '',
        table(['Sequence','Pass 1 gamma','Top25 s','CleanStatic s','Used estimate','Applied s','Final / pre disparity'],[
            [label(r['sequence']),fmt(r['gamma_depth_pass1'],6),fmt(r['s_t25']),fmt(r['s_cs']),r['gauge_selection_source'],
             fmt(r['applied_scale']),fmt(r['final_over_pre_median_ratio'])] for r in diagnostics]),
        '',
        '## All 54 seed-43 Stage 2C final-full checks',
        '',
        'The single-seed checks use nine real sequences and four VIPER windows. The mean checks are evaluated at seed 43 as a proxy.',
        '',
        table(['Sequence','Check','Value','Limit','Result'],[
            [label(r['sequence']),r['gate'],fmt(r['value']),
             f'[{r["lower"]}, {r["maximum"]}]' if r['lower'] is not None else r['maximum'],
             verdict(r['passed'])] for r in checks]),
    ]
    print('B1E_B2_ADMISSION',verdict(admitted),f'{passed}/54','bonn',verdict(bonn_ok),'engineering',verdict(engine),flush=True)
    return lines


def three_seed_summary(rows):
    by=defaultdict(list)
    for row in rows:
        by[row['sequence'],row['method'],row['stage'],row['support']].append(row)
    fields=('se3_ate_rmse','sim3_ate_rmse','alignment_scale','raw_path_ratio','runtime_seconds','wall_fps',
            'peak_gpu_used_mib','pose_coverage')
    fields+=tuple(sorted({k for row in rows for k in row if k.startswith(('raw_rpe','aligned_','rpe1_','rpe15_'))}))
    summary=[]
    for (seq,arm,stage,support),items in by.items():
        samples={int(r['seed']) for r in items}
        assert len(samples)==len(items) and samples<=set(SEEDS)
        r=dict(sequence=seq,method=arm,stage=stage,support=support,seeds=len(samples),std_ddof=1,unit=items[0]['unit'])
        for k in fields:
            raw=[float(x[k]) for x in items if x.get(k) not in ('',None)]
            r[k+'_available_seeds']=len(raw)
            r[k+'_mean']=float(np.mean(raw)) if raw else None
            r[k+'_std']=float(np.std(raw,ddof=1)) if len(raw)>1 else None
            r[k+'_median']=float(np.median(raw)) if raw else None
            r[k+'_min']=min(raw) if raw else None
            r[k+'_max']=max(raw) if raw else None
        summary.append(r)
    csvwrite(OUT/'THREE_SEED_SUMMARY.csv',summary)
    return {(r['sequence'],r['method'],r['stage'],r['support']):r for r in summary}


def phase2(by,diagnostics,receipts,engine,contract,rows):
    summary=three_seed_summary(rows)
    real,viper=contract['real'],contract['viper']
    real_sequences=[s for s in SEQUENCES if s not in VIPER]
    raw=[]
    aggregated=[]
    for support in SUPPORTS:
        def add(gate,examples):
            passed=sum(r['passed'] for r in examples)
            aggregated.append(dict(support=support,gate=gate,passed=passed,total=len(examples),
                status=verdict(passed==len(examples)),
                failed_items='|'.join(r['item'] for r in examples if not r['passed'])))
            raw.extend(dict(support=support,gate=gate,**r) for r in examples)

        def test(item,observed,cap,lower=None):
            return dict(item=item,value=observed,maximum=cap,minimum=lower,
                passed=observed<=cap and (lower is None or observed>=lower))

        def check_mean(sequence,field):
            def cell(arm):
                r=summary[sequence,arm,FINAL,support]
                assert r[field+'_available_seeds']==3
                return r[field+'_mean']
            return cell(CANDIDATE)/cell(PARENT)

        def check_pair(sequence,seed,field):
            return value(by,sequence,CANDIDATE,seed,field,support=support)/value(by,sequence,PARENT,seed,field,support=support)

        add('Real_complete_finite_100pct_prediction_coverage',[
            test(f"{r['sequence']}/s{r['seed']}",float(r['full_input_coverage']),1.,1.)
            for r in receipts if r['sequence'] in real_sequences])
        add('Real_hardware_and_dispatch_audit',[
            test(f"{r['sequence']}/s{r['seed']}",float(r['identity_ok'] and r['dispatch_ok'] and engine),1.,1.)
            for r in receipts if r['sequence'] in real_sequences])
        for field,tag in [('se3_ate_rmse','SE3'),('sim3_ate_rmse','Sim3')]:
            name='Real_SE3_three_seed_mean_nonregression' if tag=='SE3' else 'Real_Sim3_three_seed_mean_max_5pct_regression'
            add(name,[test(s,check_mean(s,field),real[tag+'_mean_parent_ratio_max']) for s in real_sequences])
            name='Real_SE3_single_pair_max_5pct_regression' if tag=='SE3' else 'Real_Sim3_single_pair_max_10pct_regression'
            add(name,[test(f'{s}/s{z}',check_pair(s,z,field),real[tag+'_pair_parent_ratio_max']) for s in real_sequences for z in SEEDS])
        caps=real['absolute_caps_mean_and_worst']
        add('Canary_real_SE3_mean_absolute_caps',[test(s,summary[s,CANDIDATE,FINAL,support]['se3_ate_rmse_mean'],cap) for s,cap in caps.items()])
        add('Canary_real_SE3_worst_seed_absolute_caps',[test(s,summary[s,CANDIDATE,FINAL,support]['se3_ate_rmse_max'],cap) for s,cap in caps.items()])
        low,high=viper['final_pre_disp_ratio_range']
        add('VIPER_Night_Snow_internal_final_pre_anchor',[
            test(f"{r['sequence']}/s{r['seed']}",r['final_over_pre_median_ratio'],high,low)
            for r in diagnostics if r['sequence'] in viper['anchor_sequences']])
        sequences=viper['SE3_nonregression_sequences'];limit=viper['SE3_mean_and_pair_parent_ratio_max']
        add('VIPER_Day_Rain_Snow_SE3_mean_max_5pct_regression',[test(s,check_mean(s,'se3_ate_rmse'),limit) for s in sequences])
        add('VIPER_Day_Rain_Snow_SE3_pair_max_5pct_regression',[
            test(f'{s}/s{z}',check_pair(s,z,'se3_ate_rmse'),limit) for s in sequences for z in SEEDS])
    csvwrite(OUT/'PREREGISTERED_GATES.csv',aggregated)
    csvwrite(OUT/'STAGE2C_FINAL_FULL_CHECKLIST.csv',raw)
    checks=[r for r in aggregated if r['support']==PAIR]
    passed=all(r['status']=='PASS' for r in checks) and engine
    write(OUT/'STAGE2C_GATE_ASSESSMENT.json',dict(status=verdict(passed),B2_started=True,primary_support=PAIR,
        primary_stage=FINAL,gates=checks,all_support_gates=aggregated,engineering_pass=engine))
    comparators=[]
    for s in SEQUENCES:
        for ref in (PARENT,SAFE):
            for field in ('se3_ate_rmse','sim3_ate_rmse'):
                previous=summary[s,ref,FINAL,COMMON][field+'_mean']
                candidate=summary[s,CANDIDATE,FINAL,COMMON][field+'_mean']
                comparators.append(dict(sequence=s,reference=ref,metric=field,support=COMMON,
                    candidate_mean=candidate,reference_mean=previous,ratio=candidate/previous,improved=candidate<previous))
    csvwrite(OUT/'FINAL_FULL_HISTORICAL_COMPARISONS.csv',comparators)
    paired=[]
    for support in SUPPORTS:
        for s in SEQUENCES:
            for z in SEEDS:
                for stage in STAGES:
                    for ref in (PARENT,SAFE):
                        if (s,ref,z,stage,support) not in by or (s,CANDIDATE,z,stage,support) not in by:
                            continue
                        cand=by[s,CANDIDATE,z,stage,support];old=by[s,ref,z,stage,support]
                        paired.append(dict(sequence=s,seed=z,stage=stage,support=support,reference=ref,
                            se3_ratio=float(cand['se3_ate_rmse'])/float(old['se3_ate_rmse']),
                            sim3_ratio=float(cand['sim3_ate_rmse'])/float(old['sim3_ate_rmse'])))
    csvwrite(OUT/'PAIRED_SEED_COMPARISONS.csv',paired)
    lines=[
        f'**{verdict(passed)} against the standard Stage 2C criteria.** B2 evaluates 12 real sequences and four VIPER windows at seeds 43, 44 and 45.',
        '',
        '## Final full SE3 and Sim3',
        '',
        'Each cell gives mean ± sample SD on three-method common support. Real errors use meters and VIPER errors use game units.',
        '',
        table(['Sequence','Metric',*[SHORT[a] for a in METHODS]],[
            [label(s),tag,*[f'{fmt(summary[s,a,FINAL,COMMON][field+"_mean"])} ± {fmt(summary[s,a,FINAL,COMMON][field+"_std"])}'
                            for a in METHODS]] for s in SEQUENCES for field,tag in
             [('se3_ate_rmse','SE3'),('sim3_ate_rmse','Sim3')]]),
        '',
        '## Stage 2C gate results',
        '',
        table(['Support','Check','Passed','Status','Failed items'],[
            [r['support'],r['gate'],f'{r["passed"]}/{r["total"]}',r['status'],r['failed_items'].replace('|',', ')]
            for r in aggregated]),
        '',
        '## Comparison with Stage 2C SafeP1',
        '',
        table(['Sequence','Metric','Consensus','SafeP1','Ratio'],[
            [label(r['sequence']),r['metric'],fmt(r['candidate_mean']),fmt(r['reference_mean']),fmt(r['ratio'])]
            for r in comparators if r['reference']==SAFE]),
    ]
    print('B2_FINAL_ASSESSMENT',verdict(passed),flush=True)
    return lines


def main():
    scoring=read(OUT/'SCORING_COMPLETE.json')
    complete=read(HERE/'MATRIX_COMPLETE.json')
    assert scoring['status']=='COMPLETE' and scoring['seal_sha256']==complete['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    historical=read(OUT/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
    assert historical['status']=='PASS' and historical['max_abs_difference']==0.
    rows=csvread(OUT/'ALL_SUPPORTS_METRICS.csv')
    by={(r['sequence'],r['method'],int(r['seed']),r['stage'],r['support']):r for r in rows}
    assert len(by)==len(rows)==scoring['row_count']
    metadata={r['sequence']:r for r in read(HERE/'INPUTS_FROZEN.json')['sequences']}
    contract=read(HERE/'STAGE2C_FINAL_FULL_CONTRACT.json')
    engine,receipts,diagnostics=audit(complete,metadata)
    report=[
        f'# Stage {PHASE} · Consensus Gauge and GentleCap Final Pass 1',
        '',
        f'{NEW_COUNT} new runs and {CANDIDATE_COUNT} evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. '
        f'This review includes {HISTORY_COUNT} frozen historical trajectories.',
        '',
        'Pass 1 uses the unchanged continuous CleanStatic mask with GentleCap compensation. Downtown and VIPER retain gamma 0.010. '
        'The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 '
        'with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.',
        '',
    ]
    report += phase2(by,diagnostics,receipts,engine,contract,rows) if B2 else phase1(by,diagnostics,receipts,engine,contract,scoring)
    report += ['', '## Reproducibility and runtime', '',
        f'{historical["rows"]} frozen history metrics were independently reproduced with zero numeric difference. '
        f'The candidate runs made {sum(r["weighted_final_calls"] for r in receipts)} weighted Final calls and '
        f'{sum(r["native_final_calls"] for r in receipts)} native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.',
        '',
        'The completed matrix was SHA256 sealed and independently verified before scoring. '
        'POWER_POLICY_FINAL_CHECK.json records the remote idle state under KEEP_REMOTE_ONLINE.',
        '']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(report),encoding='utf-8')


if __name__=='__main__':
    main()
