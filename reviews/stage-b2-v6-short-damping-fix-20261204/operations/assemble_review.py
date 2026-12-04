"""Assemble the sealed simplex phases with their original run identities."""
import csv
import difflib
import json

from control import HERE,write
from io_utils import sha

BASE=HERE.parent/'STAGE_B2_V4_CAUSAL_GATE_20261204/batches/confirmation'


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
                      *['| '+' | '.join(map(str,row))+' |' for row in rows]])


def main():
    state=read(HERE/'PIPELINE_RESULT.json')
    plan=read(HERE/'B2V6_PROTOCOL.json')
    reuse=read(HERE/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json')
    paths=[]
    seals={}
    phase_audits=[]
    all_scores=[]
    micro_rows=[]
    diffs=[]
    micro_paths=[]
    for batch in state['batches']:
        name=batch['batch']
        path=HERE/'batches'/name
        paths.append(path)
        seal=path/'PRE_GT_SEAL.json'
        scoring=read(path/'scoring/SCORING_COMPLETE.json')
        verified=read(path/'POST_SEAL_INTEGRITY_VERIFICATION.json')
        history=read(path/'scoring/HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
        power=read(path/'post_seal/POWER_POLICY_FINAL_CHECK.json')
        assert sha(seal)==verified['pre_GT_seal_sha256']==batch['pre_GT_seal_sha256']==scoring['seal_sha256']
        assert verified['status']=='PASS' and not verified['mismatches'] and read(seal)['time']<scoring['time']
        assert history['status']=='PASS' and history['max_abs_difference']==0.
        assert power['status']=='PASS' and power['ssh_alive'] and not power['shutdown_scheduled']
        seals[name]=dict(relative_path=f'batches/{name}/PRE_GT_SEAL.json',sha256=sha(seal),
                         files=verified['files'],sealed_at=read(seal)['time'],scoring_completed_at=scoring['time'])
        phase_audits.append(dict(batch=name,method=batch['candidate'],new_runs=batch['new_runs'],reused=batch['reused'],
            bit_identical_v4=batch['bit_identical_v4'],status=batch['status'],historical_rows=history['rows'],
            engineering_pass=batch['engineering_pass'],seal_sha256=sha(seal)))
        all_scores.extend(dict(batch=name,**row) for row in csvread(path/'scoring/ALL_SUPPORTS_METRICS.csv'))
        if batch['phase']=='micro':
            micro_paths.append(path)
            for row in csvread(path/'scoring/STAGE2C_FINAL_FULL_CHECKLIST.csv'):
                micro_rows.append(dict(batch=name,method=batch['candidate'],**row))
            for filename in plan['algorithm_files']:
                before=(BASE/filename).read_text(encoding='utf-8').splitlines(keepends=True)
                after=(path/filename).read_text(encoding='utf-8').splitlines(keepends=True)
                diffs.extend(difflib.unified_diff(before,after,fromfile='Stage_B2_v4/'+filename,
                    tofile=name+'/'+filename))
    terminal=paths[-1]
    if len(paths)==len(micro_paths):
        diag_sources=check_sources=micro_paths
    else:
        diag_sources=check_sources=[terminal]
    csvwrite(HERE/'BATCH_AUDIT_SUMMARY.csv',phase_audits)
    csvwrite(HERE/'ALL_SUPPORTS_METRICS.csv',all_scores)
    csvwrite(HERE/'MICRO_GATE_COMPARISON.csv',micro_rows)
    csvwrite(HERE/'ROUTE2_DIAGNOSTICS.csv',[
        dict(batch=p.name,**r) for p in diag_sources for r in csvread(p/'scoring/ROUTE2_DIAGNOSTICS.csv')])
    csvwrite(HERE/'STAGE2C_FINAL_FULL_CHECKLIST.csv',[
        dict(batch=p.name,**r) for p in check_sources for r in csvread(p/'scoring/STAGE2C_FINAL_FULL_CHECKLIST.csv')])
    (HERE/'ALGORITHM.diff').write_text(''.join(diffs),encoding='utf-8',newline='\n')
    write(HERE/'PRE_GT_SEAL.json',dict(status='INDEX_OF_PRE_SCORING_PHASE_SEALS',phases=seals))
    lines=['# Stage B2-v6 short-range disparity damping','',
        f'**{state["disposition"]}**. {state["formal_runs"]} new formal trajectories and one GPU contract probe. '
        f'The terminal gate recorded {state["final_numeric_status"]}.',
        '', '## Phase decisions','',
        table(['Batch','New','Reused','B2-v4 zero-ULP reuse','Decision','Reference rows reproduced'],[
            [r['batch'],r['new_runs'],r['reused'],r['bit_identical_v4'],r['status'],r['historical_rows']] for r in phase_audits]),
        '', '## Run provenance','',
        f'The operation used the user-authorized RTX 3090 clone on SSH port {plan["remote_port"]}. '
        'Both clean-short budgets and the conflict and long-range corners were exercised in one GPU contract run. '
        'The causal gate and gauge anchor ranking are frozen. The primary uses a unit short-range solver field and the contingent arm relaxes the scalar budget.',
        '']
    if reuse['status']=='AUDITED':
        lines+=['','## Zero-ULP B2-v4 reuse','',
            f'{reuse["admitted_count"]}/{len(reuse["runs"])} candidates were admitted after '
            f'{reuse["calls_checked"]} call comparisons and rehashing {reuse["original_unique_files_rehashed"]} source files.',
            '', table(['Sequence','Seed','Online calls','Final Pass 1 calls','Nonzero short calls','Strength max ULP','All max ULP','Action'],[
                [r['sequence'],r['seed'],r['online_calls_checked'],r['final_pass1_calls_checked'],
                 r['nonzero_short_calls'],r['max_strength_ulp_diff'],r['max_ulp_diff'],r['action']] for r in reuse['runs']])]
    for path in paths:
        lines+=['',f'## {path.name}','',(path/'FINAL_REVIEW.md').read_text(encoding='utf-8').split('\n',1)[1].lstrip()]
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':
    main()
