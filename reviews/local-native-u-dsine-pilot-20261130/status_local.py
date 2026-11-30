"""Compact local-only status without metric/GT access."""
from dsine_utils import *
outcomes=read(ROOT/'RUN_OUTCOMES.json') if (ROOT/'RUN_OUTCOMES.json').exists() else []
active=[]
for f in (ROOT/'candidate/outputs').iterdir():
    if f.is_dir() and not (f/'COMPLETE.json').exists():
        active.append(dict(run=f.name,progress=read(f/'PROGRESS.json') if (f/'PROGRESS.json').exists() else None,
            failure=read(f/'FAILURE.json') if (f/'FAILURE.json').exists() else None))
state=dict(completed=sum(r['exit_code']==0 for r in outcomes),failed=sum(r['exit_code']!=0 for r in outcomes),active=active,
    queue_complete=(ROOT/'SCHEDULE_COMPLETE.json').exists(),queue_failed=(ROOT/'EXPERIMENT_STOPPED.json').exists(),
    offline_complete=(ROOT/'POST_CPU_COMPLETE.json').exists(),offline_failed=(ROOT/'POST_CPU_STOPPED.json').exists())
print(json.dumps(state,ensure_ascii=False,indent=2))
