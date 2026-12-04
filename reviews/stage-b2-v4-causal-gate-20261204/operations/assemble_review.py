"""Assemble the actual gated phases without scoring new outputs."""
import csv
import difflib
import json

from control import HERE,write
from io_utils import sha

BASE=HERE.parent/'STAGE_B2_STANDARD_ROBUSTNESS_20261204'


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
    state=read(HERE/'PIPELINE_RESULT.json')
    plan=read(HERE/'B2V4_PROTOCOL.json')
    batches=state['batches']
    checks=[]
    paths=[]
    seals={}
    score_rows=[]
    for batch in batches:
        phase=batch['phase']
        path=HERE/'batches'/phase
        paths.append(path)
        before=path/'PRE_GT_SEAL.json'
        scoring=read(path/'scoring/SCORING_COMPLETE.json')
        verified=read(path/'POST_SEAL_INTEGRITY_VERIFICATION.json')
        history=read(path/'scoring/HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
        engine=read(path/'scoring/TELEMETRY_AUDIT.json')
        power=read(path/'post_seal/POWER_POLICY_FINAL_CHECK.json')
        assert sha(before)==verified['pre_GT_seal_sha256']==batch['pre_GT_seal_sha256']==scoring['seal_sha256']
        assert verified['status']=='PASS' and not verified['mismatches']
        assert read(before)['time']<scoring['time']
        assert history['status']=='PASS' and history['max_abs_difference']==0.
        assert (engine['status']=='PASS')==batch['engineering_pass']
        assert power['status']=='PASS' and power['ssh_alive'] and not power['shutdown_scheduled']
        seals[phase]=dict(relative_path=f'batches/{phase}/PRE_GT_SEAL.json',sha256=sha(before),
                     files=verified['files'],sealed_at=read(before)['time'],scoring_completed_at=scoring['time'])
        checks.append(dict(phase=phase,new_runs=batch['new_runs'],reused=batch['reused'],
            cumulative=batch['total_candidate_runs'],status=batch['status'],
            historical_rows=history['rows'],engineering_status=engine['status'],seal_sha256=sha(before)))
        score_rows.extend(dict(phase=phase,**row) for row in csvread(path/'scoring/ALL_SUPPORTS_METRICS.csv'))
    first,last=paths[0],paths[-1]
    csvwrite(HERE/'BATCH_AUDIT_SUMMARY.csv',checks)
    csvwrite(HERE/'ALL_SUPPORTS_METRICS.csv',score_rows)
    for name,source in [('SENTINEL_COMPARISON.csv',first),('ROUTE2_DIAGNOSTICS.csv',last),
                        ('STAGE2C_FINAL_FULL_CHECKLIST.csv',last)]:
        csvwrite(HERE/name,csvread(source/'scoring'/name))
    write(HERE/'PRE_GT_SEAL.json',dict(status='INDEX_OF_PRE_SCORING_PHASE_SEALS',phases=seals))
    diff=[]
    for name in plan['provenance']['algorithm_files']:
        a=(BASE/name).read_text(encoding='utf-8').splitlines(keepends=True)
        b=(first/name).read_text(encoding='utf-8').splitlines(keepends=True)
        diff.extend(difflib.unified_diff(a,b,fromfile='Stage_B2/'+name,tofile='Stage_B2_v4/'+name))
    (HERE/'ALGORITHM.diff').write_text(''.join(diff),encoding='utf-8',newline='\n')
    lines=['# Stage B2-v4 causal geometric-agreement gate','',
           f'**{state["disposition"]}** with {state["formal_runs"]} formal runs and one standalone GPU contract. '
           f'The last reached phase recorded {state["final_numeric_status"]}.',
           '', '## Completed phases','',
           table(['Phase','New runs','Reused','Cumulative','Decision','Reference rows reproduced'],
                 [[r['phase'],r['new_runs'],r['reused'],r['cumulative'],r['status'],r['historical_rows']] for r in checks]),
           '', '## Contract and runtime scope','',
           'The candidate uses the confirmed slots for online agreement and budget statistics. Final Pass 1 uses every final '
           'keyframe. The frozen CUDA kernels and Consensus gauge retain their audited dispatch. '
           'The two endpoint caps passed on isolated clones of real BA inputs.',
           '', 'Expected tau regimes are recorded for diagnosis. All promotion decisions use the preregistered numeric gates '
           'and engineering checks. The remote RTX 3090 follows KEEP_REMOTE_ONLINE.',
           '']
    for path in paths:
        lines+=['',f'## {path.name.title()}','',
                (path/'FINAL_REVIEW.md').read_text(encoding='utf-8').split('\n',1)[1].lstrip()]
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':
    main()
