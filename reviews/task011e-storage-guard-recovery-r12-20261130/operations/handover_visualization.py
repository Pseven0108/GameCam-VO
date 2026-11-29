"""Graceful handover of local read-only TensorBoard inputs to R12."""
from pathlib import Path
import argparse,json,os,subprocess,time
import psutil
BASE=Path(__file__).resolve().parent
OPS=BASE.parent
OLD_ENGINEERING=OPS/'TASK011E_TENSORBOARD_R11_READONLY_20261129'
OLD_ATE=OPS/'TASK011E_TENSORBOARD_KEYFRAME_ATE_R11_READONLY_20261129'
COMPARISON=OPS/'TASK011E_TENSORBOARD_MULTI_METHOD_20261128'
TB_PYTHON=Path('D:/aaa/envs/gamecam-tensorboard-readonly/Scripts/python.exe')

def main(request_only):
 if request_only:
  markers=[]
  for folder,name in ((OLD_ENGINEERING,'STOP_LOCAL_MONITOR'),(OLD_ATE,'STOP_LOCAL_ATE'),(COMPARISON,'STOP_LOCAL_COMPARISON')):
   p=folder/name
   if not p.exists():p.write_text('R12 local display source handover; no research signals.\n',encoding='utf-8')
   markers.append(str(p))
  (BASE/'DISPLAY_HANDOVER_REQUEST.json').write_text(json.dumps(dict(when_unix=time.time(),markers=markers,experiment_signalled=False),indent=2),encoding='utf-8')
  print('Requested graceful stop of local display readers only');return
 prep=json.loads((BASE/'R12_PREPARATION.json').read_text(encoding='utf-8'))
 for proc in psutil.process_iter(['pid','cmdline']):
  try:
   args=proc.info['cmdline'] or []
   if any(Path(arg).name=='follow_comparison.py' or str(OLD_ENGINEERING) in arg or str(OLD_ATE) in arg for arg in args):
    raise RuntimeError('Local display reader still exiting: '+str(proc.pid))
  except psutil.Error:pass
 engineering=OPS/'TASK011E_TENSORBOARD_R12_READONLY_20261130';engineering.mkdir(exist_ok=False)
 text=(OLD_ENGINEERING/'follow_r11.py').read_text(encoding='utf-8').replace('R11','R12').replace('r11','r12').replace('20261129','20261130')
 text=text.replace("94 + data", "134 + data").replace("'progress/reused_successful_runs': 94", "'progress/reused_successful_runs': 134")
 # Keep the original event root; only the new logical monitor Run is appended.
 (engineering/'follow_r12.py').write_text(text,encoding='utf-8')
 ate=OPS/'TASK011E_TENSORBOARD_KEYFRAME_ATE_R12_READONLY_20261130';ate.mkdir(exist_ok=False)
 for name in ('pose_ate.py','follow_ate.py'):
  text=(OLD_ATE/name).read_text(encoding='utf-8').replace('online_ATE_A0_BA_sources_R11','online_ATE_A0_BA_sources_R12')
  (ate/name).write_text(text,encoding='utf-8')
 cfg=json.loads((OLD_ATE/'CONFIG.json').read_text(encoding='utf-8'));cfg.update(attempt_id=prep['attempt_id'],archive_root=prep['local_archive'])
 (ate/'CONFIG.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
 config=COMPARISON/'CONFIG.json';original=config.read_bytes();(BASE/'TENSORBOARD_COMPARISON_CONFIG_BEFORE_R12.json').write_bytes(original)
 cfg=json.loads(original);cfg['remote_task']=prep['remote_task']
 assert [k for k in cfg if cfg[k]!=json.loads(original).get(k)]==['remote_task']
 temp=config.with_name('CONFIG.R12.tmp');temp.write_text(json.dumps(cfg,indent=2),encoding='utf-8');os.replace(temp,config)
 marker=COMPARISON/'STOP_LOCAL_COMPARISON';assert marker.is_file();(BASE/'COMPARISON_HANDOVER_STOP_MARKER.txt').write_bytes(marker.read_bytes());marker.unlink()
 launches=[]
 for script in (engineering/'follow_r12.py',ate/'follow_ate.py',COMPARISON/'follow_comparison.py'):
  receipt=script.parent/'SERVICE_R12.json'
  if receipt.exists():raise FileExistsError('No duplicate observer')
  with script.with_name(script.name+'.r12.stdout.log').open('xb') as out,script.with_name(script.name+'.r12.stderr.log').open('xb') as err:
   p=subprocess.Popen([str(TB_PYTHON),'-B',str(script)],cwd=script.parent,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
    creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
  r=dict(pid=p.pid,script=str(script),python=str(TB_PYTHON),started_unix=time.time(),remote_writes=0,GPU_workloads_started=0,experiment_signalled=False)
  receipt.write_text(json.dumps(r,indent=2),encoding='utf-8');launches.append(r)
 result=dict(status='LOCAL_R12_READERS_STARTED',launches=launches,comparison_changed_keys=['remote_task'],
  existing_scores_preserved=True,remote_writes=0,experiment_signalled=False,browser_rendering_verified=False)
 (BASE/'VISUALIZATION_HANDOVER.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--request-only',action='store_true');main(p.parse_args().request_only)
