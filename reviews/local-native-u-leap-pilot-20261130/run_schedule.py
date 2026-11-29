"""Only four explicitly frozen local WSL tracking conditions, no retries."""
import json,pathlib,subprocess,sys,time,traceback,datetime
from pilot_utils import *
from run_wsl import command
def main():
    verify_lock()
    if (ROOT/'SCHEDULE_START.json').exists():raise RuntimeError('This one-shot schedule has already started')
    for f in ['predictions/leap/COMPLETE.json','predictions/pi3/COMPLETE.json','results/CPU_TESTS.json','results/GPU_FORMULA_TESTS.json','results/NATIVE_PREFLIGHT.json']:
        if not (ROOT/f).exists():raise RuntimeError('Missing prerequisite '+f)
    code=[dict(path=str(p.relative_to(ROOT)),sha256=sha(p)) for p in sorted(ROOT.rglob('*.py')) if '__pycache__' not in p.parts]
    write(ROOT/'EXECUTION_CODE_LOCK.json',dict(files=code,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    write(ROOT/'SCHEDULE_START.json',dict(status='STARTED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),arms=plan()['order'],remote_connections=0))
    outcomes=[]
    for arm in plan()['order']:
        for row in code:
            if sha(ROOT/row['path'])!=row['sha256']:raise RuntimeError('Execution source changed')
        log=ROOT/'logs'/f'track_{arm}.log';tic=time.perf_counter()
        with log.open('x',encoding='utf-8') as f:
            code_result=subprocess.call(command('candidate/scripts/run_arm.py',['--arm',arm]),stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
        row=dict(arm=arm,exit_code=code_result,seconds=time.perf_counter()-tic,log=str(log.relative_to(ROOT)))
        outcomes.append(row);write(ROOT/'RUN_OUTCOMES.json',outcomes);print('CONDITION_FINISHED',row,flush=True)
        if code_result:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',outcomes=outcomes,remaining=[a for a in plan()['order'] if a not in {o['arm'] for o in outcomes}]))
            raise SystemExit(code_result)
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),outcomes=outcomes))
if __name__=='__main__':main()
