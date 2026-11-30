"""Approved 256-frame cache and16 complete local runs; no second stage."""
import datetime,subprocess,time,traceback
import numpy as np
from dsine_utils import *
from run_wsl import command
from wait_local_gpu import wait

def invoke(script,log,args=()):
    with (ROOT/'logs'/log).open('x',encoding='utf-8') as f:
        code=subprocess.call(command(script,args),cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if code:raise RuntimeError(f'{script} failed with exit {code}; no automatic research retry; see {log}')

def engineering_gate():
    rows=[];p=plan()
    for w in p['windows']:
        heads=[]
        for arm in p['arms']:
            folder=ROOT/'candidate/outputs'/run_id(w['window'],43,arm)
            c=read(folder/'COMPLETE.json');assert c['frames']==64
            heads.append(np.load(folder/'initial_affine.npy',allow_pickle=False))
            calls=[json.loads(l) for l in (folder/'BA_CALLS.jsonl').read_text().splitlines()]
            assert all(r['actual_native_feature_buffer'] and r['only_network_weight_may_change'] for r in calls)
            assert any(r['update_uncertainty'] and r['affine_update_l2']>0 for r in calls)
            assert sum(r['stage']=='FINAL_GLOBAL_BA' for r in calls)==19
            assert all(not r['controlled'] for r in calls if r['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA')
            assert all(r['latest_cache_timestamp']<=r['input_index'] for r in calls if r['diagnostic'])
            if arm=='NORMAL_U':
                active=[r for r in calls if r['controlled']];total=sum(r['positive_mass_edge_pixel_visits'] for r in active)
                changed=sum(r['actual_changed_visits'] for r in active);eligible=sum(r['eligible_normal_visits'] for r in active)
                mass=sum(r['entry_base_mass'] for r in active);applied=sum(r['entry_applied_mass'] for r in active)
                rows.append(dict(window=w['window'],environment=w['environment'],positive_mass_edge_pixel_visits=total,
                    eligible_normal_visits=eligible,actual_changed_visits=changed,changed_fraction=changed/total if total else 0.,
                    cumulative_effective_mass_reduction=1-applied/mass if mass else 0.,
                    passed=total>0 and changed/total>=p['dsine']['coverage_gate']))
        assert all(np.array_equal(heads[0],h) for h in heads[1:]),'Initial affine mismatch'
    passed=sum(r['passed'] for r in rows)>=p['dsine']['min_windows']
    write(ROOT/'results/SEED43_ENGINEERING_GATE.json',dict(status='PASS' if passed else 'INSUFFICIENT_INTERVENTION',rows=rows,completed=16,GT_scored=False))

def main():
    verify_lock(execution=True);assert not (ROOT/'EXPERIMENT_START.json').exists(),'One-shot experiment'
    p=plan();assert p['seeds']==[43] and p['max_tracking_runs']==16
    write(ROOT/'EXPERIMENT_START.json',dict(status='STARTED',max_tracking_runs=16,seeds=[43],remote_connections=0,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    wait();invoke('infer_normals.py','infer_normals.log')
    assert read(ROOT/'results/NORMAL_CACHE_COMPLETE.json')['frames']==256
    files=list((ROOT/'candidate/cache').rglob('*.npz'))+list((ROOT/'candidate/cache').rglob('RECEIPT.json'))
    assert len(files)==260
    write(ROOT/'NORMAL_CACHE_LOCK.json',dict(files=[dict(path=f.relative_to(ROOT).as_posix(),sha256=sha(f)) for f in sorted(files)],frames=256))
    wait();verify_lock(execution=True);invoke('preflight_native.py','native_preflight.log')
    schedule=[]
    for wi,w in enumerate(p['windows']):
        arms=p['arms'][wi:]+p['arms'][:wi]
        schedule.extend(dict(window=w['window'],environment=w['environment'],seed=43,arm=arm) for arm in arms)
    assert len(schedule)==16
    write(ROOT/'SCHEDULE_START.json',dict(status='STARTED',schedule=schedule,max_tracking_runs=16));outcomes=[]
    for i,row in enumerate(schedule):
        wait();verify_lock(execution=True)
        name=run_id(row['window'],43,row['arm']);print('START_TRAJECTORY',i+1,'of16',name,flush=True)
        start=time.perf_counter();log=ROOT/'logs'/f'{name}.log'
        with log.open('x',encoding='utf-8') as f:
            code=subprocess.call(command('candidate/scripts/run_arm.py',['--window',row['window'],'--seed','43','--arm',row['arm']]),cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        outcomes.append(dict(row,exit_code=code,seconds=time.perf_counter()-start,log=log.relative_to(ROOT).as_posix()))
        write(ROOT/'RUN_OUTCOMES.json',outcomes);print('FINISHED_TRAJECTORY',i+1,'exit',code,flush=True)
        if code:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',outcomes=outcomes,remaining=schedule[i+1:],GT_scored=False))
            raise RuntimeError('First trajectory failure; queue closed without scientific retry')
    verify_lock(execution=True);engineering_gate()
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',completed=16,outcomes=outcomes,remote_connections=0,GT_scored=False,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('ALL_16_TRAJECTORIES_COMPLETE',flush=True)

if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'EXPERIMENT_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0,GT_scored=False));raise
