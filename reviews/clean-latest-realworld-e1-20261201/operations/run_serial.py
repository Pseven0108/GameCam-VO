"""Exactly the four approved E1 runs; successful runs never repeated."""
import json,os,subprocess,sys,time,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import artifacts
from evaluate_canary import score,write_json,write_csv
SEQUENCES=('downtown1','downtown3','bonn_crowd','walking_xyz')
def control(*args):
 p=subprocess.run([sys.executable,str(HERE/'control.py'),*args],capture_output=True,encoding='utf-8',timeout=120)
 if p.returncode:raise RuntimeError(p.stderr[-3000:])
 return json.loads(p.stdout)
def emit(event,**fields):
 row=dict(event=event,time_unix=time.time(),**fields)
 with (HERE/'SERIAL_EVENTS.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
 print(json.dumps(row),flush=True)
def validate(attempt):
 p=HERE/'received'/attempt
 stages=[json.loads(line) for line in (p/'observer/D_STAGE_AUDIT.jsonl').read_text().splitlines()]
 calls=[json.loads(line) for line in (p/'observer/BA_CALLS.jsonl').read_text().splitlines()]
 main=[r for r in calls if r['phase']=='FRONTEND_MAIN_LOOP_LOCAL_BA']
 if not main or any(r['metric_depth_reg'] or not r['enable_udba'] or not r['enable_update_uncer'] or r['motion_only'] for r in main):raise RuntimeError('E1 D/W/U main-loop contract failed')
 if any(not r['restored'] or not r['before'] or r['during']!= (not r['initialized']) for r in stages):raise RuntimeError('E1 stage restoration failed')
 expected={'INITIALIZATION':True,'INITIALIZATION_SECOND_STAGE':True,'FINAL_GLOBAL_BA':False,'TRAJECTORY_FILLER':True}
 if any(r['phase'] not in expected and r['phase']!='FRONTEND_MAIN_LOOP_LOCAL_BA' for r in calls):raise RuntimeError('Unknown BA stage')
 if any(r['metric_depth_reg']!=expected[r['phase']] for r in calls if r['phase'] in expected):raise RuntimeError('Native non-local metric prior drift')
 result=dict(status='E1_STAGE_ONLY_CONFIRMED',BA_calls=len(calls),main_loop_BA=len(main),phase_counts={phase:sum(r['phase']==phase for r in calls) for phase in set(r['phase'] for r in calls)},W1_U1_main_loop=True,native_other_stages_preserved=True)
 write_json(HERE/'evaluation'/attempt/'STAGE_AUDIT_VALIDATION.json',result)
 return result
def main():
 lock=HERE/'SERIAL.lock'
 with lock.open('x') as f:f.write(str(os.getpid()))
 done=[];start=time.time()
 try:
  for sequence in SEQUENCES:
   attempt=f'e1_{sequence}_b560_s43_a01'
   status=control('status');item=next((x for x in status['attempts'] if x['attempt_id']==attempt),None)
   if item is None:
    if any(x['supervisor_live'] for x in status['attempts']):raise RuntimeError('Unexpected active run')
    if not sequence.startswith('downtown'):emit('STAGE',sequence=sequence,receipt=artifacts.stage(sequence))
    emit('LAUNCH',sequence=sequence,receipt=control('start','--sequence',sequence,'--attempt-id',attempt))
   while True:
    status=control('status');item=next(x for x in status['attempts'] if x['attempt_id']==attempt)
    write_json(HERE/'PROGRESS.json',dict(current=sequence,attempt=attempt,completed=done,total=4,status=item,resources={k:status[k] for k in ('gpu','shm_free_bytes','disk_free_bytes')},time_unix=time.time()))
    if item['supervisor_live']:
     emit('MONITOR',sequence=sequence,phase=item['execution_phase'],progress=item.get('progress'),disk_free=status['disk_free_bytes']);time.sleep(40);continue
    if item.get('record',{}).get('status') not in ('COMPLETE','COMPLETE_NEAR_LIMIT'):raise RuntimeError('Stopped run: '+json.dumps(item))
    break
   if not (HERE/'received'/attempt/'LOCAL_RECEIPT.json').exists():emit('RECEIVED',sequence=sequence,files=artifacts.receive(attempt)['file_count'])
   validation=validate(attempt);emit('STAGE_VERIFIED',sequence=sequence,**validation)
   path=HERE/'evaluation'/attempt/'summary.json';result=json.loads(path.read_text()) if path.exists() else score(attempt)
   emit('SCORED',**result)
   if not (HERE/f'{attempt}.result.cleanup.json').exists():artifacts.cleanup('result',attempt)
   if not sequence.startswith('downtown') and not (HERE/f'{sequence}.stage.cleanup.json').exists():artifacts.cleanup('stage',sequence)
   done.append(dict(sequence=sequence,attempt_id=attempt))
   write_csv(HERE/'evaluation/E1_FOUR_RUNS.csv',[json.loads((HERE/'evaluation'/x['attempt_id']/'summary.json').read_text()) for x in done])
  write_json(HERE/'E1_SERIAL_COMPLETE.json',dict(status='ALL_FOUR_E1_COMPLETE_AND_SCORED',completed=done,elapsed_s=time.time()-start,shutdown=False))
 except BaseException as e:
  write_json(HERE/'E1_SERIAL_BLOCKER.json',dict(status='STOPPED_WITHOUT_RETRY',completed=done,error=str(e),traceback=traceback.format_exc()));raise
 finally:lock.unlink(missing_ok=True)
if __name__=='__main__':main()
