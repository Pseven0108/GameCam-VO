"""Preserve the first source lock and seal the launch-wait-only engineering edit."""
import datetime
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read, write, sha


def main():
    if (ROOT / 'RESOURCE_WAIT_REVISION.json').exists() or (ROOT / 'CONTINUATION_START.json').exists():
        raise RuntimeError('Continuation already sealed or launched')
    original = read(ROOT / 'resource_audit/EXECUTION_CODE_LOCK_FIRST.json')
    assert original == read(ROOT / 'EXECUTION_CODE_LOCK.json')
    assert sha(ROOT / 'PROTOCOL.json') == original['protocol_sha256']
    differences = [r['path'] for r in original['files'] if sha(ROOT / r['path']) != r['sha256']]
    assert differences == ['resource_guard.py']
    previous_guard = next(r['sha256'] for r in original['files'] if r['path'] == 'resource_guard.py')
    assert sha(ROOT / 'resource_audit/resource_guard_first.py') == previous_guard
    assert read(ROOT / 'results/RESOURCE_GUARD_TEST.json')['status'] == 'PASS'
    outcomes = read(ROOT / 'OUTCOMES.json')
    assert len(outcomes) == 1 and outcomes[0]['status'] == 'COMPLETE'
    continuation = dict(protocol_sha256=original['protocol_sha256'],
                        files=[dict(path=f.name, sha256=sha(f)) for f in sorted(ROOT.glob('*.py'))],
                        first_condition_lock='resource_audit/EXECUTION_CODE_LOCK_FIRST.json',
                        first_condition_lock_sha256=sha(ROOT / 'resource_audit/EXECUTION_CODE_LOCK_FIRST.json'),
                        applies_to_condition_indices=list(range(1, 24)),
                        engineering_only_difference=['resource_guard.py'])
    write(ROOT / 'EXECUTION_CODE_LOCK.json', continuation)
    write(ROOT / 'RESOURCE_WAIT_REVISION.json', dict(status='SEALED_BEFORE_REMAINING_CONDITIONS',
          created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
          first_condition_lock_sha256=continuation['first_condition_lock_sha256'],
          continuation_lock_sha256=sha(ROOT / 'EXECUTION_CODE_LOCK.json'),
          differences=differences, change='Wait up to 60 seconds for resources before any new worker is launched; launch thresholds unchanged.',
          first_condition_results_preserved=True, scientific_source_changed=False, protocol_changed=False,
          new_trajectory_attempts=0, GT_read=False, threshold_or_selector_fitting=False))
    print('CONTINUATION_ENGINEERING_LOCK_SEALED', differences, flush=True)


if __name__ == '__main__':
    main()
