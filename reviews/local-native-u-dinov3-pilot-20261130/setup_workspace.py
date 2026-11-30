"""Prepare a new isolated execution workspace; no model or CUDA execution."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import pathlib, json, shutil, subprocess, importlib.metadata, platform
ROOT=pathlib.Path(__file__).resolve().parent
OLD=ROOT.parent/'GameCam-VO-U-ANYUP-PILOT-20261130'
PREV=ROOT.parent/'GameCam-VO-U-SENTRY-PILOT-20261130'
assert not (ROOT/'WORKSPACE_READY.json').exists()
for d in ['logs','results','upstream','weights','candidate/src','candidate/scripts','candidate/outputs','feature_cache','toolchain/tmp','toolchain/cache','toolchain/build','review']:
    (ROOT/d).mkdir(parents=True,exist_ok=True)
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
proposal=ROOT.parent/'GameCam-VO-U-DINOV3-PROPOSAL-20261130/PROPOSAL.json'
shutil.copy2(proposal,ROOT/'APPROVED_PROPOSAL.json')
write(ROOT/'AUTHORIZATION.json',dict(status='APPROVED',user_message='ok，开始实验',scope='Approved DINOv3 feature replacement: local CPU/RTX5060 only, at most36 full trajectories, seed43 engineering gate, no remote work',date='2026-11-30'))
for src,dst in [(OLD/'anyup_utils.py',ROOT/'dinov3_utils.py'),(PREV/'run_wsl.py',ROOT/'run_wsl.py'),(PREV/'wait_local_gpu.py',ROOT/'wait_local_gpu.py'),(OLD/'candidate/scripts/runtime_local.py',ROOT/'candidate/scripts/runtime_local.py'),(OLD/'candidate/src/ba_observer.py',ROOT/'candidate/src/ba_observer.py'),(OLD/'candidate/scripts/run_arm.py',ROOT/'candidate/scripts/run_arm.py'),(OLD/'candidate/src/evaluation.py',ROOT/'candidate/src/evaluation.py')]:
    code=src.read_text(encoding='utf-8').replace('anyup_utils','dinov3_utils').replace('sentry_utils','dinov3_utils').replace('_anyup_','_dinov3_')
    if dst.name=='dinov3_utils.py':
        code=code.replace("ANYUP_COMMIT = '351807a9c4287368732cc247f26c7c81c9139af4'",'')
        code=code.replace("sha(ROOT / row['path'])","sha(ROOT / row['path'].replace('\\\\','/'))")
    if dst.name=='runtime_local.py':
        code=code.replace('def config(name, seed, out):',"def config(name, seed, out, arm='BASE_U_1'):")
        code=code.replace("cfg['mono_prior'].update(save_depth=False, save_feature=False)","cfg['mono_prior'].update(save_depth=False, save_feature=False)\n    if arm=='DINOV3_U':cfg['mono_prior']['feature_extractor']='dinov3_vits16'")
    if dst.name=='run_arm.py':
        code=code.replace('from feature_restore import install as install_restore, cache_loader','from feature_observer import install as install_feature_observer')
        code=code.replace('cfg=config(a.window,a.seed,out)','cfg=config(a.window,a.seed,out,a.arm)')
        code=code.replace("with np.load(prior/'features'/f'{int(index):05d}.npz',allow_pickle=False) as z:","folder=ROOT/'feature_cache'/a.window if a.arm=='DINOV3_U' else prior/'features'\n        with np.load(folder/f'{int(index):05d}.npz',allow_pickle=False) as z:")
        begin=code.index("    if a.arm=='ANYUP_U':")
        end=code.index('    install_observer(video,out)',begin)
        code=code[:begin]+"    install_feature_observer(video,out,a.arm)\n"+code[end:]
        code=code.replace("feature_assignments=getattr(video,'_dinov3_restore_counts',None)","feature_assignments=getattr(video,'_dinov3_feature_assignments',None)")
    dst.write_text(code,encoding='utf-8')
packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata.get('Name')}
write(ROOT/'results/ENVIRONMENT_BEFORE.json',dict(python=platform.python_version(),executable=os.sys.executable,packages=packages))
write(ROOT/'WORKSPACE_READY.json',dict(status='READY_FOR_ASSET_ADMISSION',experiments_started=0,remote_connections=0))
print('WORKSPACE_PREPARED',ROOT)
