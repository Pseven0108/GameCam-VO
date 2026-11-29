"""Gracefully pause only the local read-only comparison follower for handover."""
from pathlib import Path
import json,time

BASE=Path(__file__).resolve().parent
marker=BASE.parent/'TASK011E_TENSORBOARD_MULTI_METHOD_20261128/STOP_LOCAL_COMPARISON'
if __name__=='__main__':
    if not marker.exists():
        with marker.open('x',encoding='utf-8') as f:f.write('R11 local display source handover; do not signal research processes.\n')
    (BASE/'DISPLAY_HANDOVER_REQUEST.json').write_text(json.dumps(dict(
        when_unix=time.time(),local_comparison_stop_marker=str(marker),
        experiment_signalled=False,remote_mutations=0),indent=2),encoding='utf-8')
    print('Local comparison follower will stop naturally; research execution unaffected.')
