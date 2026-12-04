"""Authenticate v4 seals and replay the frozen spatial fields and scalar budget."""
import ast
from collections import defaultdict
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np
import torch

sys.path.insert(0,str(Path.cwd()))
from ba_adapter import effective_gauge_deadzone
from control import HERE,write
from io_utils import sha
from online_prior import agreement_factors, blend_budget_params, blended_slot_strength, effective_gamma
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


def frozen_spatial_blend():
    """Load the actual functions from the rehashed v4 source."""
    path=V4/'batches/confirmation/online_prior.py'
    expected=read(V4/'batches/confirmation/PRE_MATRIX_SEAL.json')['files']['online_prior.py']
    assert sha(path)==expected
    tree=ast.parse(path.read_text(encoding='utf-8'))
    required={'slot_fields','blended_slot_strength','blend_strength'}
    functions=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in required]
    assert {node.name for node in functions}==required
    scope={'np':np,'torch':torch}
    exec(compile(ast.Module(body=functions,type_ignores=[]),str(path),'exec'),scope)
    return scope['blended_slot_strength']


def replay_strengths(folder,online,enter,legacy):
    """Each slot field depends only on its stored timestamp and tau.

    Tests each distinct pair once and binds every logged call to those exact fields.
    The frozen CleanStatic masking and Top25 gauge follow the same input field.
    """
    with np.load(folder/'pre_final_ba_state.npz',allow_pickle=False) as pre:
        final_slots=pre['timestamps'].tolist()
    assert len(final_slots)==enter['n']==enter['consistency_confirmed_kf']
    groups=defaultdict(set)
    nonzero_short_calls=0
    for row,slots,repeats in [
        *((row,row['keyframe_input_indices'],1) for row in online),
        (enter,final_slots,7),
    ]:
        agree=row['consistency_tau_agree']
        depth=row['consistency_tau_range']
        if agree*(1.-depth)!=0.:
            nonzero_short_calls+=repeats
            continue
        assert agree==0. or depth==1.
        # Both exact fast-path conditions dispatch to the same v4 arithmetic.
        groups[row['consistency_tau']].update(slots)
    with np.load(folder/'PRIOR_STRENGTHS.npz',allow_pickle=False) as weights:
        valid_keys=weights['timestamps']
        sel=weights['strength_sel']
        sat=weights['strength_sat']
        assert len(valid_keys)==len(sel)==len(sat) and sel.shape==sat.shape
        assert np.all(np.diff(valid_keys)>0) and sel.dtype==sat.dtype==np.float32
        assert bits(float(weights['tau_final']))==bits(enter['consistency_tau'])
    fields=dict(strength_sel_by_timestamp=dict(zip(valid_keys,sel)),
                strength_sat_by_timestamp=dict(zip(valid_keys,sat)))
    template=torch.empty((1,*sel.shape[-2:]),dtype=torch.float32)
    max_abs=max_ulp=0
    for tau,slots in groups.items():
        ordered=sorted(slots)
        # For tau == 0, agree == 0 is a valid witness of the fast path.
        agree,depth=(0.,0.) if tau==0. else (tau,1.)
        for start in range(0,len(ordered),128):
            chunk=ordered[start:start+128]
            old=legacy(chunk,fields,template,tau)
            new=blended_slot_strength(chunk,fields,template,tau,tau_agree=agree,tau_range=depth)
            old_bits,new_bits=old.numpy().view(np.uint32),new.numpy().view(np.uint32)
            if not np.array_equal(old_bits,new_bits):
                max_abs=max(max_abs,float((old-new).abs().max()))
                max_ulp=max(max_ulp,int(np.max(np.abs(old_bits.astype(np.int64)-new_bits.astype(np.int64)))))
    return dict(nonzero_short_calls=nonzero_short_calls,
        spatial_calls_verified=len(online)+7-nonzero_short_calls,
        distinct_spatial_timestamp_tau_pairs=sum(map(len,groups.values())),
        max_abs_strength_diff=None if nonzero_short_calls else max_abs,
        max_strength_ulp_diff=None if nonzero_short_calls else max_ulp)


def audit_run(record,legacy_spatial):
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
    ba_rows=jsonl(tel/'BA_CALLS.jsonl')
    final_calls=[row for row in ba_rows if 'call' in row]
    gauge,=[row for row in ba_rows if row.get('event')=='GAUGE_RESTORE']
    short=enter['consistency_tau_agree']*(1.-enter['consistency_tau_range'])
    old_zone=gauge['gauge_log_deadzone']
    new_zone=effective_gauge_deadzone(short)
    assert old_zone==.025 and exit['gauge_log_deadzone']==old_zone
    have_scale=gauge['s_restore_raw'] is not None
    selected=gauge['s_restore']
    skipped=have_scale and abs(math.log(selected))<=new_zone
    applied=selected if have_scale and not skipped else 1.
    gauge_same=bits(old_zone)==bits(new_zone) and bits(gauge['applied_scale'])==bits(applied)
    assert gauge['deadzone_skipped']==(have_scale and abs(math.log(selected))<=old_zone)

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
    spatial=replay_strengths(tel,online,enter,legacy_spatial)
    maxima['gauge_log_deadzone']=abs(old_zone-new_zone)
    maxima['gauge_applied_scale']=abs(gauge['applied_scale']-applied)
    max_abs=max(max_abs,maxima['gauge_log_deadzone'],maxima['gauge_applied_scale'])
    max_ulp=max(max_ulp,abs(bits(old_zone)-bits(new_zone)),abs(bits(gauge['applied_scale'])-bits(applied)))
    clean=(gauge_same and not max_abs and not max_ulp and not spatial['nonzero_short_calls']
           and spatial['max_abs_strength_diff']==0. and spatial['max_strength_ulp_diff']==0)
    if spatial['max_abs_strength_diff'] is not None:
        max_abs=max(max_abs,spatial['max_abs_strength_diff'])
        max_ulp=max(max_ulp,spatial['max_strength_ulp_diff'])
    return dict(sequence=record['sequence'],seed=record['seed'],source_directory=str(directory),
        source_origin_phase=origin.name,source_arm=SOURCE,runtime_sha256=expected,source_validated_dispatch=validation,
        source_attempt_sha256=sha(directory/'attempt.json'),telemetry_sha256={
            name:sha(tel/name) for name in ('ONLINE_BA_CALLS.jsonl','ROUTE2_FILTER_STATS.jsonl','BA_CALLS.jsonl')},
        online_calls_checked=len(online),final_pass1_calls_checked=7,max_abs_diff=max_abs,max_ulp_diff=max_ulp,
        max_abs_diff_by_parameter=maxima,nonidentical_calls=sum(any(v[1] for v in row.values()) for row in results),
        **spatial,final_gauge_identical=gauge_same,gauge_log_deadzone_v4=old_zone,gauge_log_deadzone_v7=new_zone,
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
    torch.set_num_threads(4)
    legacy_spatial=frozen_spatial_blend()
    checks=[audit_run(rows[key],legacy_spatial) for key in V4_ELIGIBLE]
    write(ROOT/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json',dict(status='AUDITED',
        source_commit=PLAN['parent_B2v4'],source_arm=SOURCE,candidate=CANDIDATE,
        winning_algorithm_sha256=identity,locked_micro_seal_sha256=stage['pre_GT_seal_sha256'],
        original_pre_GT_seals=seals,original_unique_files_rehashed=unique_files,
        run_count=len(checks),admitted_count=sum(row['admitted'] for row in checks),
        calls_checked=sum(r['online_calls_checked']+r['final_pass1_calls_checked'] for r in checks),
        spatial_calls_verified=sum(r['spatial_calls_verified'] for r in checks),
        runs=checks,GT_read=False))
    print('V4_REUSE_AUDIT',sum(r['admitted'] for r in checks),'/',len(checks),
          'calls',sum(r['online_calls_checked']+r['final_pass1_calls_checked'] for r in checks),flush=True)


if __name__=='__main__':
    main()
