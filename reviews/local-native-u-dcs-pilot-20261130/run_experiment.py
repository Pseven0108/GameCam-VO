"""One-shot approved local schedule; first failure closes queue without retries."""
import datetime,subprocess,sys,time,traceback
import numpy as np
from dcs_utils import *
from run_wsl import command
from wait_local_gpu import wait

def engineering_gate(outcomes):
    assert len(outcomes)==16;rows=[];p=plan()
    for w in p['windows']:
        heads=[];record={}
        for arm in p['arms']:
            folder=ROOT/'candidate/outputs'/run_id(w['window'],43,arm)
            c=read(folder/'COMPLETE.json');assert c['frames']==64
            heads.append(np.load(folder/'initial_affine.npy',allow_pickle=False))
            calls=[json.loads(l) for l in (folder/'BA_CALLS.jsonl').read_text().splitlines()]
            assert all(r['actual_native_feature_buffer'] and r['only_network_weight_may_change'] for r in calls)
            assert any(r['update_uncertainty'] and r['affine_update_l2']>0 for r in calls)
            assert sum(r['stage']=='FINAL_GLOBAL_BA' for r in calls)==19
            assert all(not r['controlled'] for r in calls if r['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA')
            if arm=='DCS_U':
                active=[r for r in calls if r['controlled']];total=sum(r['positive_mass_edge_pixel_visits'] for r in active);changed=sum(r['spatial_changed_visits'] for r in active)
                record=dict(window=w['window'],environment=w['environment'],positive_mass_edge_pixel_visits=total,spatial_changed_visits=changed,
                    changed_fraction=changed/total if total else 0.,passed=total>0 and changed/total>=p['dcs']['coverage_gate'])
        assert all(np.array_equal(heads[0],h) for h in heads[1:]);rows.append(record)
    passed=sum(r['passed'] for r in rows)>=p['dcs']['min_windows']
    write(ROOT/'results/SEED43_ENGINEERING_GATE.json',dict(status='PASS' if passed else 'STOP_INSUFFICIENT_INTERVENTION',rows=rows,completed=16,GT_scored=False))
    return passed

def main():
    assert not (ROOT/'EXECUTION_CODE_LOCK.json').exists(),'One-shot schedule already started'
    verify_lock();assert read(ROOT/'results/CPU_TESTS.json')['status']=='PASS'
    files=[dict(path=f.relative_to(ROOT).as_posix(),sha256=sha(f)) for f in sorted(ROOT.rglob('*.py')) if '__pycache__' not in f.parts]
    write(ROOT/'EXECUTION_CODE_LOCK.json',dict(files=files,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    p=plan();schedule=[]
    for si,seed in enumerate(p['seeds']):
        for wi,w in enumerate(p['windows']):
            shift=(si+wi)%4;arms=p['arms'][shift:]+p['arms'][:shift]
            schedule.extend(dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm) for arm in arms)
    assert len(schedule)==48
    write(ROOT/'EXPERIMENT_START.json',dict(status='QUEUED_FOR_LOCAL_GPU',schedule=schedule,max_tracking_runs=48,remote_connections=0,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    wait();verify_lock(execution=True)
    with (ROOT/'logs/native_preflight.log').open('x',encoding='utf-8') as f:code=subprocess.call(command('preflight_native.py'),cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if code:raise RuntimeError('Native GPU admission failed; queue closed, no retry')
    assert read(ROOT/'results/NATIVE_PREFLIGHT.json')['status']=='PASS'
    write(ROOT/'SCHEDULE_START.json',dict(status='STARTED',schedule=schedule));outcomes=[]
    for i,row in enumerate(schedule):
        wait();verify_lock(execution=True)
        name=run_id(row['window'],row['seed'],row['arm']);print('START_TRAJECTORY',i+1,'of48',name,flush=True)
        started=time.perf_counter();log=ROOT/'logs'/f'{name}.log'
        with log.open('x',encoding='utf-8') as f:
            code=subprocess.call(command('candidate/scripts/run_arm.py',['--window',row['window'],'--seed',str(row['seed']),'--arm',row['arm']]),cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        outcomes.append(dict(row,exit_code=code,seconds=time.perf_counter()-started,log=log.relative_to(ROOT).as_posix()))
        write(ROOT/'RUN_OUTCOMES.json',outcomes);print('FINISHED_TRAJECTORY',i+1,code,flush=True)
        if code:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',outcomes=outcomes,remaining=schedule[i+1:]));raise RuntimeError('First failed trajectory; no retry')
        if i==15:
            if not engineering_gate(outcomes):
                write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOP_INSUFFICIENT_INTERVENTION',outcomes=outcomes,remaining=schedule[i+1:]));print('STOP_INSUFFICIENT_INTERVENTION',flush=True);return
            print('SEED43_ENGINEERING_GATE_PASS',flush=True)
    verify_lock(execution=True)
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',completed=48,outcomes=outcomes,remote_connections=0,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('ALL_48_TRAJECTORIES_COMPLETE',flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'EXPERIMENT_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0));raise
