"""Prepare one isolated grid+shift candidate; no historical file is changed."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'GameCam-VO-MODULE-SWEEP-20261128'
TASK = ROOT / 'candidate'


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()


def main():
    if TASK.exists():
        raise FileExistsError('Candidate already exists; never overwrite')
    for d in ('src', 'scripts', 'tests', 'configs', 'reports', 'outputs'):
        (TASK / d).mkdir(parents=True)
    for sub, names in {
        'src': ['jdsa_math.py', 'jdsa_controller.py', 'module_controller.py',
                'module_reliability.py', 'endpoint_check.py', 'evaluation.py'],
        'scripts': ['run_arm.py', 'run_wsl.py', 'runtime_local.py'],
        'tests': ['test_jdsa_math.py', 'test_reliability.py', 'test_evaluation.py'],
    }.items():
        for name in names:
            shutil.copyfile(BASE / 'candidate' / sub / name, TASK / sub / name)
    runtime = TASK / 'scripts/runtime_local.py'
    text = runtime.read_text()
    text = text.replace("SOURCE=ROOT/'upstream/DROID-W'", "BASE_ROOT=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128'\nSOURCE=BASE_ROOT/'upstream/DROID-W'")
    runtime.write_text(text, encoding='utf-8')
    launcher = TASK / 'scripts/run_wsl.py'
    launcher.write_text(launcher.read_text().replace('GameCam-VO-MODULE-SWEEP-20261128', ROOT.name), encoding='utf-8')
    runner = TASK / 'scripts/run_arm.py'
    text = runner.read_text()
    text = text.replace("'A5_SPLAT_JDSA','A5_HI_GRID_JDSA'}", "'A5_SPLAT_JDSA','A5_HI_GRID_JDSA','A5_HI_GRID_SHIFT_JDSA'}")
    text = text.replace("module_kind='splat' if 'SPLAT_JDSA' in a.arm else ('hi' if 'HI_GRID_JDSA' in a.arm else 'none')", "module_kind='hi_shift' if a.arm=='A5_HI_GRID_SHIFT_JDSA' else ('splat' if 'SPLAT_JDSA' in a.arm else ('hi' if 'HI_GRID_JDSA' in a.arm else 'none'))")
    text = text.replace("p=ROOT/'toolchain/build/geometry_sm120_001/local_module_geometry_c3414af6.so'", "p=BASE_ROOT/'toolchain/build/geometry_sm120_001/local_module_geometry_c3414af6.so'")
    text = text.replace("TASK/'src/endpoint_check.py']:", "TASK/'src/endpoint_check.py',TASK/'src/jdsa_controller.py',TASK/'src/jdsa_math.py',TASK/'configs/PROTOCOL.json']:")
    runner.write_text(text, encoding='utf-8')
    controller = TASK / 'src/module_controller.py'
    controller.write_text(controller.read_text().replace("{'none','splat','hi'}", "{'none','splat','hi','hi_shift'}"), encoding='utf-8')
    protocol = json.loads((BASE / 'candidate/configs/PROTOCOL.json').read_text())
    protocol.update(task='A5 + 5x5 grid inverse-depth scale + one whole-frame shift',
                    order=['A5_HI_GRID_SHIFT_JDSA'], publication_authorized=True,
                    author_system_reproduction=False)
    protocol['controls_reused'] = {'BASE': 'BASE_002', 'A5': 'A5_001',
        'SPLAT_JDSA': 'SPLAT_JDSA_001', 'A5_SPLAT_JDSA': 'A5_SPLAT_JDSA_001',
        'HI_GRID_JDSA': 'HI_GRID_JDSA_001', 'A5_HI_GRID_JDSA': 'A5_HI_GRID_JDSA_001'}
    protocol['jdsa']['hi_shift_unknowns'] = '25 bilinear grid inverse-depth scales + one whole-frame inverse-depth shift per source, initialized [ones(25),0]'
    protocol['jdsa']['extra_global_scale'] = False
    protocol['jdsa']['unchanged_math'] = 'Same fixed-pose Schur solve, damping, eta interpolation, alpha and subsequent native BA as sealed grid candidate; add only the masked constant basis column.'
    protocol['execution_budget'] = {'new_full64_tracker_runs': 1, 'automatic_retries': False, 'additional_seeds': False}
    protocol['prospective_decision'] = 'Compare Sim3/SE3 ATE, RPE1/15 and raw path ratio against sealed A5+grid; no tuning after scoring. One Train window/seed is exploratory only.'
    (TASK / 'configs/PROTOCOL.json').write_text(json.dumps(protocol, indent=2)+'\n')
    # Protect shared assets, sealed candidates and their scored outputs by content.
    prior = json.loads((BASE / 'candidate/reports/PROTECTION_BEFORE.json').read_text())['files']
    records = {e['path']: e for e in prior}
    for sub in ('src', 'scripts', 'configs', 'tests', 'reports', 'evaluation_v2'):
        for p in (BASE / 'candidate' / sub).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                records[str(p)] = dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p))
    for run in protocol['controls_reused'].values():
        for p in (BASE / 'candidate/outputs' / run).rglob('*'):
            if p.is_file():
                records[str(p)] = dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p))
    for p in (BASE / 'candidate/src/jdsa_controller.py', BASE / 'toolchain/build/geometry_sm120_001/local_module_geometry_c3414af6.so'):
        records[str(p)] = dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p))
    checked = []
    for e in records.values():
        p = Path(e['path'])
        if not p.exists() or p.stat().st_size != e['bytes'] or sha(p) != e['sha256']:
            raise RuntimeError('Historical protection gate failed: '+str(p))
        checked.append(e)
    (TASK / 'reports/PROTECTION_BEFORE.json').write_text(json.dumps(dict(files=checked, count=len(checked)), indent=2)+'\n')
    (ROOT / 'README.md').write_text(
        '# A5 + grid scale + whole-frame shift: isolated local pilot\n\n'
        'Approved in this side conversation on 2026-11-29. Only one new 64-frame '
        'VIPER Train Day004 run, same local protocol and same cached priors. '
        'No remote connections, shared environment changes, production edits or '
        'historical result overwrites. This is a new combined candidate, not a '
        'full reproduction of DROID-Splat or HI-SLAM2.\n', encoding='utf-8')
    print(json.dumps(dict(candidate=str(TASK), protected_files=len(checked), free_GiB=shutil.disk_usage(ROOT).free/1024**3)))


if __name__ == '__main__':
    main()
