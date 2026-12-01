"""Continue the approved seven-sequence/two-arm plan, concurrency exactly one.

No retries or failed-run skipping. Completed attempts are received and scored
once; only verified copies created by this task are eligible for reclamation.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import artifacts
from evaluate_canary import score,write_csv,write_json

SEQUENCES=['downtown1','downtown3','walking_xyz','walking_halfsphere','bonn_crowd','bonn_balloon','sitting_static']
OVERRIDES=json.loads((HERE/'REVIEWED_ATTEMPT_OVERRIDES.json').read_text()) if (HERE/'REVIEWED_ATTEMPT_OVERRIDES.json').exists() else {}
PLAN=[{'sequence':seq,'group':group,'attempt_id':OVERRIDES.get(group+'_'+seq,f'{group}_{seq}_b560_server_a'+('02' if group=='native' and seq=='downtown1' else '01'))} for group in ('native','geometry') for seq in SEQUENCES]


def control(*args):
    env=os.environ.copy();env['PYTHONIOENCODING']='utf-8';env['PYTHONUTF8']='1'
    p=subprocess.run([sys.executable,str(HERE/'control.py'),*args],capture_output=True,text=True,encoding='utf-8',env=env,timeout=120)
    if p.returncode:raise RuntimeError('Controller failed: '+p.stderr[-3000:])
    return json.loads(p.stdout)


def emit(event,**fields):
    row={'time_unix':time.time(),'event':event,**fields}
    with (HERE/'CONTINUATION_EVENTS.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    print(json.dumps(row,ensure_ascii=False),flush=True)


def main():
    lock=HERE/'CONTINUATION.lock'
    with lock.open('x') as f:f.write(str(os.getpid()))
    started=time.time();done=[]
    try:
        write_json(HERE/'SERIAL_PLAN.json',{'plan':PLAN,'concurrency':1,'buffer':560,'seed':43,'automatic_retries':False,'shutdown':False,'storage_floor_bytes':10*1024**3})
        for task in PLAN:
            attempt=task['attempt_id'];sequence=task['sequence']
            status=control('status')
            existing=next((x for x in status['attempts'] if x['attempt_id']==attempt),None)
            if existing is None:
                if any(x['supervisor_live'] for x in status['attempts']):raise RuntimeError('Unexpected running attempt; no concurrent launch')
                # Publish task-only I/O repairs exclusively between model runs.
                control('update-runtime')
                if not sequence.startswith('downtown'):
                    stage_receipt=HERE/f'{sequence}.stage.json'
                    cleanup_receipt=HERE/f'{sequence}.stage.cleanup.json'
                    # A cleaned staging copy must be recopied from its preserved local source.
                    if not stage_receipt.exists() or (cleanup_receipt.exists() and cleanup_receipt.stat().st_mtime>stage_receipt.stat().st_mtime):
                        emit('DATA_STAGE_BEGIN',sequence=sequence)
                        result=artifacts.stage(sequence);emit('DATA_STAGE_VERIFIED',**result)
                emit('LAUNCH',**task)
                control('start','--sequence',sequence,'--group',task['group'],'--attempt-id',attempt)
            while True:
                status=control('status');item=next((x for x in status['attempts'] if x['attempt_id']==attempt),None)
                if item is None:raise RuntimeError('Launched attempt missing')
                write_json(HERE/'PROGRESS.json',{'phase':'RUNNING','current':task,'completed':done,'completed_count':len(done),'total':len(PLAN),'status':item,'resources':{k:status[k] for k in ('gpu','shm_free_bytes','disk_free_bytes')},'checked_unix':status['checked_unix']})
                record=item.get('record') or {}
                if item['supervisor_live']:
                    emit('MONITOR',attempt_id=attempt,status=record.get('status'),progress=item.get('progress'),gpu=status['gpu']['out'],disk_free_bytes=status['disk_free_bytes'])
                    time.sleep(45);continue
                if record.get('status')!='COMPLETE':
                    raise RuntimeError(f"Stopped attempt requires review, no retry/skip: {attempt} status={record.get('status')} {item.get('log_tail','')[-1000:]}")
                break
            receipt_path=HERE/'received'/attempt/'LOCAL_RECEIPT.json'
            if not receipt_path.exists():
                emit('RECEIVE_BEGIN',attempt_id=attempt);received=artifacts.receive(attempt)
                emit('RECEIVE_VERIFIED',attempt_id=attempt,file_count=received['file_count'],bytes=received['total_bytes'])
            summary_path=HERE/'evaluation'/attempt/'summary.json'
            result=json.loads(summary_path.read_text()) if summary_path.exists() else score(attempt)
            emit('INDEPENDENT_SCORE_COMPLETE',**result)
            if not (HERE/f'{attempt}.result.cleanup.json').exists():emit('OWN_RESULT_COPY_RECLAIMED',**artifacts.cleanup('result',attempt))
            if not sequence.startswith('downtown'):
                cleanup_receipt=HERE/f'{sequence}.stage.cleanup.json';stage_receipt=HERE/f'{sequence}.stage.json'
                if not cleanup_receipt.exists() or cleanup_receipt.stat().st_mtime<stage_receipt.stat().st_mtime:emit('OWN_STAGE_COPY_RECLAIMED',**artifacts.cleanup('stage',sequence))
            done.append(task)
            summaries=[json.loads((HERE/'evaluation'/x['attempt_id']/'summary.json').read_text()) for x in done]
            write_csv(HERE/'evaluation/ALL_RUNS.csv',summaries)
            write_json(HERE/'PROGRESS.json',{'phase':'BETWEEN_RUNS','completed':done,'completed_count':len(done),'total':len(PLAN),'checked_unix':time.time()})
        write_json(HERE/'SERIAL_COMPLETE.json',{'status':'ALL_14_COMPLETE_AND_INDEPENDENTLY_SCORED','completed':done,'elapsed_seconds':time.time()-started,'shutdown':False})
        emit('ALL_14_COMPLETE_AND_INDEPENDENTLY_SCORED',elapsed_seconds=time.time()-started)
    except BaseException as exc:
        write_json(HERE/'SERIAL_BLOCKER.json',{'status':'STOPPED_NO_RETRY','completed':done,'error':str(exc),'traceback':traceback.format_exc(),'time_unix':time.time(),'shutdown':False})
        emit('STOPPED_NO_RETRY',error=str(exc));raise
    finally:
        lock.unlink(missing_ok=True)


if __name__=='__main__':main()
