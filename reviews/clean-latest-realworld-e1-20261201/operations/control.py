"""Bounded task controller. Strict host checking is inherited from transport."""
import argparse,base64,hashlib,json,re,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
PREP=json.loads((HERE/'MIGRATION_PREPARATION.json').read_text())
ROOT=PREP['remote_root']
PYTHON='/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python'

def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=('update-runtime','dry-run','start','status'));p.add_argument('--sequence',default='downtown1');p.add_argument('--group',choices=('native','geometry'),default='native');p.add_argument('--attempt-id');p.add_argument('--verbose',action='store_true');a=p.parse_args()
 request=vars(a)|{'root':ROOT,'python':PYTHON}
 if a.action=='update-runtime':request['files']={p.name:base64.b64encode(p.read_bytes()).decode() for p in (HERE/'runtime').glob('*.py')}
 if a.action in ('start','dry-run') and not a.attempt_id:raise RuntimeError('Explicit unique attempt ID required')
 code=r'''
import sys,json,pathlib,os,subprocess,hashlib,base64,shutil,time
r=json.loads(sys.stdin.buffer.read());root=pathlib.Path(r['root'])
def read(p):return json.loads(p.read_text()) if p.is_file() else None
def live(pid):
 try:os.kill(pid,0);return pathlib.Path(f'/proc/{pid}/stat').read_text().split()[2]!='Z'
 except (OSError,FileNotFoundError):return False
def command(args):
 p=subprocess.run(args,capture_output=True,text=True,timeout=15);return {'rc':p.returncode,'out':p.stdout.strip(),'err':p.stderr[-1000:]}
action=r['action']
if action=='update-runtime':
 if not (root/'scripts').exists():(root/'scripts').symlink_to(root/'runtime',target_is_directory=True)
 for p in (root/'evidence').glob('*.start.json'):
  state=read(p)
  if live(state['pid']):raise RuntimeError('Cannot edit runtime while task supervisor is live')
 receipts=[]
 for name,encoded in r['files'].items():
  if pathlib.Path(name).name!=name:raise RuntimeError('Invalid runtime name')
  target=root/'runtime'/name;payload=base64.b64decode(encoded)
  if target.exists() and target.read_bytes()!=payload:
   digest=hashlib.sha256(target.read_bytes()).hexdigest()
   backup=root/'evidence'/f'{name}.{digest[:12]}.prestart';backup.write_bytes(target.read_bytes())
  target.write_bytes(payload);receipts.append({'file':name,'sha256':hashlib.sha256(payload).hexdigest()})
 result={'runtime_files':receipts,'status':'RUNTIME_UPDATED_WITH_NO_ACTIVE_TASK'}
elif action in ('start','dry-run'):
 attempt=r['attempt_id'];target=root/'runs'/attempt
 if target.exists():raise RuntimeError('Attempt exists; no overwrite/retry')
 if shutil.disk_usage(root).free<10*1024**3+128*1024**2:raise RuntimeError('STORAGE_BLOCKED')
 cmd=[r['python'],'-B',str(root/'runtime/run_remote.py'),'--sequence',r['sequence'],'--group',r['group'],'--buffer','560','--attempt-id',attempt]
 if action=='dry-run':
  pr=subprocess.run(cmd+['--dry-run'],capture_output=True,text=True,timeout=60)
  result={'status':'DRY_RUN_PASSED' if pr.returncode==0 else 'DRY_RUN_FAILED','rc':pr.returncode,'stderr':pr.stderr[-4000:],'stdout_tail':pr.stdout[-2000:]}
 else:
  apps=command(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader'])
  if apps['rc'] or apps['out']:raise RuntimeError('GPU busy/unavailable; no process will be terminated')
  gpu=command(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader,nounits'])
  if 'RTX 3090' not in gpu['out'] or int(gpu['out'].split(',')[-1].strip())<23000:raise RuntimeError('GPU admission failed')
  for p in (root/'evidence').glob('*.start.json'):
   state=read(p)
   if live(state['pid']):raise RuntimeError('Another task supervisor is already live')
  log=root/'evidence'/f'{attempt}.launcher.log'
  env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONUNBUFFERED']='1';env['MPLBACKEND']='Agg'
  with log.open('wb') as out:
   child=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=True,env=env,cwd=root)
  runtime_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'runtime').glob('*.py')}
  result={'attempt_id':attempt,'pid':child.pid,'command':cmd,'started_unix':time.time(),'gpu_before':gpu,'buffer':560,'status':'LAUNCHED','isolated_runtime_sha256':runtime_hashes}
  (root/'evidence'/f'{attempt}.start.json').write_text(json.dumps(result,indent=2))
else:
 attempts=[]
 for d in sorted((root/'runs').iterdir()):
  if not d.is_dir():continue
  state=read(d/'attempt.json');start=read(root/'evidence'/f'{d.name}.start.json')
  log=d/'logs/stdout.log'
  launcher=root/'evidence'/f'{d.name}.launcher.log'
  full_log=log.read_bytes().decode(errors='replace') if log.exists() else (launcher.read_bytes().decode(errors='replace') if launcher.exists() else '')
  tail=full_log[-5000:]
  phase='MODEL_INITIALIZATION'
  if '[TRACKER]' in full_log:phase='TRACKING'
  if 'Tracking Done!' in full_log:phase='TRACKING_COMPLETE'
  if 'Final Global BA Triggered!' in full_log:phase='FINAL_GLOBAL_BA'
  if 'Final Global BA Done!' in full_log:phase='LOSSLESS_VIDEO_OUTPUT'
  if 'Saved final depth video:' in full_log:phase='KEYFRAME_EVALUATION'
  if 'Filling full trajectory ...' in full_log:phase='TRAJECTORY_FILLER'
  if 'Metrics Evaluation Done!' in full_log:phase='OUTPUT_FINALIZATION'
  if state and state.get('status') in ('COMPLETE','COMPLETE_NEAR_LIMIT','FAILED','ARTIFACT_VALIDATION_FAILED'):phase=state['status']
  attempts.append({'attempt_id':d.name,'record':state,'supervisor_live':live(start['pid']) if start else False,'execution_phase':phase,'log_tail':tail})
 result={'checked_unix':time.time(),'remote_root':str(root),'attempts':attempts,'gpu':command(['nvidia-smi','--query-gpu=name,memory.used,memory.free,utilization.gpu','--format=csv,noheader,nounits']),'shm_free_bytes':shutil.disk_usage('/dev/shm').free,'disk_free_bytes':shutil.disk_usage(root).free}
print(json.dumps(result))
'''
 result=json.loads(remote(code,data=json.dumps(request).encode(),timeout=100))
 atomic(HERE/(('STATUS' if a.action=='status' else a.action.replace('-','_')+'_'+str(a.attempt_id or 'runtime'))+'.json'),result)
 if a.action=='status':
  for x in result['attempts']:
   record=x.get('record') or {}
   x['record']={k:record[k] for k in ('status','sequence','group','buffer','elapsed_seconds','gpu_peak_used_mib','gpu_min_free_mib','artifacts','preflight_error','monitor_error') if k in record}
   if not a.verbose:
    tail=x['log_tail'];plain=re.sub(r'\x1b\[[0-9;]*m','',tail)
    progress=re.findall(r'\d+/\d+\s+\[[^\]]+\]',plain)
    x['progress']=progress[-1] if progress else None
    x['log_tail']=plain[-1200:] if record.get('status') not in ('RUNNING','DRY_RUN_CONFIG_VALIDATED') else plain[-250:]
 print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
