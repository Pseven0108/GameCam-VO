"""Authenticate the v4 corpus and prove call-by-call budget identity before reuse."""
import json
import math
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path.cwd()))
from control import HERE,write
from io_utils import sha
from online_prior import agreement_factors, blend_budget_params, effective_gamma
from workflow_protocol import CANDIDATE, PLAN, V4_ELIGIBLE

ROOT=HERE.parents[1]
V4=ROOT.parent/'STAGE_B2_V4_CAUSAL_GATE_20261204'
SOURCE='ArmB2v4_CausalAgreeGate_Consensus'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line]


def rehash_v4_seals():
    """Read frozen artifacts by hash, without invoking a scorer on the old folders."""
    verified={}
    receipts={}
    for phase in ('sentinel','confirmation'):
        folder=V4/'batches'/phase
        path=folder/'PRE_GT_SEAL.json'
        digest=sha(path)
        assert digest==read(folder/'MATRIX_COMPLETE.json')['seal_sha256']
        assert digest==read(folder/'scoring/PHASE_GATE.json')['pre_GT_seal_sha256']
        seal=read(path)
        assert not seal['GT_pose_read'] and not seal['scorer_executed']
        for row in seal['files']:
            file=Path(row['path'])
            key=(row['bytes'],row['sha256'])
            if file in verified:
                assert verified[file]==key
            else:
                assert file.stat().st_size==row['bytes'] and sha(file)==row['sha256'],file
                verified[file]=key
        receipts[phase]=dict(sha256=digest,entries=len(seal['files']))
    return receipts,len(verified)


def bits(x):
    return int.from_bytes(struct.pack('>d',x),'big')


def compare(row,base,mean,gamma):
    tau=row['consistency_tau']
    orig_agree=row['consistency_tau_agree']
    orig_range=row['consistency_tau_range']
    if row['consistency_warmup']:
        assert row['consistency_rho'] is None and row['consistency_z90'] is None
        agree,depth=0.,0.
    else:
        agree,depth=agreement_factors(row['consistency_rho'],row['consistency_z90'])
    new_tau=min(max(agree*depth,0.),1.)
    assert tuple(map(bits,(orig_agree,orig_range)))==tuple(map(bits,(agree,depth)))
    old=(tau,row['budget_target_eff'],row['budget_max_eff'],row['gamma_cap_eff'],gamma)
    fresh=(new_tau,*blend_budget_params(new_tau,tau_agree=agree,tau_range=depth),
           effective_gamma(base,mean,new_tau,tau_agree=agree,tau_range=depth))
    assert all(math.isfinite(x) and x>=0 for x in old+fresh)
    return dict(zip(('tau','budget_target','budget_max','gamma_cap','gamma'),
        ((abs(a-b),abs(bits(a)-bits(b))) for a,b in zip(old,fresh))))


def audit_run(record):
    directory=Path(record['directory'])
    assert directory.resolve().is_relative_to(V4/'batches')
    attempt=read(directory/'attempt.json')
    assert attempt['status']=='COMPLETE' and not attempt['GT_pose_read']
    assert attempt['arm']==attempt['runtime_arm']==SOURCE
    assert (attempt['sequence'],attempt['seed'])==(record['sequence'],record['seed'])
    origin=V4/'batches'/directory.relative_to(V4/'batches').parts[0]
    runtime=read(origin/'RUNTIME_DEPLOYMENT.json')['files']
    expected={name:row['sha256'] for name,row in runtime.items() if name.endswith('.py')}
    assert attempt['runtime_sha256']==expected
    validation=attempt['validation']
    assert validation['no_GT_files'] and validation['BA_calls']==19
    assert (validation['CADP_final_calls'],validation['native_final_calls'])==(7,12)
    tel=directory/'telemetry'
    online=jsonl(tel/'ONLINE_BA_CALLS.jsonl')
    assert len(online)==validation['online_filter_calls']>0
    assert [row['call'] for row in online]==list(range(len(online)))
    stats={row['event']:row for row in jsonl(tel/'ROUTE2_FILTER_STATS.jsonl')}
    enter,exit=stats['FINAL_ENTER'],stats['FINAL_EXIT']
    final_calls=[row for row in jsonl(tel/'BA_CALLS.jsonl') if 'call' in row]
    assert [row['final_pass'] for row in final_calls]==[1]*7+[2]*12
    fields=('consistency_tau','consistency_tau_agree','consistency_tau_range','consistency_rho','consistency_z90',
            'budget_target_eff','budget_max_eff','gamma_cap_eff','strength_mean','gamma_depth_pass1')
    assert all(enter[k]==exit[k] for k in fields)
    results=[compare(row,row['gamma_depth_base'],row['mean_strength_valid'],row['gamma_depth_effective'])
             for row in online]
    for row in final_calls[:7]:
        assert row['gamma_depth_effective']==enter['gamma_depth_pass1']
        results.append(compare(enter,row['gamma_depth_base'],enter['strength_mean'],row['gamma_depth_effective']))
    maxima={k:max(row[k][0] for row in results) for k in results[0]}
    max_abs=max(maxima.values())
    max_ulp=max(v[1] for row in results for v in row.values())
    clean=not max_abs and not max_ulp
    return dict(sequence=record['sequence'],seed=record['seed'],source_directory=str(directory),
        source_origin_phase=origin.name,source_arm=SOURCE,runtime_sha256=expected,source_validated_dispatch=validation,
        source_attempt_sha256=sha(directory/'attempt.json'),telemetry_sha256={
            name:sha(tel/name) for name in ('ONLINE_BA_CALLS.jsonl','ROUTE2_FILTER_STATS.jsonl','BA_CALLS.jsonl')},
        online_calls_checked=len(online),final_pass1_calls_checked=7,max_abs_diff=max_abs,max_ulp_diff=max_ulp,
        max_abs_diff_by_parameter=maxima,nonidentical_calls=sum(any(v[1] for v in row.values()) for row in results),
        admitted=clean,action='reuse_sealed' if clean else 'reexecute_on_GPU')


def main():
    stage=read(HERE/'scoring/PHASE_GATE.json')
    assert stage['status']=='PASS' and stage['candidate']==CANDIDATE
    admitted_algorithm=read(HERE/'ALGORITHM_SNAPSHOT.json')['algorithm_files']
    identity={n:sha(HERE/n) for n in PLAN['algorithm_files']}
    assert all(admitted_algorithm[n]==digest for n,digest in identity.items())
    seals,unique_files=rehash_v4_seals()
    matrix=read(V4/'batches/confirmation/MATRIX_COMPLETE.json')
    rows={(r['sequence'],r['seed']):r for r in matrix['runs'] if r['arm']==SOURCE}
    checks=[audit_run(rows[key]) for key in V4_ELIGIBLE]
    write(ROOT/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json',dict(status='AUDITED',
        source_commit=PLAN['parent_B2v4'],source_arm=SOURCE,candidate=CANDIDATE,
        winning_algorithm_sha256=identity,locked_micro_seal_sha256=stage['pre_GT_seal_sha256'],
        original_pre_GT_seals=seals,original_unique_files_rehashed=unique_files,
        run_count=len(checks),admitted_count=sum(row['admitted'] for row in checks),
        calls_checked=sum(r['online_calls_checked']+r['final_pass1_calls_checked'] for r in checks),
        runs=checks,GT_read=False))
    print('V4_REUSE_AUDIT',sum(r['admitted'] for r in checks),'/',len(checks),
          'calls',sum(r['online_calls_checked']+r['final_pass1_calls_checked'] for r in checks),flush=True)


if __name__=='__main__':
    main()
