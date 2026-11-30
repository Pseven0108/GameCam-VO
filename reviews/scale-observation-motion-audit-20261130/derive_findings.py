"""Describe amplitude error and diagnostic calibration saturation."""
import csv
import json
import numpy as np
from common import ROOT, read, write, table


def main():
    if (ROOT/'results/FINDINGS.json').exists():
        raise RuntimeError('Findings already written')
    with (ROOT/'results/CASES.csv').open(encoding='utf-8-sig') as handle:
        cases = {r['case_id']:r for r in csv.DictReader(handle)}
    with (ROOT/'results/POLICY_ACTIONS.csv').open(encoding='utf-8-sig') as handle:
        actions = list(csv.DictReader(handle))
    sensitivity, diagnostics = [], []
    for environment in ['Day','Night','Rain','Snow']:
        for policy in ['UNI_SHARED','UNI_TEMP_SOURCE','METRIC_SHARED']:
            rows = [r for r in actions if r['environment']==environment and r['cohort']=='NEXT_RETAINED_OUTPUT' and r['policy']==policy]
            before = np.asarray([float(r['base_error2']) for r in rows])
            for eta in read(ROOT/'AMPLITUDE_SENSITIVITY_ADDENDUM.json')['eta_grid']:
                ss = np.exp(eta*np.log([float(r['scale']) for r in rows]))
                values = np.asarray([float(r['a'])*s*s-2*float(r['b'])*s+float(r['c']) for r,s in zip(rows,ss)])
                values = np.maximum(values,0)
                sensitivity.append(dict(environment=environment,policy=policy,eta=eta,samples=len(rows),
                    before_rmse=float(np.sqrt(before.mean())),after_rmse=float(np.sqrt(values.mean())),
                    rmse_change_percent=float(100*(np.sqrt(values.mean()/before.mean())-1)),
                    benefit_fraction=float(np.mean(values<before-1e-12*np.maximum(1.,before)))))
        rows = [r for r in actions if r['environment']==environment and r['cohort']=='NEXT_RETAINED_OUTPUT' and r['policy']=='UNI_SHARED']
        diagnostic = [r for r in actions if r['environment']==environment and r['cohort']=='NEXT_RETAINED_OUTPUT' and r['policy']=='UNI_INITIAL_ORACLE_BIAS_DIAGNOSTIC']
        informative = [r for r in rows if r['gradient_direction_correct']!='']
        correct = [r for r in informative if r['gradient_direction_correct']=='True']
        overstepped = [r for r in correct if r['worsens']=='True']
        vopt = [float(cases[r['case_id']]['vector_optimum']) for r in rows]
        diagnostics.append(dict(environment=environment,samples=len(rows),direction_samples=len(informative),
            correct_gradient_samples=len(correct),correct_gradient_but_harmful_full_step=len(overstepped),
            beneficial_samples=sum(r['improves']=='True' for r in rows),
            harmful_samples=sum(r['worsens']=='True' for r in rows),
            median_proposed_scale=float(np.median([float(r['scale']) for r in rows])),
            median_vector_optimum=float(np.median(vopt)),
            vector_optimum_IQR=float(np.percentile(vopt,75)-np.percentile(vopt,25)),
            initial_bias_diagnostic_holdout=len(diagnostic),
            calibrated_diagnostic_at_bound_fraction=float(np.mean([min(abs(float(r['scale'])-.8),abs(float(r['scale'])-1.25))<1e-7 for r in diagnostic])) if diagnostic else None))
    table(ROOT/'results/AMPLITUDE_SENSITIVITY.csv',sensitivity)
    table(ROOT/'results/DIRECTION_VS_AMPLITUDE.csv',diagnostics)
    write(ROOT/'results/FINDINGS.json',dict(status='COMPLETE',primary='NEXT_RETAINED_OUTPUT frozen-vector proxy',
        diagnostics=diagnostics,operational_method_changed=False,selected_eta=None,new_GPU_or_SLAM_runs=0))
    print(json.dumps(diagnostics,indent=2))


if __name__ == '__main__':
    main()
