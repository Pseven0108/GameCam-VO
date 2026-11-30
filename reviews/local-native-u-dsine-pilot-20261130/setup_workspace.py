"""Create the authorized 16-run local protocol without reading GT values."""
import json, pathlib, shutil
R=pathlib.Path(__file__).resolve().parent
OLD=R.parent/'GameCam-VO-U-DCS-PILOT-20261130'
def write(name,value):
    p=R/name;p.parent.mkdir(parents=True,exist_ok=True)
    assert not p.exists(),str(p)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
for name in ['logs','candidate/outputs','candidate/cache','toolchain/tmp','toolchain/build','toolchain/cache/torch','toolchain/cache/matplotlib']:
    (R/name).mkdir(parents=True,exist_ok=True)
old=json.loads((OLD/'PROTOCOL.json').read_text())
p={k:old[k] for k in ['windows','frames','tracking_hw','stride','buffer','gamma_depth','A5','units']}
p.update(study='NATIVE_U_DSINE_NORMAL_CONSISTENCY',date='2026-11-30',timezone='Asia/Shanghai',seeds=[43],
    arms=['BASE_U_1','BASE_U_2','NORMAL_U','UNIFORM_U'],max_tracking_runs=16,remote_connections=0,
    stage='FRONTEND_MAIN_LOOP_LOCAL_BA after initialization; no extra or split BA calls',
    excluded_stages=['INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'],
    final_BA='Original 7+12 final BA, native filler, final BA metric depth regularization disabled equally',
    aggregation='Four equally weighted window-specific paired percent changes; also report absolute scores',
    dsine=dict(official_repo='https://github.com/baegwangbin/DSINE',checkpoint='exp001_cvpr2024/dsine.pt',
        architecture='v02',precision='FP32',batch=1,input_hw=[360,640],normal_updates=5,
        preprocessing='Same OpenCV RGB tracking resize; official zero padding and ImageNet normalization; actual K copy',
        signal='angle(R_source_to_target * normal_source(p), normal_target(native_matching_target(p)))',
        sampling='Source native BA centers [::8,::8]; target full-resolution float normals sampled bilinearly at 8*BA target',
        no_absolute_dot_product=True,smooth_max_degrees=20.,smooth_neighborhood=3,
        angle_start_degrees=10.,angle_end_degrees=30.,factor_floor=.5,
        factor='1 - 0.5 * clip((angle_deg - 10)/20,0,1)',
        normal_invalid='Out of bounds, nonfinite/zero normals, boundary neighborhoods or self edges: factor=1',
        causality='Per-frame RGB only; runtime cache access limited to timestamps <= current input index',
        native_U='Original FiT3D, affine head, U formula and online update retained; UBA only once inside native solver',
        apply='Multiply both network weight components once at existing BA call; hold factor fixed within call',
        uniform='Per-source-frame constant matching sum(network_weight * current native UBA * native Z validity * normal_factor)',
        mass_relative_tolerance=2e-6,changed_tolerance=1e-6,coverage_gate=.001,min_windows=3),
    development_gate=dict(all_16_complete=True,ATE_improvement_vs_each_baseline_percent=3.,
        windows_beating_both_baselines=3,overall_ATE_better_than_uniform=True,
        RPE15_translation_deterioration_max_percent=5.,RPE15_rotation_deterioration_max_percent=5.,
        no_new_failures=True,interpretation='Single-seed development screening; seeds44/45 require another decision'),
    failure_policy='First OOM/nonfinite/wrong-stage/input drift/initialization failure stops queue; preserve all evidence; no scientific retries',
    scoring='GT values accessed only after all16 finish or queue stops; complete64 global Sim3 once, SE3, same-scale RPE1/15/60, raw path ratio',
    authorization='User approved this exact proposed first stage: ok执行实验. No second-stage runs, training or remote access.')
write('PROTOCOL.json',p)
write('AUTHORIZATION.json',dict(user_message='ok执行实验',approved_scope='Preflight, 256 per-frame normals, 16 full64 local runs, offline scoring',
    seeds=[43],remote_connections=0,second_stage_authorized=False,proposal_status='APPROVED'))
for oldname,newname in [('dcs_utils.py','dsine_utils.py'),('run_wsl.py','run_wsl.py'),('candidate/scripts/runtime_local.py','candidate/scripts/runtime_local.py'),
    ('candidate/scripts/run_arm.py','candidate/scripts/run_arm.py'),('candidate/src/evaluation.py','candidate/src/evaluation.py'),
    ('candidate/src/dcs_math.py','candidate/src/native_geometry.py')]:
    s=(OLD/oldname).read_text(encoding='utf-8').replace('dcs_utils','dsine_utils')
    if newname.endswith('run_arm.py'):
        s=s.replace('dcs_adapter','normal_adapter').replace('install_dcs','install_normal').replace('_dcs_stage','_normal_stage').replace('_dcs_input_index','_normal_input_index')
        s=s.replace('install_normal(video,a.arm,out,p)','install_normal(video,a.arm,out,p,a.window)')
    if newname=='run_wsl.py':
        s=s.replace("'OMP_NUM_THREADS=4'", "f'PYTHONPATH={LINUX}/toolchain/deps',f'TORCH_HOME={LINUX}/toolchain/cache/torch',f'HF_HOME={LINUX}/toolchain/cache/hf',f'MPLCONFIGDIR={LINUX}/toolchain/cache/matplotlib','OMP_NUM_THREADS=4'")
    (R/newname).write_text(s,encoding='utf-8')
write('WORKSPACE_READY.json',dict(status='ISOLATED_WORKSPACE_CREATED',prior_results_reused_as_new_scores=False,remote_connections=0))
print('WORKSPACE_READY',R)
