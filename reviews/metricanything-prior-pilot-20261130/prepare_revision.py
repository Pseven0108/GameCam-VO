"""Preserve R1 engineering failure, repair registry contract, reuse sealed data."""
import pathlib
import shutil
from common import ROOT, read, write, sha


def main():
    old = ROOT.parent/'GameCam-VO-METRICANYTHING-PRIOR-PILOT-20261130'
    if (ROOT/'PROTOCOL.json').exists():
        raise RuntimeError('R2 already prepared')
    protocol = read(old/'PROTOCOL.json')
    if read(old/'SCHEDULE_STOPPED.json')['status'] != 'STOPPED_FIRST_ERROR':
        raise RuntimeError('Missing R1 failure evidence')
    failed = old/'outputs/train_004_01658-01721__MA_seed43_001'
    if (failed/'PROGRESS.json').exists() or (failed/'BA_CALLS.jsonl').exists():
        raise RuntimeError('Failure was not restricted to initialization-time receipt loading')
    old_runner = (old/'run_native.py').read_text(encoding='utf-8')
    fixed_runner = (ROOT/'run_native.py').read_text(encoding='utf-8')
    expected = old_runner.replace("receipt=read(ROOT/'CACHE_REGISTRY.json')[args.window][args.arm]", "receipt=read(ROOT/'CACHE_REGISTRY.json')[args.window]")
    if expected != fixed_runner:
        raise RuntimeError('R2 runner changed beyond the single registry-contract line')
    for folder in ['outputs', 'logs', 'results', 'cache', 'toolchain/tmp', 'toolchain/cache', 'engineering_r1']:
        (ROOT/folder).mkdir(parents=True, exist_ok=True)
    for name in ['PROTOCOL.json', 'INPUT_LOCK.json', 'EXECUTION_CODE_LOCK.json', 'SCHEDULE_STOPPED.json', 'REMAINING_OUTCOMES.json']:
        shutil.copy2(old/name, ROOT/'engineering_r1'/name)
    shutil.copytree(failed, ROOT/'engineering_r1/failed_MA_pretracking_attempt')
    shutil.copy2(old/'logs/train_004_01658-01721__MA.log', ROOT/'engineering_r1/failed_MA_pretracking.log')
    registry = read(old/'CACHE_REGISTRY.json')
    for info in protocol['windows']:
        name = info['window']
        if registry[name]['arm'] != 'MA' or registry[name]['status'] != 'COMPLETE_64' or len(registry[name]['frames']) != 64:
            raise RuntimeError('Invalid R1 flat candidate registry')
        dest = ROOT/'cache'/name; dest.mkdir(parents=True)
        for filename in ['RAW_RECEIPT.json']:
            shutil.copy2(old/'cache'/name/filename, dest/filename)
        (dest/'MA').mkdir()
        shutil.copy2(old/'cache'/name/'MA/RECEIPT.json', dest/'MA/RECEIPT.json')
        if info['environment'] == 'Day':
            for filename in ['SMOKE_RECEIPT.json', 'SMOKE_RAW.npz']:
                shutil.copy2(old/'cache'/name/filename, dest/filename)
    for filename in ['CACHE_REGISTRY.json', 'PRIORS_COMPLETE.json']:
        shutil.copy2(old/filename, ROOT/filename)
    for filename in ['PRIOR_SUPPORT_AUDIT.csv', 'PRIOR_AUDIT_COMPLETE.json']:
        shutil.copy2(old/'results'/filename, ROOT/'results'/filename)
    first = protocol['schedule'][0]
    original_out = old/'outputs'/(first['window']+'__BASE_seed43_001')
    reused_out = ROOT/'outputs'/original_out.name
    if read(original_out/'COMPLETE.json')['status'] != 'COMPLETE':
        raise RuntimeError('Original baseline did not finish')
    shutil.copytree(original_out, reused_out)
    if sha(original_out/'trajectory.npz') != sha(reused_out/'trajectory.npz'):
        raise RuntimeError('Reused sealed BASE changed')
    protocol['engineering_revision'] = dict(revision='R2', parent=str(old),
        repair='Single-line native-runner cache registry access: per-window flat MA receipt.',
        failure='R1 Day MA KeyError before tracker/BA/GT; failed attempt retained.',
        scientific_parameters_unchanged=True, reused_complete_trajectories=1, newly_required_trajectories=7,
        reused_raw_prediction_frames=256, reused_injected_prior_frames=256)
    write(ROOT/'PROTOCOL.json', protocol)
    locked = read(old/'INPUT_LOCK.json')
    for filename in ['PROTOCOL.json', 'EXECUTION_CODE_LOCK.json', 'SCHEDULE_STOPPED.json']:
        path = old/filename
        locked['files'].append(dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path)))
    for window in protocol['windows']:
        for row in registry[window['window']]['frames']:
            path = pathlib.Path(row['path'])
            if sha(path) != row['sha256']:
                raise RuntimeError('R1 injected prediction changed')
            locked['files'].append(dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path)))
    locked['protocol_sha256'] = sha(ROOT/'PROTOCOL.json')
    write(ROOT/'INPUT_LOCK.json', locked)
    write(ROOT/'BASELINE_COMPLETE.json', dict(status='COMPLETE', mode='REUSED_EXACT_R1_SEALED_BASE',
        source=str(original_out), trajectory_sha256=sha(reused_out/'trajectory.npz')))
    write(ROOT/'ENGINEERING_REVISION.json', protocol['engineering_revision'])
    print('R2_PREPARED_SINGLE_LINE_FIX_BASE_AND_256_PRIORS_PRESERVED', flush=True)


if __name__ == '__main__':
    main()
