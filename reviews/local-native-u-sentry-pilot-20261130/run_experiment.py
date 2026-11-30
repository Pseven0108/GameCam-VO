"""Finite local48 schedule, conditional on frozen coverage/engineering gates."""
import time,subprocess,sys,datetime,traceback
from sentry_utils import *
from run_wsl import command
from wait_local_gpu import wait
def invoke(name,cmd):
    with (ROOT/'logs'/name).open('x',encoding='utf-8') as f:rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
    if rc:raise RuntimeError(f'First failure in {name}; exit{rc}; queue stopped without retry')
def main():
    for name in ['MASK_CPU_TESTS','HISTORY_CPU_TESTS']:assert read(ROOT/f'results/{name}.json')['status']=='PASS'
    while not (ROOT/'CACHE_COMPLETE.json').exists():
        if (ROOT/'CACHE_STOPPED.json').exists():raise RuntimeError('Mask inference failed; no tracking')
        time.sleep(10)
    gate=read(ROOT/'results/MASK_COVERAGE_GATE.json')
    if gate['status']!='PASS':
        write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOP_INSUFFICIENT_MASK_COVERAGE',tracking_attempts=0,gate=gate,GT_scored=False));print('COVERAGE_STOP',flush=True);return
    verify_lock();assert not (ROOT/'EXECUTION_CODE_LOCK.json').exists()
    for row in read(ROOT/'results/INFERENCE_CODE_LOCK.json')['files']:assert sha(ROOT/row['path'])==row['sha256']
    files=[dict(path=f.relative_to(ROOT).as_posix(),sha256=sha(f)) for f in sorted(ROOT.rglob('*.py')) if 'upstream' not in f.parts and '__pycache__' not in f.parts]
    for w in plan()['windows']:
        for f in (ROOT/'predictions'/w['window']).glob('*.npz'):files.append(dict(path=f.relative_to(ROOT).as_posix(),sha256=sha(f)))
        f=ROOT/'predictions'/w['window']/'COMPLETE.json';files.append(dict(path=f.relative_to(ROOT).as_posix(),sha256=sha(f)))
    write(ROOT/'EXECUTION_CODE_LOCK.json',dict(protocol_sha256=sha(ROOT/'PROTOCOL.json'),files=files))
    wait();invoke('native_preflight.log',command('preflight_native.py'))
    p=plan();schedule=[]
    for si,seed in enumerate(p['seeds']):
        for wi,w in enumerate(p['windows']):
            n=(si+wi)%4;arms=p['arms'][n:]+p['arms'][:n]
            schedule.extend(dict(window=w['window'],environment=w['environment'],seed=seed,arm=a) for a in arms)
    assert len(schedule)==48
    write(ROOT/'SCHEDULE_START.json',dict(status='STARTED',schedule=schedule,remote_connections=0))
    outcomes=[]
    for i,row in enumerate(schedule):
        wait();verify_lock(execution=True)
        name=run_id(row['window'],row['seed'],row['arm']);print('START_TRAJECTORY',i+1,'of48',name,flush=True)
        start=time.perf_counter()
        invoke(name+'.log',command('candidate/scripts/run_arm.py',['--window',row['window'],'--seed',str(row['seed']),'--arm',row['arm']]))
        receipt=read(ROOT/'candidate/outputs'/name/'COMPLETE.json');assert receipt['frames']==64
        outcomes.append(dict(row,seconds=time.perf_counter()-start,status='COMPLETE'));write(ROOT/'RUN_OUTCOMES.json',outcomes)
        print('FINISHED_TRAJECTORY',i+1,name,flush=True)
        if i==15:
            checks=[]
            for w in p['windows']:
                folder=ROOT/'candidate/outputs'/run_id(w['window'],43,'TRUSTED_HISTORY_U')
                calls=[json.loads(l) for l in (folder/'BA_CALLS.jsonl').read_text().splitlines()]
                active=[r for r in calls if r['controlled']]
                changed=sum(r['spatial_changed_visits'] for r in active);total=sum(r['edge_pixel_visits'] for r in active)
                fraction=changed/total if total else 0.
                checks.append(dict(window=w['window'],changed_visits=changed,total_visits=total,fraction=fraction,
                    eligible=fraction>=p['tracking_coverage_gate']['min_nonidentity_edge_pixel_fraction']))
            passed=sum(r['eligible'] for r in checks)>=p['tracking_coverage_gate']['minimum_windows']
            write(ROOT/'results/SEED43_ENGINEERING_GATE.json',dict(status='PASS' if passed else 'STOP_INSUFFICIENT_INTERVENTION',completed=16,checks=checks,GT_scored=False))
            if not passed:
                write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOP_INSUFFICIENT_INTERVENTION',completed=16,remaining=schedule[16:],GT_scored=False));print('INTERVENTION_COVERAGE_STOP',flush=True);return
            print('SEED43_GATE_PASS',flush=True)
    verify_lock(execution=True);write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',completed=48,outcomes=outcomes,remote_connections=0))
    print('ALL_48_COMPLETE',flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'EXPERIMENT_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0));raise
