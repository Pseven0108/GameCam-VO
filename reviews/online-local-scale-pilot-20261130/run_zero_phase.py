"""Four preregistered identifiability controls after the original schedule."""
import subprocess
import time
from common import ROOT, plan, read, sha, verify_lock, write
from run_wsl import command


def main():
    if not (ROOT / 'COMPARISON_COMPLETE.json').exists():
        raise RuntimeError('Wait for original schedule; never overlap GPU jobs')
    if (ROOT / 'ZERO_CONTROL_START.json').exists():
        raise RuntimeError('One-shot control phase already started')
    verify_lock()
    code = read(ROOT / 'EXECUTION_CODE_LOCK.json')
    if any(sha(ROOT / row['path']) != row['sha256'] for row in code['files']):
        raise RuntimeError('Original execution code changed')
    additions = ['run_zero_control.py', 'zero_controller.py', 'run_zero_phase.py', 'ZERO_CONTROL_ADDENDUM.json']
    frozen = [dict(path=filename, sha256=sha(ROOT / filename)) for filename in additions]
    write(ROOT / 'ZERO_CONTROL_START.json', dict(status='STARTED', code=frozen, runs=4, remote_connections=0))
    outcomes = []
    for window in plan()['windows']:
        if any(sha(ROOT / row['path']) != row['sha256'] for row in frozen):
            raise RuntimeError('Control source changed')
        arm = 'MAP_SHAPE_ZERO'
        name = window['window']
        print('START_ZERO', name, flush=True)
        started = time.perf_counter()
        with (ROOT / 'logs' / (name + '__' + arm + '.log')).open('x', encoding='utf-8') as handle:
            result = subprocess.call(command('run_zero_control.py', ['--window', name, '--arm', arm]),
                                     stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)
        row = dict(window=name, arm=arm, exit_code=result, seconds=time.perf_counter() - started)
        outcomes.append(row)
        write(ROOT / 'ZERO_CONTROL_OUTCOMES.json', outcomes)
        print('FINISHED_ZERO', row, flush=True)
        if result:
            write(ROOT / 'ZERO_CONTROL_STOPPED.json', dict(status='STOPPED_FIRST_ERROR', outcomes=outcomes))
            raise SystemExit(result)
    write(ROOT / 'ZERO_CONTROL_COMPLETE.json', dict(status='COMPLETE', outcomes=outcomes))


if __name__ == '__main__':
    main()

