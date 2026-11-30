"""Compact read-only progress, with no GT, model or remote interface."""
from dinov3_utils import *
rows=read(ROOT/'RUN_OUTCOMES.json') if (ROOT/'RUN_OUTCOMES.json').exists() else []
state=dict(completed=sum(r['exit_code']==0 for r in rows),attempted=len(rows),planned=36,queue_closed=(ROOT/'SCHEDULE_COMPLETE.json').exists())
if (ROOT/'EXPERIMENT_STOPPED.json').exists():state['stopped']=read(ROOT/'EXPERIMENT_STOPPED.json')
active=[]
for folder in sorted((ROOT/'candidate/outputs').glob('*')):
    if folder.is_dir() and (folder/'ATTEMPT.json').exists() and not (folder/'COMPLETE.json').exists():
        r=dict(name=folder.name)
        if (folder/'PROGRESS.json').exists():r['progress']=read(folder/'PROGRESS.json')
        if (folder/'FAILURE.json').exists():r['failure']=read(folder/'FAILURE.json')
        active.append(r)
state['active']=active
if rows:state['last_finished']=rows[-1]
if (ROOT/'results/SEED43_ENGINEERING_GATE.json').exists():state['engineering_gate']=read(ROOT/'results/SEED43_ENGINEERING_GATE.json')['status']
print(json.dumps(state,ensure_ascii=False,indent=2))
