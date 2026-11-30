"""One-shot bounded local schedule; no GT reads or failed-run retries."""
import datetime
import json
import subprocess
import sys
import time
import traceback
import numpy as np
from dinov3_utils import *
from run_wsl import command
from wait_local_gpu import wait

def invoke(log,argv):
    with (ROOT/'logs'/log).open('x',encoding='utf-8') as f:
        code=subprocess.call(argv,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if code:raise RuntimeError(f'First engineering error exit{code}; preserved logs/{log}; no retry')

def engineering_gate(outcomes):
    assert len(outcomes)==12
    rows=[];initial_differences=[]
    for w in plan()['windows']:
        heads=[];maps={}
        for arm in plan()['arms']:
            out=ROOT/'candidate/outputs'/run_id(w['window'],43,arm);c=read(out/'COMPLETE.json')
            assert c['frames']==64 and c['feature_assignments']>0
            heads.append(np.load(out/'initial_affine.npy',allow_pickle=False))
            calls=[json.loads(line) for line in (out/'BA_CALLS.jsonl').read_text().splitlines()]
            assert all(r['actual_native_feature_buffer'] and not r['native_arguments_changed'] for r in calls)
            updates=[r for r in calls if r['update_uncertainty']]
            assert updates and any(r['affine_update_l2']>0 for r in updates),'Native U did not update'
            assert any(r['source_UBA'] for r in calls),'Native UBA disabled'
            with np.load(out/'initial_head_U.npz',allow_pickle=False) as z:
                maps[arm]={int(t):u.copy() for t,u in zip(z['timestamps'],z['U'])}
            rows.append(dict(window=w['window'],arm=arm,feature_assignments=c['feature_assignments'],native_U_update_calls=len(updates)))
        assert all(np.array_equal(heads[0],v) for v in heads[1:]),'Initial affine identity mismatch'
        shared=sorted(set(maps['BASE_U_1'])&set(maps['DINOV3_U']))
        assert shared,'No matched RGB timestamps for initial-head comparison'
        base=np.stack([maps['BASE_U_1'][t] for t in shared]);candidate=np.stack([maps['DINOV3_U'][t] for t in shared])
        bw=np.clip(1/np.maximum(45*base-35,.1),0,1);cw=np.clip(1/np.maximum(45*candidate-35,.1),0,1)
        du=float(np.abs(candidate-base).mean());dw=float(np.abs(cw-bw).mean())
        initial_differences.append(dict(window=w['window'],matched_timestamps=shared,U_mean_abs_difference=du,UBA_mean_abs_difference=dw,
            description='Same numeric initial affine head and same RGB; distinct feature sources, not post-optimization same-state counterfactual'))
    effective=any(r['U_mean_abs_difference']>1e-7 and r['UBA_mean_abs_difference']>1e-7 for r in initial_differences)
    result=dict(status='PASS' if effective else 'STOP_NO_NATIVE_U_EFFECT',completed=12,rows=rows,initial_differences=initial_differences,GT_scored=False)
    write(ROOT/'results/SEED43_ENGINEERING_GATE.json',result)
    return effective

def main():
    assert not (ROOT/'EXECUTION_CODE_LOCK.json').exists(),'One-shot schedule already frozen'
    verify_lock()
    for f in ['CPU_TESTS.json','DINOV3_CPU_IMPORT.json']:assert read(ROOT/'results'/f)['status']=='PASS'
    files=[dict(path=str(f.relative_to(ROOT)),sha256=sha(f)) for f in sorted(ROOT.rglob('*.py')) if 'upstream' not in f.parts and 'toolchain' not in f.parts and '__pycache__' not in f.parts]
    write(ROOT/'EXECUTION_CODE_LOCK.json',dict(files=files,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    write(ROOT/'EXPERIMENT_START.json',dict(status='QUEUED_FOR_LOCAL_GPU',max_tracking_runs=36,remote_connections=0,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    wait();verify_lock(execution=True)
    print('START_DINOV3_SINGLE_FRAME',flush=True);invoke('dinov3_smoke.log',[sys.executable,'-B',str(ROOT/'cache_dinov3.py'),'--phase','smoke'])
    wait();print('START_NATIVE_ADMISSION',flush=True);invoke('native_preflight.log',command('preflight_native.py'))
    wait();print('START_DINOV3_REMAINING_CACHE',flush=True);invoke('dinov3_cache.log',[sys.executable,'-B',str(ROOT/'cache_dinov3.py'),'--phase','full'])
    schedule=[];p=plan()
    for si,seed in enumerate(p['seeds']):
        for wi,w in enumerate(p['windows']):
            shift=(si+wi)%3;arms=p['arms'][shift:]+p['arms'][:shift]
            schedule.extend(dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm) for arm in arms)
    assert len(schedule)==36
    write(ROOT/'SCHEDULE_START.json',dict(status='STARTED',schedule=schedule));outcomes=[]
    for i,row in enumerate(schedule):
        wait();verify_lock(execution=True)
        name=run_id(row['window'],row['seed'],row['arm']);print('START_TRAJECTORY',i+1,'of36',name,flush=True)
        started=time.perf_counter();log=ROOT/'logs'/f'{name}.log'
        with log.open('x',encoding='utf-8') as f:
            code=subprocess.call(command('candidate/scripts/run_arm.py',['--window',row['window'],'--seed',str(row['seed']),'--arm',row['arm']]),stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
        outcomes.append(dict(row,exit_code=code,seconds=time.perf_counter()-started,log=str(log.relative_to(ROOT))))
        write(ROOT/'RUN_OUTCOMES.json',outcomes);print('FINISHED_TRAJECTORY',i+1,code,flush=True)
        if code:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',outcomes=outcomes,remaining=schedule[i+1:]))
            raise RuntimeError('Trajectory failure preserved; no retry')
        if i==11:
            if not engineering_gate(outcomes):
                write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOP_NO_NATIVE_U_EFFECT',outcomes=outcomes,remaining=schedule[i+1:]));return
            print('SEED43_ENGINEERING_GATE_PASS',flush=True)
    verify_lock(execution=True)
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',outcomes=outcomes,completed=36,remote_connections=0,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('ALL_36_TRAJECTORIES_COMPLETE',flush=True)

if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'EXPERIMENT_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0))
        raise
