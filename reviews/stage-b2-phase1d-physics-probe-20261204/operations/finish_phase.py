"""Summarize call records without treating telemetry boundary events as BA calls."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path.cwd()))
from report_phase import (HERE,OUT,CANDIDATE,BATCH,algorithm,audit,csvwrite,jsonl,read,sha)

def main():
    complete=read(HERE/'MATRIX_COMPLETE.json')
    scoring=read(OUT/'SCORING_COMPLETE.json')
    history=read(OUT/'HISTORICAL_METRIC_REPRODUCTION_CHECK.json')
    assert scoring['seal_sha256']==complete['seal_sha256']==sha(HERE/'PRE_GT_SEAL.json')
    assert history['status']=='PASS' and history['max_abs_difference']==0.
    metadata={s['sequence']:s for s in read(HERE/'INPUTS_FROZEN.json')['sequences']}
    passed, _, diagnostics=audit(complete,metadata)
    diagnostics_by_case={(d['sequence'],d['seed']):d for d in diagnostics}
    for run in complete['runs']:
        if run['arm']!=CANDIDATE:
            continue
        diag=diagnostics_by_case[run['sequence'],run['seed']]
        telemetry=Path(run['directory'])/'telemetry'
        calls=jsonl(telemetry/'ONLINE_BA_CALLS.jsonl')
        gamma=np.array([r['gamma_depth_effective'] for r in calls])
        strength=np.array([r['mean_strength_valid'] for r in calls])
        final_calls=jsonl(telemetry/'BA_CALLS.jsonl')
        anchored=[r['gamma_depth_effective'] for r in final_calls if 'call' in r and r['metric_depth_reg']]
        assert len(anchored)==7 and all(x==diag['gamma_depth_pass1'] for x in anchored)
        assert np.all(gamma<=algorithm.GAMMA_ABSOLUTE_CAP)
        diag.update(online_calls=len(calls), online_gamma_min=float(gamma.min()),
            online_gamma_mean=float(gamma.mean()), online_gamma_max=float(gamma.max()),
            online_mean_strength=float(strength.mean()),
            online_call_mean_gamma_x_strength=float((gamma*strength).mean()),
            final_pass1_gamma_x_strength=diag['gamma_depth_pass1']*diag['strength_mean'],
            final_pass1_gamma_depth_effective=anchored[0],
            configured_gamma_cap=algorithm.GAMMA_ABSOLUTE_CAP)
    csvwrite(OUT/'ROUTE2_DIAGNOSTICS.csv',diagnostics)
    assert passed
    print('PHYSICS_ENGINEERING_AUDIT_PASS',BATCH,flush=True)


if __name__=='__main__':
    main()
