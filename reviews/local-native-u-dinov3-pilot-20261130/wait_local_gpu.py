"""Wait for existing local research jobs, without stopping or editing them."""
import datetime
import json
import subprocess
import time
from dinov3_utils import ROOT, write


def snapshot():
    ps = "Get-CimInstance Win32_Process -Filter \"Name = 'python.exe'\" | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    result=subprocess.run(['powershell.exe','-NoProfile','-Command',ps],capture_output=True,text=True,encoding='utf-8',errors='replace',check=True)
    rows=json.loads(result.stdout) if result.stdout.strip() else []
    if isinstance(rows,dict):rows=[rows]
    busy=[]
    for row in rows:
        command=row.get('CommandLine') or ''
        if ROOT.name in command:continue
        if 'GameCam-VO-' in command and any(x in command for x in ['run_phase.py','run_native.py','run_arm.py','run_schedule.py','infer_','cache_','gpu_']):
            busy.append(dict(pid=row['ProcessId'],executable='python.exe',task='other local research process'))
    result=subprocess.run(['wsl.exe','-d','Ubuntu','-u','lsuser','--','/bin/ps','-eo','pid,comm,args'],capture_output=True,text=True,encoding='utf-8',errors='replace',check=True)
    for line in result.stdout.splitlines()[1:]:
        columns=line.split(None,2)
        if len(columns)==3 and columns[1].startswith('python') and ROOT.name not in columns[2]:
            busy.append(dict(pid=int(columns[0]),executable=columns[1],task='other local WSL Python process'))
    result=subprocess.run(['nvidia-smi','--query-gpu=memory.free,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True)
    free,util=[float(v.strip()) for v in result.stdout.strip().split(',')]
    return dict(other_jobs=busy,free_MiB=free,gpu_utilization_percent=util,ready=not busy and free>=5.7*1024 and util<10)


def wait():
    good=0;last=None
    while True:
        state=snapshot()
        good=good+1 if state['ready'] else 0
        state['consecutive_idle_checks']=good
        state['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        write(ROOT/'results/LOCAL_GPU_QUEUE.json',state)
        marker=(bool(state['other_jobs']),state['ready'])
        if marker!=last:
            print('LOCAL_GPU_QUEUE',json.dumps(state),flush=True)
            last=marker
        if good>=2:return state
        time.sleep(15)


if __name__=='__main__':wait()
