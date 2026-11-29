"""Twelve serial grid2x2 runs; stop at first failure and never retry."""
import datetime
import json
import shutil
import subprocess
import time
from common import ROOT,TASK,sha,put
from run_wsl import command

def main():
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text())
    cpu=json.loads((TASK/'reports/CPU_TEST_RESULTS.json').read_text())
    if not cpu['successful'] or cpu['cuda_initialized']:raise RuntimeError('CPU admission incomplete')
    put(TASK/'reports/SCHEDULER_START.json',dict(time=datetime.datetime.now().astimezone().isoformat(),
        protocol_sha256=sha(TASK/'configs/PROTOCOL.json'),tracking_budget=12,automatic_retries=0,new_model_forwards=0))
    completed=[]
    for spec in protocol['schedule']:
        rid=spec['run_id'];folder=TASK/'outputs'/rid;log=TASK/'reports'/('RUN_'+rid+'.log')
        if folder.exists() or log.exists():raise RuntimeError('Preserve existing attempt')
        if shutil.disk_usage(ROOT).free<11*1024**3:raise RuntimeError('Insufficient disk safety margin')
        put(TASK/'reports'/f"SLOT_{spec['sequence']:02d}_START.json",dict(run=spec,time=datetime.datetime.now().astimezone().isoformat()))
        print('TRACK_START',spec['sequence'],'OF_12',rid,flush=True)
        start=time.monotonic()
        args=['--window',spec['window'],'--mode','track','--arm',spec['arm'],'--seed',str(spec['seed']),'--attempt',spec['attempt']]
        with log.open('x',encoding='utf-8') as f:
            r=subprocess.run(command('observed_entry.py',args),stdout=f,stderr=subprocess.STDOUT)
        if r.returncode:
            put(TASK/'reports/STOPPED.json',dict(stage='TRACK',run=spec,exit_code=r.returncode,completed=completed,
                attempted=len(completed)+1,unstarted=12-len(completed)-1,automatic_retries=0))
            print('STOP_FIRST_FAILURE',rid,r.returncode,flush=True);raise SystemExit(r.returncode)
        receipt=json.loads((folder/'COMPLETE.json').read_text())
        if (receipt['frames'],receipt['seed'],receipt['arm'],receipt['status'])!=(64,spec['seed'],spec['arm'],'COMPLETE'):
            raise RuntimeError('Invalid completion identity')
        if sha(folder/'trajectory.npz')!=receipt['trajectory_sha256']:raise RuntimeError('Final trajectory hash mismatch')
        entry=dict(**spec,status='COMPLETE',frames_scored=64,wall_seconds=time.monotonic()-start,
                   trajectory_sha256=receipt['trajectory_sha256'])
        completed.append(entry);put(TASK/'reports'/f"SLOT_{spec['sequence']:02d}_TERMINAL.json",entry)
        print('TRACK_COMPLETE',len(completed),'OF_12',rid,flush=True)
    put(TASK/'reports/SCHEDULE_COMPLETE.json',dict(status='ALL_12_COMPLETE',runs=completed,success=12,attempted=12,
        unstarted=0,automatic_retries=0,new_model_forwards=0,server_connections=0))
    print('ALL_12_COMPLETE',flush=True)

if __name__=='__main__':main()
