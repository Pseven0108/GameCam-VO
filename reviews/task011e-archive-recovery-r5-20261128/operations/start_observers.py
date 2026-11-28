"""Run the independent progress reader and TensorBoard mirror, not the model."""
import ast,json,pathlib,subprocess,sys,time
from transport import BASE,atomic
def launch(cmd,cwd,prefix):
    with (cwd/(prefix+'.stdout.log')).open('xb') as o,(cwd/(prefix+'.stderr.log')).open('xb') as e:
        p=subprocess.Popen(cmd,cwd=cwd,stdout=o,stderr=e,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
    return p.pid
def main():
    if (BASE/'OBSERVER_START.json').exists():raise FileExistsError('Observers already started')
    old=BASE.parent/'TASK011E_TENSORBOARD_READONLY_20261128';new=BASE.parent/'TASK011E_TENSORBOARD_R5_READONLY_20261128'
    new.mkdir(exist_ok=False)
    s=(old/'follow_logs.py').read_text(encoding='utf-8')
    s=s.replace("SOURCE = BASE.parent / 'TASK011E_STORAGE_RESUME_R4_20261128'", "SOURCE = BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R5_20261128'")
    s=s.replace("LOGDIR = BASE / 'events'", "LOGDIR = BASE.parent / 'TASK011E_TENSORBOARD_READONLY_20261128' / 'events'")
    s=s.replace("LOGDIR / 'native'", "LOGDIR / 'native_R5'")
    s=s.replace("LOGDIR / 'durations'", "LOGDIR / 'durations_R5'")
    s=s.replace("LOGDIR / 'engineering_monitor'", "LOGDIR / 'engineering_monitor_R5'")
    s=s.replace('existing TASK011E R4 logs','existing TASK011E R5 logs')
    ast.parse(s);(new/'follow_logs.py').write_text(s,encoding='utf-8')
    # The old bridge's documented soft-stop does not stop the viewer or research process.
    (old/'STOP_LOCAL_VISUALIZATION').write_text('R4 mirror preserved; continuing with independent R5 namespaces.\n')
    monitor_pid=launch([sys.executable,'-B',str(BASE/'monitor.py'),'--watch'],BASE,'MONITOR_R5')
    py='D:/aaa/envs/gamecam-tensorboard-readonly/Scripts/python.exe'
    bridge_pid=launch([py,'-B',str(new/'follow_logs.py')],new,'bridge_R5')
    result=dict(started_unix=time.time(),monitor_pid=monitor_pid,bridge_pid=bridge_pid,url='http://127.0.0.1:16006/#scalars',viewer_reused=True,
        new_namespaces=['engineering_monitor_R5','durations_R5','native_R5'],original_events_preserved=True,experiment_changes=0,model_imports=0,GPU_calls=0,shutdown=False)
    atomic(BASE/'OBSERVER_START.json',result);atomic(new/'SERVICE_RECEIPT.json',result)
    (new/'README.md').write_text('''# TASK011E R5 TensorBoard

Viewer: http://127.0.0.1:16006/#scalars

Filter runs by R5. engineering_monitor_R5 shows read-only derived progress,
GPU readings, disk and snapshot archival. durations_R5 is completed runtime.
native_R5 contains byte-verified upstream event copies, currently mostly config text.
No fabricated ATE/RPE/loss or in-training GT scoring. Original viewer/history preserved.
The bridge reads remote event files at most once per120s; progress comes from a35s
read-only sampler. No changes to algorithms, RNG, frozen order or model environment.
''',encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
