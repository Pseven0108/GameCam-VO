"""Prepare an isolated repeat, preserving all existing algorithms and assets."""
import hashlib, json, pathlib, shutil, difflib, datetime

ROOT = pathlib.Path(__file__).resolve().parent
OLD = ROOT.parent / 'GameCam-VO-MODULE-SWEEP-20261128'
TASK = ROOT / 'candidate'

def sha(p):
    h = hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda: f.read(4 * 1024**2), b''): h.update(b)
    return h.hexdigest()

def write(p, v):
    p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('x', encoding='utf-8') as f:
        f.write(json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False)+'\n')

def main():
    if TASK.exists(): raise FileExistsError('Preparation never overwrites an existing task')
    for name in ['src', 'tests']:
        shutil.copytree(OLD/'candidate'/name, TASK/name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copytree(OLD/'upstream'/'DROID-W', ROOT/'upstream'/'DROID-W', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for d in ['scripts', 'configs', 'reports', 'outputs']:
        (TASK/d).mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'candidate_seed_receipt_source.py', TASK/'scripts/seed_receipt.py')
    for d in ['tmp', 'cache', 'build']: (ROOT/'toolchain'/d).mkdir(parents=True, exist_ok=True)
    runtime = (OLD/'candidate/scripts/runtime_local.py').read_text(encoding='utf-8')
    (TASK/'scripts/runtime_local.py').write_text(runtime, encoding='utf-8')
    original = (OLD/'candidate/scripts/run_arm.py').read_text(encoding='utf-8')
    runner = original
    replacements = [
        ("ap.add_argument('--attempt',default='001');", "ap.add_argument('--seed',type=int,required=True,choices=[43,44,45]);ap.add_argument('--attempt',default='001');"),
        ("f'{a.arm}_{a.attempt}'", "f'{a.arm}_seed{a.seed}_{a.attempt}'"),
        ("arm=a.arm,seed=43,frames=64", "arm=a.arm,seed=a.seed,frames=64"),
        ("cfg=config(out);setup_seed(43)", "cfg=config(out);cfg['setup_seed']=a.seed;setup_seed(a.seed)\n    record_seed(out,a.seed,setup_seed)"),
        ("p=ROOT/'toolchain/build/geometry_sm120_001/local_module_geometry_c3414af6.so'", "p=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/toolchain/build/geometry_sm120_001/local_module_geometry_c3414af6.so'"),
        ("dict(status='COMPLETE',arm=a.arm,frames=64", "dict(status='COMPLETE',arm=a.arm,seed=a.seed,frames=64"),
        ("TASK/'src/endpoint_check.py']", "TASK/'src/endpoint_check.py',TASK/'src/jdsa_controller.py',TASK/'src/jdsa_math.py',TASK/'scripts/seed_receipt.py']"),
        ("import torch\n", "import torch\nfrom seed_receipt import record_seed\n"),
    ]
    for before, after in replacements:
        if runner.count(before) != 1: raise RuntimeError('Unexpected runner anchor '+before)
        runner = runner.replace(before, after)
    (TASK/'scripts/run_arm.py').write_text(runner, encoding='utf-8')
    (TASK/'reports/RUNNER_ONLY_CHANGES.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True), runner.splitlines(True), fromfile='sealed/run_arm.py', tofile='repeat/run_arm.py')), encoding='utf-8')
    arms = ['BASE','A5','SPLAT_JDSA','A5_HI_GRID_JDSA']
    order = {43: arms, 44: list(reversed(arms)), 45: ['SPLAT_JDSA','BASE','A5_HI_GRID_JDSA','A5']}
    schedule = [dict(sequence=i+1, seed=s, arm=a, attempt='001', run_id=f'{a}_seed{s}_001')
                for i,(s,a) in enumerate((s,a) for s in [43,44,45] for a in order[s])]
    protocol = dict(task='DEPTH_CANDIDATE_PAIRED_REPEATS_STAGE1', authorization='12 new serial full Tracker runs only',
        source='c3414af6047d06bafc1a6645d09f23247f3b2cdc', order=arms, schedule=schedule,
        seeds=[43,44,45], frames=64, dataset='VIPER Train Day004 RGB1658-1721', camera_mapping='RGB-1',
        image_hw=[360,640], stride=1, buffer=96, gamma_depth=.01,
        algorithm='Exact sealed module_controller/jdsa_controller/jdsa_math and installed extensions; no formula changes',
        historical_results='Exploratory only, never counted among the 12 new repeats',
        controls=dict(primary_pairs=[['SPLAT_JDSA','BASE'],['A5_HI_GRID_JDSA','A5']],
            secondary_pair=['SPLAT_JDSA','A5_HI_GRID_JDSA']),
        seed='Native setup_seed; no modifications to original deterministic or benchmark flags; native atomic reductions remain nondeterministic',
        cached_priors='Same sealed Metric3D/FiT3D forwards for every arm and seed; tracker RNG only is varied',
        scope='TOTAL_FRONTEND_EFFECT; native U/UBA/initialization/final BA/filler retained; local single-process buffer96',
        evaluation=dict(primary='one global Sim3 ATE per full64 trajectory',
            secondary=['SE3 ATE','raw path ratio','abs(log(raw path ratio))','RPE1/15','raw segment displacement ratios at offsets16/32','KF retention','stage isolation','negative disparities','runtime/VRAM'],
            units='VIPER game coordinates, not established physical metres',
            seed_unit='Three paired seed blocks in one development window; not three scenes or full determinism'),
        gate=dict(engineering='all 12 complete with 64 finite poses and retained original stages',
            shape='At least 2/3 paired seeds lower Sim3 ATE AND mean paired Sim3 difference < 0',
            scale='Paired mean SE3 ATE and paired mean abs(log(raw path ratio)) must not increase',
            interpretation='Pre-registered engineering screen, not statistical significance or generalization proof'),
        stop='First failed run or corrupted evidence stops whole sequence; no retry/no skip/no overwrite',
        resources=dict(local_min_free_vram_GiB=5.7, min_free_disk_GiB=10),
        forbidden=['new windows','mechanism BA replays beyond existing runner endpoint checks','new seeds','training','server access','production changes','new CUDA compile'],
        online_viewer=False, publication='Full original ZIP and expanded files under standing user preference, excluding raw data/weights/credentials')
    write(TASK/'configs/PROTOCOL.json', protocol)
    old_freeze=json.loads((OLD/'candidate/reports/RUN_INPUT_FREEZE_JDSA.json').read_text())
    protected={pathlib.Path(e['path']):e for e in old_freeze['files']}
    for root in [OLD/'candidate/outputs', ROOT.parent/'GameCam-VO-A5-GRID-SHIFT-20261129/candidate/outputs']:
        for p in root.rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                protected.setdefault(p, dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)))
    for p in (OLD/'upstream/DROID-W').rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts:
            protected.setdefault(p, dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)))
    records=[]
    for p,e in protected.items():
        if p.stat().st_size!=e['bytes'] or sha(p)!=e['sha256']: raise RuntimeError('Historical evidence drift '+str(p))
        records.append(e)
    write(TASK/'reports/PROTECTED_BEFORE.json',dict(files=records,count=len(records)))
    write(TASK/'reports/ALGORITHM_IDENTITY.json',dict(files=[dict(path=str(p),sha256=sha(p),sealed_reference=str(OLD/'candidate/src'/p.name),exact_match=sha(p)==sha(OLD/'candidate/src'/p.name)) for p in (TASK/'src').glob('*.py')],
        copied_native_source_files=sum(p.is_file() for p in (ROOT/'upstream/DROID-W').rglob('*'))))
    # Freeze actual new executable inputs, not only the old reference scripts.
    frozen={pathlib.Path(e['path']):e for e in old_freeze['files']}
    for folder in [TASK/'src',TASK/'scripts',TASK/'configs',ROOT/'upstream/DROID-W']:
        for p in folder.rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                frozen[p]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    for p in ROOT.glob('*.py'):
        frozen[p]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    write(TASK/'reports/RUN_INPUT_FREEZE_v2.json',dict(protocol_sha256=sha(TASK/'configs/PROTOCOL.json'),files=list(frozen.values())))
    print(json.dumps(dict(prepared=True,planned_runs=12,protected_files=len(records),frozen_files=len(frozen))))

if __name__=='__main__': main()
