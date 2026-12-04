"""Audit the two sealed physics batches using the frozen Phase 1c checks."""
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



def main():
    complete=read(HERE/'MATRIX_COMPLETE.json')
    scoring=read(OUT/'SCORING_COMPLETE.json')
    history=read(OUT/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
    assert scoring['seal_sha256']==complete['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    assert history['status']=='PASS' and history['max_abs_difference']==0.
    metadata={s['sequence']:s for s in read(HERE/'INPUTS_FROZEN.json')['sequences']}
    passed, _, diagnostics=audit(complete,metadata)
    diagnostics_by_case={(d['sequence'],d['seed']):d for d in diagnostics}
    for run in complete['runs']:
        if run['arm']!=CANDIDATE:
            continue
        diag=diagnostics_by_case[run['sequence'],run['seed']]
        telemetry=Path(run['directory'])/'telemetry'
        calls=jsonl(telemetry/'ONLINE_BA_CALLS.jsonl')
        gamma=np.array([r['gamma_depth_effective'] for r in calls])
        strength=np.array([r['mean_strength_valid'] for r in calls])
        final_calls=jsonl(telemetry/'BA_CALLS.jsonl')
        anchored=[r['gamma_depth_effective'] for r in final_calls if r['metric_depth_reg']]
        assert len(anchored)==7 and all(x==diag['gamma_depth_pass1'] for x in anchored)
        assert np.all(gamma<=algorithm.GAMMA_ABSOLUTE_CAP)
        diag.update(online_calls=len(calls), online_gamma_min=float(gamma.min()),
            online_gamma_mean=float(gamma.mean()), online_gamma_max=float(gamma.max()),
            online_mean_strength=float(strength.mean()),
            online_call_mean_gamma_x_strength=float((gamma*strength).mean()),
            final_pass1_gamma_x_strength=diag['gamma_depth_pass1']*diag['strength_mean'],
            final_pass1_gamma_depth_effective=anchored[0],
            configured_gamma_cap=algorithm.GAMMA_ABSOLUTE_CAP)
    csvwrite(OUT/'ROUTE2_DIAGNOSTICS.csv',diagnostics)
    assert passed
    print('PHYSICS_ENGINEERING_AUDIT_PASS',BATCH,flush=True)


if __name__=='__main__':
    main()
