"""Resume after CPU-only lock-path parsing failure, reusing all cached features.

No previous scientific trajectory or native GPU identity test was started.
The original scheduler, input lock, scientific code and protocol stay sealed.
"""
import datetime
import json
import subprocess
import time
import traceback
from anyup_utils import *
from run_wsl import command
from wait_local_gpu import wait
from run_experiment import invoke


def main():
    assert not (ROOT/'SCHEDULE_START.json').exists()
    assert not (ROOT/'RESUME_START.json').exists()
    assert not (ROOT/'results/NATIVE_PREFLIGHT.json').exists()
    assert read(ROOT/'CACHE_COMPLETE.json')['frames']==256
    assert not any((ROOT/'candidate/outputs').iterdir())
    verify_lock(execution=True)
    write(ROOT/'RESUME_START.json',dict(status='CPU_PATH_NORMALIZATION_FIX',cache_regenerated=False,
          previous_trajectory_attempts=0,previous_native_GPU_identity_attempts=0,remote_connections=0,
          utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    wait()
    invoke('native_preflight_after_path_fix.log',command('preflight_native.py'))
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
        write(ROOT/'RESUME_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0))
        raise
