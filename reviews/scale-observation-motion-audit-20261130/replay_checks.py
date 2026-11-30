"""Recompute every frozen scalar action from public sufficient statistics."""
import csv
import numpy as np
from common import ROOT, read, write


def main():
    if (ROOT/'results/SCALAR_REPLAY_CHECKS.json').exists():
        raise RuntimeError('Replay checks already sealed')
    with (ROOT/'results/CASES.csv').open(encoding='utf-8-sig') as handle:
        cases = {r['case_id']:r for r in csv.DictReader(handle)}
    with (ROOT/'results/POLICY_ACTIONS.csv').open(encoding='utf-8-sig') as handle:
        actions = list(csv.DictReader(handle))
    maximum = 0.
    seen = set()
    for row in actions:
        a,b,c,s = [float(row[key]) for key in ['a','b','c','scale']]
        error = max(0.,a*s*s-2*b*s+c)
        maximum = max(maximum,abs(error-float(row['corrected_error2'])))
        assert abs(error-float(row['corrected_error2'])) <= 1e-9*max(1.,error)
        key = (row['case_id'],row['policy'])
        assert key not in seen
        seen.add(key)
        assert .8-1e-9 <= s <= 1.25+1e-9
        diagnostic = 'DIAGNOSTIC' in row['policy']
        assert (row['uses_GT_in_proposal']=='True') == diagnostic
        if 'INITIAL_ORACLE' in row['policy']:
            assert row['calibration_holdout']=='True'
    for row in cases.values():
        now,last,a,b = [int(row[key]) for key in ['observation_input','latest_observed_timestamp','source_timestamp','target_timestamp']]
        assert a < b and last < now
        if row['cohort']=='LATEST_SETTLED':
            assert b == last
        else:
            assert b == now and a == last
    write(ROOT/'results/SCALAR_REPLAY_CHECKS.json',dict(status='PASS',cases=len(cases),actions=len(actions),
        duplicate_case_policy_rows=0,maximum_scalar_cost_replay_error=maximum,
        GT_diagnostic_policy_labels_checked=True,calibration_holdout_checked=True,
        proposal_timestamp_boundaries_checked=True,GPU_used=False))
    print('SCALAR_REPLAY_PASS',len(actions),'actions')


if __name__ == '__main__':
    main()
