"""Prepare one isolated candidate; historical sources and results are read-only."""
import csv
import datetime
import difflib
import json
import shutil
import subprocess
from pathlib import Path
from common import ROOT, TASK, CROSS, REPEAT, sha, put, linux_path

def main():
    if TASK.exists():
        raise FileExistsError('Never overwrite an existing study')
    for name in ['src', 'scripts', 'tests', 'configs', 'reports', 'outputs', 'evaluation']:
        (TASK/name).mkdir(parents=True)
    for name in ['src', 'tests']:
        for p in (CROSS/'candidate'/name).glob('*.py'):
            shutil.copyfile(p, TASK/name/p.name)
    for name in ['run_arm.py', 'seed_receipt.py']:
        shutil.copyfile(CROSS/'candidate/scripts'/name, TASK/'scripts'/name)
    shutil.copytree(CROSS/'upstream/DROID-W', ROOT/'upstream/DROID-W',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.git'))
    for name in ['tmp', 'cache', 'build']:
        (ROOT/'toolchain'/name).mkdir(parents=True)
    for name in ['run_wsl.py', 'observed_entry.py']:
        shutil.copyfile(CROSS/name, ROOT/name)

    old = (TASK/'src/jdsa_controller.py').read_text(encoding='utf-8')
    new = old.replace('self.grid=bilinear_basis(h,w)', 'self.grid=bilinear_basis(h,w,(2,2))')
    new = new.replace('else np.ones(25)', 'else np.ones(self.grid.shape[1])')
    if new == old or 'np.ones(25)' in new:
        raise RuntimeError('Grid adaptation anchors drifted')
    (TASK/'src/jdsa_controller.py').write_text(new, encoding='utf-8')
    (TASK/'reports/GRID_ONLY.diff').write_text(''.join(difflib.unified_diff(
        old.splitlines(True), new.splitlines(True), fromfile='frozen_5x5/jdsa_controller.py',
        tofile='candidate_2x2/jdsa_controller.py')), encoding='utf-8')

    old = (CROSS/'candidate/scripts/runtime_local.py').read_text(encoding='utf-8')
    anchor = "DATA=TASK/'data'/WINDOW\nCACHE=TASK/'cache'/WINDOW"
    replacement = """WINDOW_SPEC=next(w for w in json.loads((TASK/'configs/PROTOCOL.json').read_text())['windows'] if w['window']==WINDOW)
DATA=pathlib.Path(WINDOW_SPEC['data_linux'])
CACHE=pathlib.Path(WINDOW_SPEC['cache_linux'])"""
    if old.count(anchor) != 1:
        raise RuntimeError('Runtime lookup anchor drifted')
    new = old.replace(anchor, replacement)
    (TASK/'scripts/runtime_local.py').write_text(new, encoding='utf-8')
    (TASK/'reports/READ_ONLY_LOOKUP.diff').write_text(''.join(difflib.unified_diff(
        old.splitlines(True), new.splitlines(True), fromfile='previous/runtime_local.py',
        tofile='candidate/runtime_local.py')), encoding='utf-8')

    previous = json.loads((CROSS/'candidate/configs/PROTOCOL.json').read_text(encoding='utf-8'))
    day = ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate'
    windows = [dict(window='train_004_01658-01721', split='Train', sequence='004', environment='Day',
                    rgb_start=1658, rgb_end=1721, role='Previously used development window; not independent validation',
                    data_root=str(day/'data/train_004_01658-01721'), cache_root=str(day/'cache/train_004_01658-01721'))]
    for w in previous['windows']:
        windows.append(dict(window=w['window'], split='Train', sequence=w['sequence'], environment=w['environment'],
                            rgb_start=w['rgb_start'], rgb_end=w['rgb_end'],
                            role='Previously observed cross-window results; follow-up diagnosis, not blind validation',
                            data_root=str(CROSS/'candidate/data'/w['window']), cache_root=str(CROSS/'candidate/cache'/w['window'])))
    for w in windows:
        w.update(data_linux=linux_path(w['data_root']), cache_linux=linux_path(w['cache_root']))
    schedule = []
    for w in windows:
        for seed in [43,44,45]:
            schedule.append(dict(sequence=len(schedule)+1, window=w['window'], environment=w['environment'],
                                 seed=seed, arm='A5_HI_GRID_JDSA', grid_hw=[2,2], attempt='001',
                                 run_id=f"{w['window']}__A5_HI_GRID_JDSA_seed{seed}_001"))
    references = []
    with (REPEAT/'resume_20261129_01/evaluation/full/ALL_12_RUN_METRICS.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['arm'] in ['BASE', 'A5', 'A5_HI_GRID_JDSA']:
                references.append(dict(window=windows[0]['window'], environment='Day', seed=int(r['seed']), arm=r['arm'],
                                       run_id=r['run_id'], folder=str(REPEAT/'candidate/outputs'/r['run_id']),
                                       published_source='f2c36297b0d4ebf26264014cc8f2221a486d5cb3',
                                       runtime_policy='Historical repeat includes mixed allocator policies; explicitly reported'))
    for w in windows[1:]:
        for seed in [43,44,45]:
            for arm in ['BASE', 'A5', 'A5_HI_GRID_JDSA']:
                rid=f"{w['window']}__{arm}_seed{seed}_001"
                references.append(dict(window=w['window'], environment=w['environment'], seed=seed, arm=arm,
                                       run_id=rid, folder=str(CROSS/'candidate/outputs'/rid),
                                       published_source='b14abb0d7e826911edc8abd3750a50f1a89200c5', runtime_policy='Uniform bounded allocator, identical to new runs'))
    assert len(references)==36
    protocol = dict(task='FIXED_POSE_JDSA_GRID_COMPLEXITY_2X2', date='2026-11-29',
                    authorization='User approved the proposed A5 + independent fixed-pose JDSA + 2x2 grid experiment',
                    scientific_change='Only scale grid 5x5 -> 2x2; no BA/JDSA order, formula, damping, weight or acceptance changes',
                    source_commit=previous['source_commit'], windows=windows, schedule=schedule, references=references,
                    arms=['A5_HI_GRID_JDSA'], seeds=[43,44,45], tracking_attempt_budget=12,
                    frames=64, buffer=96, stride=1, image_hw=[360,640], gamma_depth=.01,
                    allocator=previous['allocator'], allocator_fraction=.8, new_prior_forwards=0, new_downloads=0,
                    grid_hw=[2,2], previous_grid_hw=[5,5], scale_parameters=4, previous_scale_parameters=25,
                    shift_parameters=0, call_order='Auxiliary fixed-pose JDSA -> unchanged native DROID-W BA',
                    scope='Local bounded follow-up, total frontend effect including keyframe feedback, final BA and filler; no remote operations',
                    evaluation='Recompute all 12 new and 36 reused trajectories with the same frozen scorer; GT offline only',
                    screen='Report paired Sim3, SE3, abs(log(raw path ratio)), RPE15 and per-seed failures; no promotion from a single window',
                    stop='First engineering/CUDA/OOM/identity/log failure stops all later slots; no retries or replacement windows',
                    online_viewer=False, forbidden=['remote access','production edits','CUDA rebuild','new models','new windows','new seeds','automatic retries'])
    put(TASK/'configs/PROTOCOL.json', protocol)

    protected={}
    for path in [CROSS/'candidate/reports/RUN_INPUT_FREEZE_v2.json', REPEAT/'candidate/reports/RUN_INPUT_FREEZE_v2.json']:
        for e in json.loads(path.read_text(encoding='utf-8'))['files']:
            p=Path(e['path'])
            if not p.is_file() or p.stat().st_size != e['bytes'] or sha(p) != e['sha256']:
                raise RuntimeError('Historical input drift: '+str(p))
            protected[str(p)]=e
    for ref in references:
        for p in Path(ref['folder']).rglob('*'):
            if p.is_file():
                protected[str(p)]=dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p))
    for w in windows:
        for base in [Path(w['data_root']),Path(w['cache_root'])]:
            for p in base.rglob('*'):
                if p.is_file():protected[str(p)]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    put(TASK/'reports/PROTECTED_BEFORE.json', dict(files=list(protected.values()),count=len(protected)))
    print('PROTECTED',len(protected),flush=True)
    caches=[]
    for w in windows:
        manifest=json.loads((Path(w['data_root'])/'INPUT_MANIFEST.json').read_text())
        for mode in ['depth','features']:
            cache=Path(w['cache_root'])
            receipt=json.loads((cache/f'{mode}_RECEIPT_064.json').read_text())
            assert receipt['frames']==64 and len(receipt['records'])==64
            for i,r in enumerate(receipt['records']):
                assert r['index']==i and r['rgb_id']==manifest['frames'][i]['rgb_id']
                assert sha(cache/mode/f'{i:05d}.npz')==r['sha256']
            caches.append(dict(window=w['window'],mode=mode,frames=64,receipt=str(cache/f'{mode}_RECEIPT_064.json'),sha256=sha(cache/f'{mode}_RECEIPT_064.json')))
    put(TASK/'reports/EXISTING_CACHES_ADMITTED.json', dict(checks=caches,new_model_forwards=0))
    res=subprocess.run(['nvidia-smi','--query-gpu=name,driver_version,memory.total,memory.used,memory.free,utilization.gpu','--format=csv'],capture_output=True,text=True)
    put(TASK/'reports/RESOURCE_PREFLIGHT.json',dict(time=datetime.datetime.now().astimezone().isoformat(),nvidia_smi=res.stdout,
                                                 disk_free=shutil.disk_usage(ROOT).free,remote_connections=0))
    (ROOT/'README.md').write_text('# A5 + fixed-pose JDSA: 2x2 scale grid follow-up\n\nOnly the grid basis changes from 25 to 4 bilinear controls. The existing fixed-pose JDSA/native BA order and all numerical weights remain frozen. Twelve new local 64-frame runs; existing original/A5/5x5 controls are reused without overwriting them. This is a follow-up on observed windows, not a blind test or a full HI-SLAM2 reproduction.\n',encoding='utf-8')
    print('PREPARED_12_CONDITIONS_NO_GPU_STARTED',flush=True)

if __name__=='__main__':main()
