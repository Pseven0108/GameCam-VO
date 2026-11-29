"""Move local read-only display inputs to R10 without signalling the server."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time
import psutil

BASE=Path(__file__).resolve().parent
OPS=BASE.parent
TB_PYTHON=Path('D:/aaa/envs/gamecam-tensorboard-readonly/Scripts/python.exe')

def main():
    prep=json.loads((BASE/'R10_PREPARATION.json').read_bytes())
    comparison=OPS/'TASK011E_TENSORBOARD_MULTI_METHOD_20261128'
    for proc in psutil.process_iter(['pid','cmdline']):
        try:
            args=proc.info['cmdline'] or []
            if any(Path(arg).name=='follow_comparison.py' for arg in args):
                raise RuntimeError('Wait for previous local comparison process to exit naturally: '+str(proc.pid))
        except psutil.Error:continue
    engineering=OPS/'TASK011E_TENSORBOARD_R10_READONLY_20261129';engineering.mkdir(exist_ok=True)
    source=OPS/'TASK011E_TENSORBOARD_R8_READONLY_20261129'/'follow_r8.py'
    (engineering/'follow_r10.py').write_text(source.read_text(encoding='utf-8').replace('R8','R10').replace('r8','r10'),encoding='utf-8')
    ate=OPS/'TASK011E_TENSORBOARD_KEYFRAME_ATE_R10_READONLY_20261129';ate.mkdir(exist_ok=True)
    previous=OPS/'TASK011E_TENSORBOARD_KEYFRAME_ATE_R8_READONLY_20261129'
    for name in ('pose_ate.py','follow_ate.py'):
        (ate/name).write_text((previous/name).read_text(encoding='utf-8').replace('online_ATE_A0_BA_sources_R8','online_ATE_A0_BA_sources_R10'),encoding='utf-8')
    cfg=json.loads((previous/'CONFIG.json').read_bytes())
    cfg.update(attempt_id=prep['attempt_id'],archive_root=prep['local_archive'])
    (ate/'CONFIG.json').write_text(json.dumps(cfg,indent=2)+'\n',encoding='utf-8')
    config=comparison/'CONFIG.json';old=config.read_bytes()
    backup=BASE/'TENSORBOARD_COMPARISON_CONFIG_BEFORE_R10.json'
    if backup.exists():raise FileExistsError('Never overwrite source handover evidence')
    backup.write_bytes(old)
    cfg=json.loads(old);cfg['remote_task']=prep['remote_task']
    before=json.loads(old);changed=[key for key in cfg if before.get(key)!=cfg[key]]
    assert changed==['remote_task'],changed
    temp=config.with_name('CONFIG.R10.tmp');temp.write_text(json.dumps(cfg,indent=2)+'\n',encoding='utf-8');os.replace(temp,config)
    marker=comparison/'STOP_LOCAL_COMPARISON'
    assert marker.is_file(),'Expected local comparison stop marker'
    (BASE/'COMPARISON_HANDOVER_STOP_MARKER.txt').write_bytes(marker.read_bytes());marker.unlink()
    launches=[]
    for script in (engineering/'follow_r10.py',ate/'follow_ate.py',comparison/'follow_comparison.py'):
        receipt=script.parent/'SERVICE_R10.json'
        if receipt.exists():raise FileExistsError('No duplicate R10 observer launches')
        with script.with_name(script.name+'.r10.stdout.log').open('xb') as out,script.with_name(script.name+'.r10.stderr.log').open('xb') as err:
            proc=subprocess.Popen([str(TB_PYTHON),'-B',str(script)],cwd=script.parent,
                stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        record=dict(pid=proc.pid,script=str(script),python=str(TB_PYTHON),started_unix=time.time(),
                    remote_writes=0,GPU_workloads_started=0,experiment_signalled=False)
        receipt.write_text(json.dumps(record,indent=2),encoding='utf-8');launches.append(record)
    value=dict(status='LOCAL_R10_OBSERVERS_STARTED',launches=launches,
        comparison_changed_keys=changed,existing_scores_preserved=True,remote_writes=0,
        experiment_signalled=False,browser_rendering_verified=False)
    (BASE/'VISUALIZATION_HANDOVER.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
    print(json.dumps(value,indent=2))

if __name__=='__main__':main()
