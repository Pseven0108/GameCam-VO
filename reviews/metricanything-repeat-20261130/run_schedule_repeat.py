"""Run the approved schedule with a first-condition resource checkpoint."""
import argparse
import datetime
import time
from common import ROOT, plan, read, write, sha, verify_lock
from run_wsl import command
from resource_guard import guarded_call


def check_source(lock):
    if sha(ROOT / 'PROTOCOL.json') != lock['protocol_sha256']:
        raise RuntimeError('Protocol drift')
    for item in lock['files']:
        if sha(ROOT / item['path']) != item['sha256']:
            raise RuntimeError('Execution source drift: ' + item['path'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--continue-after-first', action='store_true')
    args = parser.parse_args()
    p = plan()
    verify_lock()
    if args.continue_after_first:
        if not (ROOT / 'FIRST_RESOURCE_REVIEW_PASS.json').exists() or (ROOT / 'CONTINUATION_START.json').exists():
            raise RuntimeError('Exactly one reviewed continuation is permitted')
        if (ROOT / 'SCHEDULE_STOPPED.json').exists():
            raise RuntimeError('Stopped attempts cannot be retried')
        outcomes = read(ROOT / 'OUTCOMES.json')
        if len(outcomes) != 1 or outcomes[0]['status'] != 'COMPLETE':
            raise RuntimeError('First full trajectory must complete before continuation')
        lock = read(ROOT / 'EXECUTION_CODE_LOCK.json')
        check_source(lock)
        write(ROOT / 'CONTINUATION_START.json', dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              first_resource_review_sha256=sha(ROOT / 'FIRST_RESOURCE_REVIEW_PASS.json'), remaining_conditions=23))
    else:
        if (ROOT / 'START.json').exists():
            raise RuntimeError('One-shot first condition already started')
        for name in ['CPU_TESTS.json', 'PRIOR_AUDIT_COMPLETE.json', 'RESOURCE_GUARD_TEST.json']:
            if read(ROOT / 'results' / name)['status'] != 'PASS':
                raise RuntimeError('CPU/input/resource preflight not passed')
        lock = dict(protocol_sha256=sha(ROOT / 'PROTOCOL.json'),
                    files=[dict(path=f.name, sha256=sha(f)) for f in sorted(ROOT.glob('*.py'))])
        write(ROOT / 'EXECUTION_CODE_LOCK.json', lock)
        write(ROOT / 'START.json', dict(status='STARTED', utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              scientific_conditions=24, seeds=p['seeds'], GT_read=False, remote_connections=0,
              first_full_condition_resource_checkpoint=True))
        outcomes = []
    for condition in p['schedule'][len(outcomes):]:
        check_source(lock)
        name = condition['window'] + '__' + condition['arm'] + '_seed' + str(condition['seed']) + '_001'
        out = ROOT / 'outputs' / name
        print('START', len(outcomes) + 1, '/24', name, flush=True)
        started = time.perf_counter()
        with (ROOT / 'logs' / (name + '.log')).open('x', encoding='utf-8') as handle:
            status = guarded_call(command('worker_memory_monitor.py', ['--window', condition['window'], '--arm',
                                  condition['arm'], '--seed', str(condition['seed'])]), handle, out)
        if status == 0 and not (out / 'COMPLETE.json').exists():
            status = 97
        if status:
            text = (ROOT / 'logs' / (name + '.log')).read_text(encoding='utf-8', errors='replace')
            algorithm = (out / 'ALGORITHM_FAILURE.json').exists() or 'Native BA nonfinite state' in text
            terminal = 'ALGORITHM_FAILURE' if algorithm else 'ENGINEERING_FAILURE'
            write(out / 'TERMINAL.json', dict(status=terminal, condition=condition, exit_code=status))
        else:
            terminal = 'COMPLETE'
            write(out / 'TERMINAL.json', dict(status=terminal, condition=condition,
                  trajectory_sha256=read(out / 'COMPLETE.json')['trajectory_sha256']))
        row = dict(**condition, task=name, exit_code=status, status=terminal, seconds=time.perf_counter() - started)
        outcomes.append(row)
        write(ROOT / 'OUTCOMES.json', outcomes)
        print('FINISHED', row, flush=True)
        if terminal == 'ENGINEERING_FAILURE':
            write(ROOT / 'SCHEDULE_STOPPED.json', dict(status='STOPPED_FIRST_ENGINEERING_ERROR', outcomes=outcomes,
                                                      unstarted=p['schedule'][len(outcomes):]))
            raise SystemExit(status)
        if len(outcomes) == 1 and not args.continue_after_first:
            write(ROOT / 'FIRST_CONDITION_CHECKPOINT.json', dict(status='AWAITING_CPU_RESOURCE_REVIEW',
                  first_condition=row, GT_read=False, remaining_conditions=23))
            print('FIRST_CONDITION_CHECKPOINT', flush=True)
            return
    write(ROOT / 'SCHEDULE_COMPLETE.json', dict(status='COMPLETE_ALL_TERMINALS', tracking_conditions=24,
          completed=sum(r['status'] == 'COMPLETE' for r in outcomes),
          algorithm_failures=sum(r['status'] == 'ALGORITHM_FAILURE' for r in outcomes),
          outcomes=outcomes, GT_read=False, remote_connections=0))
    print('SCHEDULE_COMPLETE', len(outcomes), flush=True)


if __name__ == '__main__':
    main()
