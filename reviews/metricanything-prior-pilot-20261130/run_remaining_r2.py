"""Complete the seven uncompleted conditions using unchanged frozen settings."""
import datetime
import subprocess
import time
from common import ROOT, plan, read, write, sha, verify_lock
from run_wsl import command


def main():
    if (ROOT/'R2_START.json').exists():
        raise RuntimeError('Preserve one-shot R2 execution')
    p = plan(); verify_lock()
    if read(ROOT/'results/CPU_TESTS.json')['status'] != 'PASS':
        raise RuntimeError('CPU preflight missing')
    registry = read(ROOT/'CACHE_REGISTRY.json')
    for w in p['windows']:
        assert registry[w['window']]['arm'] == 'MA' and registry[w['window']]['status'] == 'COMPLETE_64'
    lock = dict(protocol_sha256=sha(ROOT/'PROTOCOL.json'),
        files=[dict(path=f.name, sha256=sha(f)) for f in sorted(ROOT.glob('*.py'))])
    write(ROOT/'EXECUTION_CODE_LOCK.json', lock)

    def verify():
        assert sha(ROOT/'PROTOCOL.json') == lock['protocol_sha256']
        for row in lock['files']:
            if sha(ROOT/row['path']) != row['sha256']:
                raise RuntimeError('Frozen R2 execution source drift')

    write(ROOT/'R2_START.json', dict(status='STARTED', utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        engineering_fix='flat MA registry receipt lookup only', scientific_parameters_unchanged=True, remote_connections=0))
    outcomes = []
    for row in p['schedule'][1:]:
        verify(); name = row['window']+'__'+row['arm']; started = time.perf_counter()
        print('START', name, flush=True)
        with (ROOT/'logs'/(name+'.log')).open('x', encoding='utf-8') as handle:
            status = subprocess.call(command('run_native.py', ['--window', row['window'], '--arm', row['arm']]),
                stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)
        outcome = dict(task=name, exit_code=status, seconds=time.perf_counter()-started); outcomes.append(outcome)
        write(ROOT/'R2_OUTCOMES.json', outcomes); print('FINISHED', outcome, flush=True)
        if status:
            write(ROOT/'SCHEDULE_STOPPED.json', dict(status='STOPPED_FIRST_ERROR_R2', outcomes=outcomes,
                failed_condition=row, scientific_parameters_unchanged=True))
            raise SystemExit(status)
    write(ROOT/'SCHEDULE_COMPLETE.json', dict(status='COMPLETE', tracking_conditions=8,
        reused_complete_tracking_conditions=1, newly_completed_tracking_conditions=7,
        pretracking_engineering_failures_preserved=1, scientific_parameters_unchanged=True,
        outcomes=outcomes, remote_connections=0))


if __name__ == '__main__':
    main()
