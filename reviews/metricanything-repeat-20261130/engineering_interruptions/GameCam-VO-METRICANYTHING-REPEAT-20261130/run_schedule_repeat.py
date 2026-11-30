"""Execute exactly the approved paired schedule; never read evaluation GT."""
import datetime
import os
import subprocess
import sys
import time
from common import ROOT, plan, read, write, sha, verify_lock
from run_wsl import command


def main():
    if (ROOT/'START.json').exists():
        raise RuntimeError('One-shot schedule already started; preserve all attempts')
    p=plan(); verify_lock()
    if read(ROOT/'results/CPU_TESTS.json')['status']!='PASS' or read(ROOT/'results/PRIOR_AUDIT_COMPLETE.json')['status']!='PASS':
        raise RuntimeError('CPU/input preflight not passed')
    lock=dict(protocol_sha256=sha(ROOT/'PROTOCOL.json'),
        files=[dict(path=f.name,sha256=sha(f)) for f in sorted(ROOT.glob('*.py'))])
    write(ROOT/'EXECUTION_CODE_LOCK.json',lock)
    write(ROOT/'START.json',dict(status='STARTED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        scientific_conditions=24,seeds=p['seeds'],GT_read=False,remote_connections=0))
    outcomes=[]
    for condition in p['schedule']:
        if sha(ROOT/'PROTOCOL.json')!=lock['protocol_sha256']:
            raise RuntimeError('Protocol drift')
        for item in lock['files']:
            if sha(ROOT/item['path'])!=item['sha256']:
                raise RuntimeError('Execution source drift: '+item['path'])
        name=condition['window']+'__'+condition['arm']+'_seed'+str(condition['seed'])+'_001'
        out=ROOT/'outputs'/name
        print('START',len(outcomes)+1,'/24',name,flush=True)
        started=time.perf_counter()
        with (ROOT/'logs'/(name+'.log')).open('x',encoding='utf-8') as handle:
            status=subprocess.call(command('run_native.py',['--window',condition['window'],'--arm',condition['arm'],'--seed',str(condition['seed'])]),stdout=handle,stderr=subprocess.STDOUT,cwd=ROOT)
        if status==0 and not (out/'COMPLETE.json').exists():
            status=97
        if status:
            text=(ROOT/'logs'/(name+'.log')).read_text(encoding='utf-8',errors='replace')
            algorithm=(out/'ALGORITHM_FAILURE.json').exists() or 'Native BA nonfinite state' in text
            terminal='ALGORITHM_FAILURE' if algorithm else 'ENGINEERING_FAILURE'
            write(out/'TERMINAL.json',dict(status=terminal,condition=condition,exit_code=status))
        else:
            terminal='COMPLETE'
            write(out/'TERMINAL.json',dict(status=terminal,condition=condition,trajectory_sha256=read(out/'COMPLETE.json')['trajectory_sha256']))
        row=dict(**condition,task=name,exit_code=status,status=terminal,seconds=time.perf_counter()-started)
        outcomes.append(row)
        write(ROOT/'OUTCOMES.json',outcomes)
        print('FINISHED',row,flush=True)
        if terminal=='ENGINEERING_FAILURE':
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ENGINEERING_ERROR',outcomes=outcomes,unstarted=p['schedule'][len(outcomes):]))
            raise SystemExit(status)
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE_ALL_TERMINALS',tracking_conditions=24,
        completed=sum(r['status']=='COMPLETE' for r in outcomes),algorithm_failures=sum(r['status']=='ALGORITHM_FAILURE' for r in outcomes),
        outcomes=outcomes,GT_read=False,remote_connections=0))
    print('SCHEDULE_COMPLETE',len(outcomes),flush=True)


if __name__=='__main__':
    main()
