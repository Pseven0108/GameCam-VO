"""Bounded sequential scheduling with immutable algorithm code and no retries."""
import argparse
import datetime
import subprocess
import time
from common import ROOT, plan, read, sha, verify_lock, write
from run_wsl import command


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=['baseline', 'comparison'], required=True)
    args = parser.parse_args()
    protocol = plan()
    marker = ROOT / (args.phase.upper() + '_START.json')
    if marker.exists():
        raise RuntimeError('One-shot phase already started; no retries')
    verify_lock()
    if read(ROOT / 'results/CPU_TESTS.json')['status'] != 'PASS':
        raise RuntimeError('Missing CPU validation')
    code_lock = ROOT / 'EXECUTION_CODE_LOCK.json'
    if not code_lock.exists():
        write(code_lock, dict(files=[dict(path=str(p.relative_to(ROOT)), sha256=sha(p))
              for p in sorted(ROOT.glob('*.py'))], protocol_sha256=sha(ROOT / 'PROTOCOL.json')))
    code = read(code_lock)
    if code['protocol_sha256'] != sha(ROOT / 'PROTOCOL.json'):
        raise RuntimeError('Protocol drift')
    if args.phase == 'comparison' and not read(ROOT / 'results/DIAGNOSIS_DECISION.json')['proceed']:
        raise RuntimeError('Time-varying scale gate did not pass')
    arms = ['BASE'] if args.phase == 'baseline' else ['UNIDEPTH', 'SHARED_SCALE', 'TEMPORAL_SCALE']
    schedule = [(window['window'], arm) for window in protocol['windows'] for arm in arms]
    write(marker, dict(status='STARTED', phase=args.phase, schedule=schedule,
                       utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), remote_connections=0))
    outcomes = []
    for window, arm in schedule:
        for item in code['files']:
            if sha(ROOT / item['path']) != item['sha256']:
                raise RuntimeError('Execution code changed: ' + item['path'])
        log = ROOT / 'logs' / f'{window}__{arm}.log'
        print('START', window, arm, flush=True)
        started = time.perf_counter()
        with log.open('x', encoding='utf-8') as handle:
            result = subprocess.call(command('run_native.py', ['--window', window, '--arm', arm]),
                                     stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)
        row = dict(window=window, arm=arm, exit_code=result,
                   seconds=time.perf_counter() - started, log=str(log.relative_to(ROOT)))
        outcomes.append(row)
        write(ROOT / (args.phase.upper() + '_OUTCOMES.json'), outcomes)
        print('FINISHED', row, flush=True)
        if result:
            write(ROOT / (args.phase.upper() + '_STOPPED.json'), dict(status='STOPPED_FIRST_ERROR', outcomes=outcomes))
            raise SystemExit(result)
    write(ROOT / (args.phase.upper() + '_COMPLETE.json'), dict(status='COMPLETE', outcomes=outcomes))


if __name__ == '__main__':
    main()

