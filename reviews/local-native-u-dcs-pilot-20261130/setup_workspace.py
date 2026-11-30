"""Create an isolated, approved local DCS pilot; never edit sealed inputs."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import pathlib,json,shutil,platform,importlib.metadata
ROOT=pathlib.Path(__file__).resolve().parent
PREV=ROOT.parent/'GameCam-VO-U-DINOV3-PILOT-20261130'
HIST=ROOT.parent/'GameCam-VO-U-SENTRY-PILOT-20261130'
assert not (ROOT/'WORKSPACE_READY.json').exists()
for d in ['logs','results','candidate/src','candidate/scripts','candidate/outputs','toolchain/tmp','toolchain/cache','toolchain/build']:
    (ROOT/d).mkdir(parents=True,exist_ok=True)
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
shutil.copy2(ROOT.parent/'GameCam-VO-U-DCS-PROPOSAL-20261130/PROPOSAL.json',ROOT/'APPROVED_PROPOSAL.json')
write(ROOT/'AUTHORIZATION.json',dict(status='APPROVED',user_message='ok按照方案帮我执行实验',date='2026-11-30',scope='Local CPU/RTX5060; at most48 full trajectories;16-run intervention gate; no remote connections'))
for src,dst in [(PREV/'dinov3_utils.py',ROOT/'dcs_utils.py'),(PREV/'run_wsl.py',ROOT/'run_wsl.py'),(PREV/'wait_local_gpu.py',ROOT/'wait_local_gpu.py'),(HIST/'candidate/scripts/runtime_local.py',ROOT/'candidate/scripts/runtime_local.py'),(HIST/'candidate/scripts/run_arm.py',ROOT/'candidate/scripts/run_arm.py'),(PREV/'candidate/src/evaluation.py',ROOT/'candidate/src/evaluation.py')]:
    code=src.read_text(encoding='utf-8').replace('dinov3_utils','dcs_utils').replace('sentry_utils','dcs_utils')
    if dst.name=='run_arm.py':
        code=code.replace('from history_adapter import install as install_history','from dcs_adapter import install as install_dcs').replace('from history_control import History\n','')
        code=code.replace("    history=History(a.window,p)\n    install_history(video,a.arm,history,out,p)","    install_dcs(video,a.arm,out,p)")
        code=code.replace("        if front.is_initialized:history.commit_video(front.video,getattr(front.video,'_history_input_index',-1))\n",'')
        code=code.replace("    write(out/'HISTORY_STATE.json',history.audit())\n",'').replace('_history_','_dcs_')
        assert 'History' not in code and 'history.' not in code
    dst.write_text(code,encoding='utf-8')
old=json.loads((PREV/'PROTOCOL.json').read_text())
p={k:old[k] for k in ['windows','seeds','frames','tracking_hw','stride','buffer','gamma_depth','A5','units','aggregation']}
proposal=json.loads((ROOT/'APPROVED_PROPOSAL.json').read_text())
assert [(w['rgb_start'],w['frames']) for w in p['windows']]==[(w['rgb_first'],64) for w in proposal['proposed_runs']['windows']]
p.update(study='BOUNDED_DCS_NATIVE_U',date='2026-11-30',arms=['BASE_U_1','BASE_U_2','DCS_U','UNIFORM_U'],max_tracking_runs=48,
    dcs=dict(scale_BA_pixels=1.,Phi=1.,factor_floor=.1,changed_tolerance=1e-6,coverage_gate=.001,min_windows=3),mass_relative_tolerance=2e-6,
    pair_order='Rotate four arms by (seed_index+window_index)%4',schedule='All16 seed43; GT-free intervention gate; remaining32 only if passed',
    scoring='Only after queue closure; global full64 Sim3,SE3,RPE1/15/60',remote_connections=0,
    approved_adapter=proposal['proposed_adapter'],development_gate=proposal['evaluation']['continuation_gate'],failure_policy=proposal['admission_and_stop']['first_failure'])
write(ROOT/'PROTOCOL.json',p)
write(ROOT/'results/ENVIRONMENT_BEFORE.json',dict(python=platform.python_version(),executable=os.sys.executable,packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata.get('Name')}))
write(ROOT/'WORKSPACE_READY.json',dict(status='READY_FOR_CPU_ADMISSION',experiments_started=0,remote_connections=0))
print('DCS_WORKSPACE_PREPARED',ROOT)
