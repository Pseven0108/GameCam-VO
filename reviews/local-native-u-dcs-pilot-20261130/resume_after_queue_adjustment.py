"""Continue only unstarted runs after a recorded operational queue correction."""
import datetime,subprocess,sys,time,traceback
from dcs_utils import *
from run_wsl import command
from run_experiment import engineering_gate
from wait_local_gpu import snapshot

def wait():
    consecutive=0;last=None
    while True:
        state=snapshot()
        state['original_ready']=state['ready']
        state['ready']=not state['other_jobs'] and state['free_MiB']>=5.7*1024 and state['gpu_utilization_percent']<=30
        consecutive=consecutive+1 if state['ready'] else 0
        state.update(consecutive_idle_checks=consecutive,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            operational_adjustment='Desktop utilization <=30%; no other local research jobs and >=5.7GiB free still mandatory')
        write(ROOT/'results/LOCAL_GPU_QUEUE.json',state)
        marker=(bool(state['other_jobs']),state['ready'])
        if marker!=last:print('LOCAL_GPU_QUEUE',json.dumps(state),flush=True);last=marker
        if consecutive>=2:return
        time.sleep(15)

def main():
    assert not (ROOT/'QUEUE_ADJUSTMENT_START.json').exists(),'Operational resume already started'
    assert not any((ROOT/f).exists() for f in ['SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json','SCHEDULE_COMPLETE.json'])
    verify_lock(execution=True)
    assert not (ROOT/'results/scoring').exists(),'No GT scores before queue recovery'
    schedule=read(ROOT/'EXPERIMENT_START.json')['schedule'];outcomes=read(ROOT/'RUN_OUTCOMES.json')
    assert len(outcomes)==3 and all(r['exit_code']==0 for r in outcomes)
    for i,row in enumerate(outcomes):
        assert all(row[k]==schedule[i][k] for k in ['window','environment','seed','arm'])
        folder=ROOT/'candidate/outputs'/run_id(row['window'],row['seed'],row['arm']);done=read(folder/'COMPLETE.json')
        assert done['frames']==64 and sha(folder/'trajectory.npz')==done['trajectory_sha256']
    record=dict(status='RESUME_ONLY_UNSTARTED',reason='Repeated idle desktop utilization around10-25% blocked two consecutive <10% checks despite no competing research jobs and sufficient memory',
        corrected_limit_percent=30,original_limit_percent=10,free_memory_requirement_GiB=5.7,other_research_jobs_must_be_absent=True,
        protected_protocol_sha256=sha(ROOT/'PROTOCOL.json'),original_execution_lock_sha256=sha(ROOT/'EXECUTION_CODE_LOCK.json'),
        original_scripts_unchanged=True,completed_preserved=3,next_schedule_index=3,GT_deserialized=False,research_retries=0,remote_connections=0,
        effect='Only operational admission; desktop contention can affect recorded runtime, which is descriptive. No model, weights, solver arguments, geometry, DCS settings or scores changed.',
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    write(ROOT/'ENGINEERING_QUEUE_ADJUSTMENT.json',record)
    write(ROOT/'QUEUE_ADJUSTMENT_CODE_LOCK.json',dict(files=[dict(path=pathlib.Path(__file__).name,sha256=sha(__file__))],original_execution_lock_sha256=sha(ROOT/'EXECUTION_CODE_LOCK.json')))
    write(ROOT/'QUEUE_ADJUSTMENT_START.json',record)
    for i in range(len(outcomes),len(schedule)):
        row=schedule[i];wait();verify_lock(execution=True)
        for locked in read(ROOT/'QUEUE_ADJUSTMENT_CODE_LOCK.json')['files']:assert sha(ROOT/locked['path'])==locked['sha256']
        name=run_id(row['window'],row['seed'],row['arm']);assert not (ROOT/'candidate/outputs'/name).exists()
        print('START_TRAJECTORY',i+1,'of48',name,flush=True);started=time.perf_counter();log=ROOT/'logs'/f'{name}.log'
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
