"""Twelve new serial attempts, fail closed and never retry or skip."""
import datetime, hashlib, json, pathlib, subprocess, sys, time
from run_wsl import command
ROOT=pathlib.Path(__file__).resolve().parent;TASK=ROOT/'candidate'

def put(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def main():
    p=TASK/'configs/PROTOCOL.json';protocol=json.loads(p.read_text())
    test=json.loads((TASK/'reports/CPU_TEST_RESULTS.json').read_text())
    if not test['successful'] or test['cuda_initialized']:raise RuntimeError('CPU admission did not pass')
    receipt=TASK/'reports/SCHEDULER_START.json'
    with receipt.open('x') as f:json.dump(dict(start=datetime.datetime.now().astimezone().isoformat(),protocol_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),budget=12),f,indent=2)
    completed=[]
    for row in protocol['schedule']:
        run=TASK/'outputs'/row['run_id'];log=TASK/'reports'/('RUN_'+row['run_id']+'.log')
        if run.exists() or log.exists():raise RuntimeError('Existing attempt never rerun: '+row['run_id'])
        args=['--arm',row['arm'],'--seed',str(row['seed']),'--attempt',row['attempt']]
        print('START',row['sequence'],row['run_id'],flush=True)
        put(TASK/'reports/SCHEDULE_PROGRESS.json',dict(status='RUNNING',current=row,completed=completed,total=12))
        started=time.monotonic()
        with log.open('x',encoding='utf-8') as f:
            res=subprocess.run(command('candidate/scripts/run_arm.py',args),stdout=f,stderr=subprocess.STDOUT)
        if res.returncode:
            put(TASK/'reports/SCHEDULE_FAILED.json',dict(run=row,exit_code=res.returncode,completed=completed,log=str(log),seconds=time.monotonic()-started))
            print('STOP_FAILURE',row['run_id'],res.returncode,flush=True);raise SystemExit(res.returncode)
        end=json.loads((run/'COMPLETE.json').read_text())
        if end['frames']!=64 or end['seed']!=row['seed'] or end['arm']!=row['arm'] or end['status']!='COMPLETE':raise RuntimeError('Invalid completion identity')
        completed.append(dict(**row,wall_seconds=time.monotonic()-started,trajectory_sha256=end['trajectory_sha256']))
        print('DONE',len(completed),row['run_id'],round(completed[-1]['wall_seconds'],2),flush=True)
    put(TASK/'reports/SCHEDULE_COMPLETE.json',dict(status='ALL_12_COMPLETE',runs=completed,retries=0))
    put(TASK/'reports/SCHEDULE_PROGRESS.json',dict(status='ALL_12_COMPLETE',completed=completed,total=12))

if __name__=='__main__':main()
