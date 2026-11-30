"""One-shot execution: smoke + Day BASE, then four priors and seven tracks."""
import argparse
import datetime
import pathlib
import subprocess
import sys
import time
from common import ROOT, plan, read, write, sha, verify_lock
from run_wsl import command


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--phase', choices=['baseline', 'remaining'], required=True)
    phase = parser.parse_args().phase
    marker = ROOT/(phase.upper()+'_START.json')
    if marker.exists():
        raise RuntimeError('This one-shot phase already started')
    verify_lock(); p = plan()
    if read(ROOT/'results/CPU_TESTS.json')['status'] != 'PASS':
        raise RuntimeError('CPU preflight missing')
    code_lock = ROOT/'EXECUTION_CODE_LOCK.json'
    if not code_lock.exists():
        write(code_lock, dict(files=[dict(path=f.name, sha256=sha(f)) for f in sorted(ROOT.glob('*.py'))],
                              protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    locked = read(code_lock)

    def verify_code():
        if sha(ROOT/'PROTOCOL.json') != locked['protocol_sha256']:
            raise RuntimeError('Protocol drift')
        for row in locked['files']:
            if sha(ROOT/row['path']) != row['sha256']:
                raise RuntimeError('Execution source changed: '+row['path'])

    verify_code()
    write(marker, dict(status='STARTED', phase=phase, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), remote_connections=0))
    outcomes = []

    def execute(name, cmd):
        verify_code(); started = time.perf_counter(); print('START', name, flush=True)
        with (ROOT/'logs'/(name+'.log')).open('x', encoding='utf-8') as handle:
            result = subprocess.call(cmd, stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)
        row = dict(task=name, exit_code=result, seconds=time.perf_counter()-started); outcomes.append(row)
        write(ROOT/(phase.upper()+'_OUTCOMES.json'), outcomes); print('FINISHED', row, flush=True)
        if result:
            attempted = {r['task'] for r in outcomes}
            unstarted = [r for r in p['schedule'] if r['window']+'__'+r['arm'] not in attempted
                         and not (ROOT/'outputs'/(r['window']+'__'+r['arm']+'_seed43_001')/'COMPLETE.json').exists()]
            write(ROOT/'SCHEDULE_STOPPED.json', dict(status='STOPPED_FIRST_ERROR', phase=phase, outcomes=outcomes,
                unstarted_tracking=unstarted, reason='First error retained; no silent retry or parameter change.'))
            raise SystemExit(result)

    py = sys.executable
    if phase == 'baseline':
        first = p['schedule'][0]
        smoke_path = ROOT/'cache'/first['window']/'SMOKE_RECEIPT.json'
        smoke = read(smoke_path)
        if smoke['status'] != 'COMPLETE_SMOKE' or smoke['frames'][0]['index'] != 1 or sha(ROOT/'cache'/first['window']/'SMOKE_RAW.npz') != smoke['frames'][0]['sha256']:
            raise RuntimeError('Previously completed MetricAnything smoke failed integrity checks')
        outcomes.append(dict(task='metricanything_day_smoke', exit_code=0, seconds=0., mode='VERIFIED_EXISTING'))
        write(ROOT/(phase.upper()+'_OUTCOMES.json'), outcomes)
        print('VERIFIED_EXISTING_SMOKE', first['window'], flush=True)
        execute(first['window']+'__BASE', command('run_native.py', ['--window', first['window'], '--arm', 'BASE']))
        write(ROOT/'BASELINE_COMPLETE.json', dict(status='COMPLETE', outcomes=outcomes))
        return
    if not (ROOT/'BASELINE_COMPLETE.json').exists() or (ROOT/'SCHEDULE_STOPPED.json').exists():
        raise RuntimeError('Day baseline not admitted or schedule stopped')
    for w in p['windows']:
        execute(w['window']+'__infer_MA', [py, '-B', str(ROOT/'predict_metricanything.py'), '--mode', 'cache', '--window', w['window']])
    execute('audit_all_metricanything_priors', [py, '-B', str(ROOT/'audit_priors_cpu.py')])
    write(ROOT/'PRIORS_COMPLETE.json', dict(status='COMPLETE', windows=4, raw_frames=256, injected_frames=256,
        selected_old_outputs_reused=32, GT_read=False, registry_sha256=sha(ROOT/'CACHE_REGISTRY.json')))
    for row in p['schedule'][1:]:
        execute(row['window']+'__'+row['arm'], command('run_native.py', ['--window', row['window'], '--arm', row['arm']]))
    write(ROOT/'SCHEDULE_COMPLETE.json', dict(status='COMPLETE', tracking_conditions=8, outcomes=outcomes, remote_connections=0))


if __name__ == '__main__':
    main()
