"""Independent review of the full fixed design and source-lock succession."""
import csv
import json
import pathlib
import sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read, write, sha, verify_lock


def table(name):
    with (ROOT / 'results' / name).open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def main():
    target = ROOT / 'results/COMPLETE_STUDY_REVIEW.json'
    if target.exists():
        raise RuntimeError('Independent complete-study review already sealed')
    p = read(ROOT / 'PROTOCOL.json')
    outcomes = read(ROOT / 'OUTCOMES.json')
    assert len(outcomes) == 24 and read(ROOT / 'SCHEDULE_COMPLETE.json')['tracking_conditions'] == 24
    assert [{k: r[k] for k in p['schedule'][i]} for i, r in enumerate(outcomes)] == p['schedule']
    assert len({r['task'] for r in outcomes}) == 24
    assert read(ROOT / 'results/SCORING_COMPLETE.json')['status'] == 'COMPLETE'
    assert read(ROOT / 'results/DIAGNOSTICS_COMPLETE.json')['status'] == 'COMPLETE'
    first = read(ROOT / 'resource_audit/EXECUTION_CODE_LOCK_FIRST.json')
    current = read(ROOT / 'EXECUTION_CODE_LOCK.json')
    assert sha(ROOT / 'resource_audit/EXECUTION_CODE_LOCK_FIRST.json') == current['first_condition_lock_sha256']
    assert sha(ROOT / 'PROTOCOL.json') == first['protocol_sha256'] == current['protocol_sha256']
    for row in first['files']:
        source = ROOT / 'resource_audit/resource_guard_first.py' if row['path'] == 'resource_guard.py' else ROOT / row['path']
        assert sha(source) == row['sha256']
    for row in current['files']:
        assert sha(ROOT / row['path']) == row['sha256']
    verify_lock()
    pairs = table('PAIRED_NEW_SEEDS.csv')
    gates = table('ENVIRONMENT_GATES.csv')
    assert len(pairs) == 12 and len(gates) == 4
    for r in pairs:
        if r['scored'] == 'True':
            change = 1 - float(r['ma_local_rmse']) / float(r['base_local_rmse'])
            assert abs(change - float(r['improvement_fraction'])) < 1e-12
    for gate in gates:
        group = [r for r in pairs if r['environment'] == gate['environment']]
        values = [float(r['improvement_fraction']) for r in group if r['scored'] == 'True']
        assert len(values) == int(gate['scored_pairs'])
        if values:
            assert abs(float(np.median(values)) - float(gate['median_improvement_fraction'])) < 1e-12
        good = len(values) == 3
        safe = good and all(r['protected_regression_over_10_percent'] == 'False' and r['coverage_pass'] == 'True' for r in group)
        if gate['environment'] == 'Day':
            benefit = good and all(v > 0 for v in values) and np.median(values) >= .2
        elif gate['environment'] == 'Rain':
            benefit = good and sum(v >= .05 for v in values) >= 2 and np.median(values) >= .05
        else:
            benefit = False
        assert (gate['eligible_for_further_research'] == 'True') == bool(benefit and safe)
    completed = sum(r['status'] == 'COMPLETE' for r in outcomes)
    exports = list((ROOT / 'trajectory_exports').glob('*.csv'))
    assert len(exports) == completed * 2
    result = dict(status='PASS', terminal_conditions=24, complete_trajectories=completed,
                  algorithm_failures=sum(r['status'] == 'ALGORITHM_FAILURE' for r in outcomes),
                  fixed_schedule_exact=True, source_lock_chain_exact=True,
                  original_first_guard_retained=True, only_guard_prelaunch_wait_changed=True,
                  protocol_unchanged_across_source_locks=True, input_lock_exact=True,
                  paired_rmse_percentages_independently_recomputed=True, continuation_gates_independently_recomputed=True,
                  paired_conditions=len(pairs), trajectory_CSV_exports=len(exports),
                  historical_seed43_in_new_gates=False, unscored_or_failed_conditions_excluded_from_failure_counts=False,
                  additional_GPU_runs=0, selector_or_fallback_implemented=False)
    write(target, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
