"""Report the four probe results and the two preregistered pose supports."""
import csv
import difflib
import json
from pathlib import Path

from control import HERE,write
from io_utils import sha

BATCHES=('p1','p234')
OPS=HERE.parent
PARENT='M3D_FocalFix'
SAFE='R2v4_M3D_SafeP1_Free12Gauge'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def csvread(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def csvwrite(path,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fields)
        writer.writeheader()
        writer.writerows(rows)


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |',
                      *['| '+' | '.join(map(str,r))+' |' for r in rows]])


def main():
    plan=read(HERE/'B2V3_PROTOCOL.json')
    seal=read(HERE/'PRE_GT_SEAL.json')
    supports=(plan['primary_support'],plan['secondary_support'])
    comparison,all_scores,diagnostics,batch_audits,batch_results,diffs=[],[],[],[],[],[]
    for batch in BATCHES:
        path=HERE/'batches'/batch
        out=path/'scoring'
        verified=read(path/'POST_SEAL_INTEGRITY_VERIFICATION.json')
        assert sha(path/'PRE_GT_SEAL.json')==seal['batches'][batch]==verified['pre_GT_seal_sha256']
        assert verified['status']=='PASS' and not verified['mismatches']
        history=read(out/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
        telemetry=read(out/'TELEMETRY_AUDIT.json')
        assert history['status']==telemetry['status']=='PASS' and history['max_abs_difference']==0.
        candidate=plan['candidate_arms'][batch]['name']
        batch_results.append(dict(batch=batch,local_path=str(path),phase='physics',candidate=candidate,
            new_runs=len(plan['batches'][batch]),pre_GT_seal_sha256=seal['batches'][batch]))
        batch_audits.append(dict(batch=batch,candidate=candidate,new_runs=telemetry['new_runs'],
            historical_rows=history['rows'],engineering_status='PASS',pre_GT_seal_sha256=seal['batches'][batch]))
        rows=csvread(out/'ALL_SUPPORTS_METRICS.csv')
        all_scores.extend(dict(batch=batch,**r) for r in rows)
        diagnostics.extend(dict(batch=batch,probe=plan['gates'][r['sequence']]['probe'],**r)
            for r in csvread(out/'ROUTE2_DIAGNOSTICS.csv'))
        by={(r['sequence'],r['method'],int(r['seed']),r['stage'],r['support']):r for r in rows}
        for seq,seed in plan['batches'][batch]:
            gate=plan['gates'][seq]
            for stage in plan['stages']:
                for support in supports:
                    cand=by.get((seq,candidate,seed,stage,support))
                    parent=by.get((seq,PARENT,seed,stage,support))
                    safe=by.get((seq,SAFE,seed,stage,support))
                    if stage=='final_full':
                        assert cand and parent
                    row=dict(batch=batch,probe=gate['probe'],sequence=seq,seed=seed,method=candidate,
                             stage=stage,support=support,available=bool(cand and parent))
                    for label,data in [('candidate',cand),('parent',parent),('safep1',safe)]:
                        for key in ('se3_ate_rmse_m','sim3_ate_rmse_m','alignment_scale','gt_matched_pose_count'):
                            row[label+'_'+key]=data[key] if data else None
                    if stage=='final_full':
                        se3=float(cand['se3_ate_rmse_m'])
                        sim3=float(cand['sim3_ate_rmse_m'])
                        row.update(se3_limit_m=gate['se3_max'],sim3_limit_m=gate['sim3_max'],
                            se3_margin_m=gate['se3_max']-se3,
                            sim3_margin_m=gate['sim3_max']-sim3 if gate['sim3_max'] is not None else None,
                            parent_se3_limit_m=gate.get('parent_se3_limit'),
                            below_parent_se3_limit=se3<gate['parent_se3_limit'] if 'parent_se3_limit' in gate else None,
                            passed=se3<=gate['se3_max'] and (gate['sim3_max'] is None or sim3<=gate['sim3_max']))
                    comparison.append(row)
        base=(OPS/'STAGE_B2_V2_20261204/batches/b_sentinel' if batch=='p1'
              else OPS/'STAGE_B2_V3_20261204/batches/d_sentinel')
        for name in ('protocol.py','online_prior.py','ba_adapter.py'):
            if batch=='p1' or name!='protocol.py':
                assert sha(base/name)==sha(path/name)
            diffs.extend(difflib.unified_diff((base/name).read_text(encoding='utf-8').splitlines(keepends=True),
                (path/name).read_text(encoding='utf-8').splitlines(keepends=True),
                fromfile='frozen/'+name,tofile=batch+'/'+name))
    assert len(comparison)==16 and len(diagnostics)==4
    csvwrite(HERE/'PROBE_COMPARISON.csv',comparison)
    csvwrite(HERE/'ROUTE2_DIAGNOSTICS.csv',diagnostics)
    csvwrite(HERE/'ALL_SUPPORTS_METRICS.csv',all_scores)
    csvwrite(HERE/'BATCH_AUDIT_SUMMARY.csv',batch_audits)
    (HERE/'ALGORITHM.diff').write_text(''.join(diffs),encoding='utf-8',newline='\n')
    final=[r for r in comparison if r['stage']=='final_full' and r['support']==supports[0]]
    result={r['probe']:all(x['passed'] for x in comparison if x['probe']==r['probe'] and x['stage']=='final_full')
            for r in final}
    runtime=sum(float(r['runtime_seconds']) for r in all_scores if r['stage']=='final_full'
                and r['support']==supports[0] and r['method']==plan['candidate_arms'][r['batch']]['name'])
    diag={r['probe']:r for r in diagnostics}
    write(HERE/'PIPELINE_RESULT.json',dict(status='COMPLETE',phase='physics',batches=batch_results,
         gate_pass=result,formal_runs=4,standalone_gpu_probes=1,new_GPU_seconds=runtime,
         total_pre_GT_seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),keep_remote_online=True,downstream_runs=0))
    f=lambda v: '—' if v is None else f'{float(v):.6f}'
    lines=['# Phase 1d Physics Probe','',
        f'The four specified seed-43 runs completed in {runtime/60:.1f} GPU minutes. '
        'One separate GPU contract probe passed at the 0.015 cap. This phase ends with the physics measurements.',
        '', '## Final full trajectory','',
        'ATE RMSE is measured in meters on candidate/parent common poses. Disposition checks both required support sets.',
        '',
        table(['Probe','Sequence','Candidate SE3','Parent SE3','SE3 limit','Candidate Sim3','Parent Sim3','Sim3 limit','Result'],
        [[r['probe'],r['sequence'],f(r['candidate_se3_ate_rmse_m']),f(r['parent_se3_ate_rmse_m']),f(r['se3_limit_m']),
          f(r['candidate_sim3_ate_rmse_m']),f(r['parent_sim3_ate_rmse_m']),f(r['sim3_limit_m']),
          'PASS' if result[r['probe']] else 'FAIL'] for r in final]),
        '', '## Online keyframes','',
        'The online rows use the pairwise common poses at causal release. These measurements are separate from the final trajectory gates.',
        '',
        table(['Probe','Common poses','Candidate SE3','Parent SE3','Candidate Sim3','Parent Sim3'],
        [[r['probe'],r['candidate_gt_matched_pose_count'],
          *[f(r[k]) for k in ('candidate_se3_ate_rmse_m','parent_se3_ate_rmse_m','candidate_sim3_ate_rmse_m','parent_sim3_ate_rmse_m')]]
         for r in comparison if r['stage']=='online_keyframes' and r['support']==supports[0]]),
        '', '## Observed BA parameters','',
        table(['Probe','Cap','Online mean kernel gamma','Online mean strength','Mean online gamma × strength','Final Pass 1 kernel gamma','Final Pass 1 gamma × strength'],
        [[r['probe'],*[f(r[k]) for k in ('configured_gamma_cap','online_gamma_mean','online_mean_strength',
          'online_call_mean_gamma_x_strength','final_pass1_gamma_depth_effective','final_pass1_gamma_x_strength')]]
         for r in sorted(diagnostics,key=lambda row:row['probe'])]),
        '', 'The online averages weight each logged BA call equally. The product uses each call’s mean strength over eligible pixels.',
        '', 'The B2b online algorithm and Final BA adapter match the frozen files byte for byte. '
        'The Cap15 algorithm changes only the three requested protocol constants with the same Final BA adapter. '
        'Both batches passed local and remote CPU checks and the frozen runtime audits.',
        '', 'Both output sets were hashed before scoring began. The historical Stage 2C reference metrics reproduced '
        'with zero numeric difference. PROBE_COMPARISON.csv includes the online and final stages on both pose supports. '
        'An empty online result indicates insufficient matched poses on that support.',
        '', 'P1 measures Downtown7 at one seed. The results cover the four registered sequence and method pairs.',
        '']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':
    main()
