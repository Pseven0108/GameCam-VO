"""Inspect only local resource ownership; never stop other jobs."""
import datetime,json,subprocess,time
from dsine_utils import ROOT,write
def snapshot():
    ps="Get-CimInstance Win32_Process -Filter \"Name = 'python.exe'\" | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    r=subprocess.run(['powershell.exe','-NoProfile','-Command',ps],capture_output=True,text=True,encoding='utf-8',errors='replace',check=True)
    rows=json.loads(r.stdout) if r.stdout.strip() else []
    if isinstance(rows,dict):rows=[rows]
    busy=[]
    for row in rows:
        cmd=row.get('CommandLine') or ''
        if ROOT.name not in cmd and 'GameCam-VO-' in cmd and any(x in cmd for x in ['run_phase.py','run_native.py','run_arm.py','run_schedule.py','infer_','cache_','gpu_']):
            busy.append(dict(pid=row['ProcessId'],task='Other local Windows research'))
    r=subprocess.run(['wsl.exe','-d','Ubuntu','-u','lsuser','--','/bin/ps','-eo','pid,comm,args'],capture_output=True,text=True,check=True)
    for line in r.stdout.splitlines()[1:]:
        c=line.split(None,2)
        if len(c)==3 and c[1].startswith('python') and ROOT.name not in c[2]:busy.append(dict(pid=int(c[0]),task='Other local WSL Python'))
    r=subprocess.run(['nvidia-smi','--query-gpu=memory.free,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True)
    free,util=[float(v.strip()) for v in r.stdout.strip().split(',')]
    return dict(other_jobs=busy,free_MiB=free,gpu_utilization_percent=util,ready=not busy and free>=5.7*1024 and util<=30,
        minimum_free_MiB=5.7*1024,maximum_utilization_percent=30,remote_connections=0)
def wait():
    good=0
    while True:
        state=snapshot();good=good+1 if state['ready'] else 0
        state.update(consecutive_ready=good,utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        write(ROOT/'results/LOCAL_GPU_QUEUE.json',state)
        if good>=2:return state
        print('WAIT_LOCAL_GPU',state['free_MiB'],state['gpu_utilization_percent'],len(state['other_jobs']),flush=True)
        time.sleep(5)
