"""Pre-GPU check of a fixed candidate using existing Stage 1 observations only."""
import csv
import json
from pathlib import Path
import numpy as np
from gate_math import from_rows

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'STAGE1_RULER_CONFLICT_BENCH_20261201'


def summary(values):
    a=np.asarray(values,float)
    return dict(events=len(a),alpha_median=float(np.median(a)) if len(a) else None,
                alpha_p10=float(np.quantile(a,.1)) if len(a) else None,
                fraction_alpha_ge_090=float(np.mean(a>=.90)) if len(a) else None,
                fraction_alpha_le_050=float(np.mean(a<=.50)) if len(a) else None)


def main():
    manifest=json.loads((OLD/'INPUTS_FROZEN.json').read_text())
    frame_rows=list(csv.DictReader((OLD/'results/CONFLICT_KEYFRAMES.csv').open(encoding='utf-8-sig',newline='')))
    summaries=[];events=[]
    for m in manifest['maps']:
        rows=[r for r in frame_rows if r['map_id']==m['id']]
        out=[]
        for i in range(len(rows)):
            rr=[dict(admitted=r['admitted']=='True',log_scale=float(r['m3d_vo_median']) if r['m3d_vo_median'] else None,log_mad=float(r['m3d_vo_mad']) if r['m3d_vo_mad'] else None) for r in rows[max(0,i-11):i+1]]
            g=from_rows(rr);out.append(g['alpha']);events.append(dict(map_id=m['id'],source='M3D_FINAL_MAP_ROLLING_DIAGNOSTIC',timestamp=int(rows[i]['timestamp']),**g))
        summaries.append(dict(map_id=m['id'],source='M3D_FINAL_MAP_ROLLING_DIAGNOSTIC',**summary(out)))
        p=OLD/'observations'/m['id']/'da3_CAUSAL_EVENTS.json'
        if p.exists():
            out=[]
            for ev in json.loads(p.read_text()):
                g=from_rows(ev['per_keyframe']);out.append(g['alpha']);events.append(dict(map_id=m['id'],source='DA3_CAUSAL_ON_HISTORICAL_STATE',timestamp=ev['input_timestamp'],**g))
            summaries.append(dict(map_id=m['id'],source='DA3_CAUSAL_ON_HISTORICAL_STATE',**summary(out)))
    report=dict(GT_read=False,new_GPU_runs=0,formula='0.05+0.95/(1+(relu(j-.03)/.03*relu(w-.06)/.06)^2)',
                note='Historical D0/D1 states are not DA3-in-BA states; this is a precheck, not deployed-gate evidence.',summaries=summaries)
    (HERE/'STAGE1_GATE_PRECHECK.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    (HERE/'STAGE1_GATE_EVENTS.json').write_text(json.dumps(events,allow_nan=False),encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
