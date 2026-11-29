"""Finite authorized cache/admission/24-trajectory schedule, no GPU retries."""
import datetime
import json
import pathlib
import subprocess
import sys
import time
import traceback
from anyup_utils import *
from run_wsl import command
from wait_local_gpu import wait


def invoke(log, argv):
    started=time.perf_counter()
    with (ROOT/'logs'/log).open('x',encoding='utf-8') as handle:
        result=subprocess.call(argv,cwd=ROOT,stdout=handle,stderr=subprocess.STDOUT)
    if result:raise RuntimeError(f'First engineering error (exit{result}); preserved logs/{log}; no retry')
    return time.perf_counter()-started


def main():
    assert not (ROOT/'EXECUTION_CODE_LOCK.json').exists(),'One-shot schedule already frozen'
    verify_lock()
    for f in ['CPU_TESTS.json','ANYUP_CPU_IMPORT.json']:
        assert read(ROOT/'results'/f)['status']=='PASS'
    files=[dict(path=str(f.relative_to(ROOT)),sha256=sha(f))
           for f in sorted(ROOT.rglob('*.py')) if 'upstream' not in f.parts and '__pycache__' not in f.parts]
    write(ROOT/'EXECUTION_CODE_LOCK.json',dict(files=files,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    write(ROOT/'EXPERIMENT_START.json',dict(status='QUEUED_FOR_LOCAL_GPU',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),max_tracking_runs=24,remote_connections=0))
    wait()
    verify_lock(execution=True)
    print('START_ANYUP_CACHE',flush=True)
    invoke('anyup_cache.log',[sys.executable,'-B',str(ROOT/'cache_anyup.py')])
    wait()
    print('START_NATIVE_ADMISSION',flush=True)
    invoke('native_preflight.log',command('preflight_native.py'))
    p=plan();schedule=[]
    for si,seed in enumerate(p['seeds']):
        for wi,w in enumerate(p['windows']):
            arms=p['arms'] if (si+wi)%2==0 else list(reversed(p['arms']))
            schedule.extend(dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm) for arm in arms)
    assert len(schedule)==24
    write(ROOT/'SCHEDULE_START.json',dict(status='STARTED',schedule=schedule,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    outcomes=[]
    for i,row in enumerate(schedule):
        wait()
        verify_lock(execution=True)
        name=run_id(row['window'],row['seed'],row['arm'])
        print('START_TRAJECTORY',i+1,'of24',name,flush=True)
        log=ROOT/'logs'/f'{name}.log'
        started=time.perf_counter()
        with log.open('x',encoding='utf-8') as handle:
            result=subprocess.call(command('candidate/scripts/run_arm.py',['--window',row['window'],'--seed',str(row['seed']),'--arm',row['arm']]),
                                   stdout=handle,stderr=subprocess.STDOUT,cwd=ROOT)
        outcomes.append(dict(row,exit_code=result,seconds=time.perf_counter()-started,log=str(log.relative_to(ROOT))))
        write(ROOT/'RUN_OUTCOMES.json',outcomes)
        print('FINISHED_TRAJECTORY',i+1,json.dumps(outcomes[-1]),flush=True)
        if result:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',outcomes=outcomes,remaining=schedule[i+1:]))
            raise RuntimeError('Trajectory failure preserved; no retry')
        if i==7:
            for done in outcomes:
                receipt=read(ROOT/'candidate/outputs'/run_id(done['window'],done['seed'],done['arm'])/'COMPLETE.json')
                assert receipt['status']=='COMPLETE' and receipt['frames']==64
            write(ROOT/'results/SEED43_ENGINEERING_GATE.json',dict(status='PASS',completed=8,GT_scored=False,proceed_with_remaining=16))
            print('SEED43_ENGINEERING_GATE_PASS',flush=True)
    verify_lock(execution=True)
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',outcomes=outcomes,completed=24,remote_connections=0,
          utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('ALL_24_TRAJECTORIES_COMPLETE',flush=True)


if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'EXPERIMENT_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0))
        raise
