"""Compact local-only progress snapshot; never reads GT or trajectory scores."""
from dcs_utils import *
import sys
outcomes=read(ROOT/'RUN_OUTCOMES.json') if (ROOT/'RUN_OUTCOMES.json').exists() else []
active=[]
for folder in (ROOT/'candidate/outputs').iterdir():
    if not folder.is_dir() or (folder/'COMPLETE.json').exists():continue
    row=dict(run=folder.name)
    for f in ['PROGRESS.json','FAILURE.json']:
        if (folder/f).exists():row[f]=read(folder/f)
    active.append(row)
state=dict(completed=sum(r['exit_code']==0 for r in outcomes),attempted=len(outcomes),active=active,
    native_admission=(ROOT/'results/NATIVE_PREFLIGHT.json').exists(),remote_connections=0)
for f in ['SEED43_ENGINEERING_GATE.json','LOCAL_GPU_QUEUE.json']:
    if (ROOT/'results'/f).exists():state[f]=read(ROOT/'results'/f)
for f in ['SCHEDULE_COMPLETE.json','SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json','POST_CPU_COMPLETE.json','POST_CPU_STOPPED.json']:
    if (ROOT/f).exists():state[f]=read(ROOT/f) if 'STOPPED' in f else True
if '--brief' in sys.argv:
    state={k:v for k,v in state.items() if k!='LOCAL_GPU_QUEUE.json'}
    if 'SEED43_ENGINEERING_GATE.json' in state:state['SEED43_ENGINEERING_GATE.json']=state['SEED43_ENGINEERING_GATE.json']['status']
    state['local_resource_ready']=read(ROOT/'results/LOCAL_GPU_QUEUE.json')['ready'] if (ROOT/'results/LOCAL_GPU_QUEUE.json').exists() else False
    print(json.dumps(state,ensure_ascii=False),flush=True)
else:print(json.dumps(state,ensure_ascii=False,indent=2),flush=True)
