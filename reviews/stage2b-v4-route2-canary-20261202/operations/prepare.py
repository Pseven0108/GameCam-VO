"""Freeze the approved v4 wrappers, verify the clone, run remote CPU tests."""
import hashlib
import json
import tarfile
import time
from pathlib import Path
from control import HERE, REMOTE, PYTHON, remote, transfer, write
from ba_adapter import ARMS

SCRATCH='/root/STAGE2B_V4_ROUTE2_CANARY_20261202_scratch'
RUNTIME=['launch.py','run_one_remote.py','observer.py','ba_adapter.py','final_telemetry.py','prior_adapter.py',
         'frozen_launcher.py','gt_guard.py','check_ba_cpu.py','validate_run.py','control.py',
         'INPUTS_FROZEN.json','K_CORRECTION_PRE_GPU.json','GEOMETRY_SUPPORT.json',
         'PREREGISTRATION.json','POWER_POLICY_OVERRIDE.json']


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(8*1024**2),b''):h.update(block)
    return h.hexdigest()


def main():
    assert json.loads((HERE/'CPU_BA_CHECKS.json').read_text())['status']=='PASS'
    for path in HERE.glob('*.py'):compile(path.read_text(encoding='utf-8'),str(path),'exec')
    old=HERE.parent/'STAGE2B_V3_ROUTE2_CANARY_20261202'
    for name in ['INPUTS_FROZEN.json','K_CORRECTION_PRE_GPU.json','GEOMETRY_SUPPORT.json',
                 'prior_adapter.py','frozen_launcher.py','gt_guard.py']:
        assert sha(HERE/name)==sha(old/name),name
    previous=json.loads((old/'PREREGISTRATION.json').read_text())
    prereg=dict(status='FROZEN_PRE_GPU',created_unix=time.time(),seed=43,total_runs=16,
        sequences=['downtown1','downtown3','bonn_crowd','walking_xyz','train_004_01658-01721','train_010_00245-00308','train_031_00042-00105','train_034_00956-01019'],arms=list(ARMS),prior_source={a:'M3D_FocalFix' for a in ARMS},
        scientific_parent='M3D_FocalFix',reference_only='DA3_Direct',reuse_baselines=True,
        stage2c_authorized=False,Stage2C_started=False,online_changes=False,
        algorithm_scope='SLAM.backend final BA only; no DepthVideo.ba/CUDA dispatch patch',
        constants=dict(pass1_gamma_max=.005,pass2_gamma=0.,
            mono_range=[.020,5.],min_geometry=.020,static_weight_min=.5,
            frame_static_fraction_min=.45,frame_denominator_min=64,min_kept_frames=3,
            min_pixels=64,pass1_log_agreement_max=1.25,
            gauge_disp_min=1e-4,gauge_scale_range=[.05,20.],
            schedules={ARMS[0]:dict(pass1_steps=7,pass2_calls=[12]),ARMS[1]:dict(pass1_steps=4,pass2_calls=[7,12])}),
        gates=previous['gates'],smoke=dict(sequence='train_034_00956-01019',arm=ARMS[0],
            checks='Technical only: native online, final dispatch, finite state, restoration and artifact completeness',
            peak_gpu_max_mib_exclusive=20000,stop_on_failure=True),
        task_spec_sha256=sha(HERE/'TASK_SPEC.md'),input_manifest_sha256=sha(HERE/'INPUTS_FROZEN.json'),
        unchanged_prior_adapter_sha256=sha(HERE/'prior_adapter.py'),
        frozen_scoring_hash_manifest=sha(HERE/'FROZEN_SCORER_SHA256.json'),
        GT_pose_read=False,scorer_source_read=False,shutdown_after_delivery_requested=False,
        power_policy='KEEP_REMOTE_ONLINE',report_supports=['full','common across 2 parents + 2 v4 arms'],
        interpretations=[
            'The exact native API counterparts are mono_disps and cfg uncertainty_params.gamma_depth.',
            'CleanStatic is computed once from pre-final mono/VO/U snapshots; fallbacks follow the approved order.',
            'No added online or final clamp beyond the frozen native solver; an extra post-gauge clamp would break exact invariance.',
            'Gauge restore is completed inside backend before video save and filler.',
            'PRE_GPU_CODE_SEAL freezes code/tests before GPU; PRE_GT_SEAL freezes the complete outputs before any scorer adaptation.',
            'No predicted trajectory content, GT, or scorer source is read before the complete 16-run seal.',
            'GPU nondeterminism may differ despite identical online code/inputs; only post-seal comparisons may inspect states.',
            'No online DepthVideo.ba or droid_backends.ba function is replaced, including telemetry.',
            'Final-only C-call profiling observes the direct frozen cfg-to-native binding; original profiler is restored.',
            'User-provided root-cause explanations are hypotheses; a higher gamma does not structurally reintroduce eta at prior-active pixels.',
            'If all14 numeric gates clear, seal and report eligibility first; no unspecified Stage2C is executed.'])
    assert not (HERE/'PREREGISTRATION.json').exists()
    write(HERE/'PREREGISTRATION.json',prereg)
    # Freeze existing parents by bytes only, without opening pose arrays or metrics.
    parent=HERE.parent/'STAGE2A_BA_PRIOR_CANARY_20261202'
    complete=json.loads((parent/'MATRIX_COMPLETE.json').read_text())
    refs=[]
    for p in (parent/'received').glob('*'):
        if not (p/'DELIVERY_VERIFIED.json').exists():continue
        a=json.loads((p/'attempt.json').read_text())
        if a.get('status')!='COMPLETE' or a.get('arm') not in ('M3D_FocalFix','DA3_Direct'):continue
        files={str(q.relative_to(p)):dict(bytes=q.stat().st_size,sha256=sha(q)) for q in p.rglob('*')
               if q.is_file() and (q.suffix=='.npz' or q.name=='est_poses_full.txt')}
        refs.append(dict(sequence=a['sequence'],arm=a['arm'],directory=str(p),files=files))
    assert len(refs)==16,len(refs)
    write(HERE/'BASELINE_REFERENCES.json',dict(status='BYTE_HASH_ONLY_PRE_GT',runs=refs,
        parent_matrix_sha256=sha(parent/'MATRIX_COMPLETE.json'),GT_pose_read=False,
        predicted_trajectory_content_read=False))
    source={name:sha(HERE/'source_reference'/name) for name in
            ['src/depth_video.py','src/slam.py','src/backend.py','src/frontend.py']}
    code=f'''import pathlib,json,hashlib,shutil,subprocess,time
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
lock=json.loads((hist/'RUNTIME_SHA256.json').read_text())
bad=[r for r,h in lock.items() if hashlib.sha256((hist/r).read_bytes()).hexdigest()!=h]
assert not bad,bad
for r,h in {source!r}.items():assert hashlib.sha256((hist/'source'/r).read_bytes()).hexdigest()==h,r
extensions=[('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/source/DROID-W/droid_backends.cpython-310-x86_64-linux-gnu.so','6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e'),('/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/lib/python3.10/site-packages/lietorch_backends.cpython-310-x86_64-linux-gnu.so','dac095876a6661fdb88c1a914aed7ffe600c5f859a6ba2fec8f9bc6b4db289b5')]
for p,h in extensions:assert hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()==h
scratch=pathlib.Path({SCRATCH!r});data=pathlib.Path({REMOTE!r})
assert not scratch.exists() and not data.exists()
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip()
assert not compute
assert shutil.disk_usage('/root').free>2.7*1024**3
assert shutil.disk_usage(hist).free>10*1024**3
for p in [scratch/'runtime',scratch/'inputs',scratch/'upload',scratch/'tmp',data]:p.mkdir(parents=True,exist_ok=False)
print(json.dumps(dict(status='PASS',frozen_files=len(lock),frozen_mismatches=bad,extensions=extensions,
 host=subprocess.check_output(['hostname'],text=True).strip(),
 gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,memory.total,memory.used','--format=csv,noheader'],text=True),
 root_free=shutil.disk_usage(scratch).free,data_free=shutil.disk_usage(hist).free,
 shutdown_scheduled=pathlib.Path('/run/systemd/shutdown/scheduled').exists(),time=time.time())))
'''
    write(HERE/'PREPARATION_PREFLIGHT.json',json.loads(remote(code)))
    hashes={name:dict(bytes=(HERE/name).stat().st_size,sha256=sha(HERE/name)) for name in RUNTIME}
    archive=HERE/'runtime_package.tar'
    with tarfile.open(archive,'x') as out:
        for name in RUNTIME:out.add(HERE/name,arcname=name,recursive=False)
    transfer(archive,SCRATCH+'/upload/runtime_package.tar')
    code=f'''import pathlib,tarfile,hashlib,json,subprocess,os
root=pathlib.Path({SCRATCH!r});p=root/'upload/runtime_package.tar'
assert hashlib.sha256(p.read_bytes()).hexdigest()=={sha(archive)!r}
with tarfile.open(p) as t:
 for m in t.getmembers():assert m.name in {RUNTIME!r} and m.isfile()
 t.extractall(root/'runtime')
for name,row in {hashes!r}.items():
 q=root/'runtime'/name;assert q.stat().st_size==row['bytes'] and hashlib.sha256(q.read_bytes()).hexdigest()==row['sha256']
env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
test=subprocess.run([{PYTHON!r},str(root/'runtime/check_ba_cpu.py')],cwd=root/'runtime',env=env,capture_output=True,text=True)
assert test.returncode==0,test.stdout+test.stderr
print((root/'runtime/CPU_BA_CHECKS.json').read_text())
'''
    checks=json.loads(remote(code,timeout=180))
    assert checks['status']=='PASS' and not checks['CUDA_initialized']
    write(HERE/'CPU_BA_CHECKS_REMOTE.json',checks)
    write(HERE/'RUNTIME_DEPLOYMENT.json',dict(status='RUNTIME_VERIFIED',files=hashes,GT_pose_read=False))
    sealed={name:dict(bytes=(HERE/name).stat().st_size,sha256=sha(HERE/name)) for name in
            RUNTIME+['CPU_BA_CHECKS.json','CPU_BA_CHECKS_REMOTE.json','TASK_SPEC.md',
                     'BASELINE_REFERENCES.json','SOURCE_PROVENANCE.json','FROZEN_SCORER_SHA256.json',
                     'run_matrix.py','manage.py','prepare.py']}
    write(HERE/'PRE_GPU_CODE_SEAL.json',dict(status='LOCAL_REMOTE_CPU_PASS_CODE_FROZEN',
        files=sealed,time=time.time(),GT_pose_read=False,scorer_source_read=False,GPU_started=False))
    print('V4_READY_GPU_LOCAL_REMOTE_CPU_PASS',checks['count'],flush=True)


if __name__=='__main__':main()
