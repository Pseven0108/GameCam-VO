"""Check matched GammaBudget/Confluence frontends before interpreting the Final BA contrast."""
import csv
import json
from pathlib import Path

from control import HERE, write
from protocol import BUDGET, CONFLUENCE, SEQUENCES


def read_rows(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line]
    for row in rows:
        row.pop('wall_time',None)
        row.pop('arm',None)
        row.pop('seconds',None)
        row.pop('extra_flip_seconds',None)
    return rows


def main():
    matrix=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
    by={(row['sequence'],row['arm']):Path(row['directory']) for row in matrix['runs']}
    rows=[]
    for sequence in SEQUENCES:
        a,b=(by[sequence,arm] for arm in (BUDGET,CONFLUENCE))
        depths=[read_rows(d/'telemetry/DEPTH_PREDICTIONS.jsonl') for d in (a,b)]
        calls=[read_rows(d/'telemetry/ONLINE_BA_CALLS.jsonl') for d in (a,b)]
        seals=[json.loads((d/'SEALED_SHA256.json').read_text(encoding='utf-8')) for d in (a,b)]
        origins={key:seals[0]['telemetry/'+key+'.npz']['sha256']==seals[1]['telemetry/'+key+'.npz']['sha256']
                 for key in ('pre_final_ba_state','causal_emissions','causal_updates','PRIOR_STRENGTHS')}
        rows.append(dict(sequence=sequence,depth_predictions_match=depths[0]==depths[1],
                         online_kernel_receipts_match=calls[0]==calls[1],
                         depth_predictions_budget=len(depths[0]),depth_predictions_confluence=len(depths[1]),
                         **{key+'_sha256_identical':value for key,value in origins.items()}))
    out=HERE/'scoring'
    with (out/'ONLINE_TWIN_AUDIT.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(out/'ONLINE_TWIN_AUDIT.json',dict(sequences=len(rows),
        same_pre_final_states=sum(row['pre_final_ba_state_sha256_identical'] for row in rows),
        same_online_kernel_logs=sum(row['online_kernel_receipts_match'] for row in rows),
        same_immutable_online_poses=sum(row['causal_emissions_sha256_identical'] for row in rows),
        purpose='Distinguish observed online variation from Final BA on matched seed 43'))
    return rows


if __name__=='__main__':
    main()
