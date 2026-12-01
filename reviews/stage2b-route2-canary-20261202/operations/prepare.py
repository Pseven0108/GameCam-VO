"""Freeze this approved canary and deploy only isolated task-owned runtime."""
import hashlib
import json
import tarfile
import time
from pathlib import Path
from control import HERE, REMOTE, remote, transfer, write

SCRATCH='/root/STAGE2B_ROUTE2_CANARY_20261202_scratch'
RUNTIME=['launch.py','run_one_remote.py','observer.py','ba_adapter.py',
         'prior_adapter.py','frozen_launcher.py','gt_guard.py',
         'INPUTS_FROZEN.json','K_CORRECTION_PRE_GPU.json','GEOMETRY_SUPPORT.json']


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    assert json.loads((HERE/'CPU_BA_CHECKS.json').read_text())['status']=='PASS'
    prereg=dict(status='FROZEN_PRE_GPU',created_unix=time.time(),seed=43,total_runs=24,
        sequences=['train_034_00956-01019','bonn_crowd','walking_xyz','downtown1','downtown3',
                   'train_004_01658-01721','train_010_00245-00308','train_031_00042-00105'],
        arms=['R2_M3D_PixelFinal','R2_DA3_PixelFinal','R2_DA3_ScaleTether'],
        prior_source=dict(R2_M3D_PixelFinal='M3D_FocalFix',R2_DA3_PixelFinal='DA3_Direct',R2_DA3_ScaleTether='DA3_Direct'),
        reuse_baselines=True,stage2c_authorized=False,
        constants=dict(max_mono_disp=5.,min_geometry_disp=1e-4,max_geometry_disp=50.,
            flow_mean_min=.05,settled_BA_calls=2,conflict_min_frames=3,log_conflict=.5,
            sky_geometry_max=.025,sky_mono_ratio=1.5,static_weight_min=.5,
            tether_min_frames=12,tether_min_inliers=64,tether_ratio_min=.4,
            tether_ratio_max=2.5,lambda_metric=.20,tether_exponent=.80,
            final_gamma_depth_max=.002),
        interpretations=[
            's_ema has no numerical EMA coefficient in the supplied specification: inherit the latest valid causal scale, without introducing smoothing.',
            'Settled frames with fewer than64 inliers use1.0; warmup frames inherit the latest valid scale or1.0.',
            'BA steps count completed non-motion-only BA calls, not internal CUDA iterations; timestamp keys round to6 decimal places.',
            'W and U flags remain exactly stage-specific native settings; Final BA native enable_update_uncer remainsFalse.',
            'The existing frozen prior adapter is copied byte-for-byte; only the BA prior argument is filtered.',
            'No GT, predicted pose arrays, trajectory text or independent scoring code is semantically read before the matrix-wide seal. Byte hashing for seals and frozen source identity is permitted.',
            'Native core imports/output writers are retained; RGB_NoPose plus read audit guard prevents GT evaluation.',
            'Smoke is the first of24 planned runs, not an extra baseline or an unreported trial.'],
        smoke=dict(sequence='train_034_00956-01019',arm='R2_M3D_PixelFinal',
            no_CUDA_errors=True,no_NaNs=True,nontrivial_mask=True,
            final_over_pre_median_ratio_range=[.90,1.15],
            on_failure='Stop; preserve evidence. Do not tune against GT.'),
        gates=dict(bonn_final_se3_max_m=.024,real_se3_and_sim3_max_regression_fraction=.05,
            downtown1_final_se3_max_m=.45,downtown3_final_se3_max_m=.32,
            walking_final_se3_max_m=.024,snow_and_night_final_pre_disp_ratio_range=[.85,1.15],
            VIPER_qualitative='Report per-sequence SE3 and abs(log(alignment_scale)) changes; material improvement is an empirical claim, not automatic stage authorization.'),
        input_manifest_sha256=sha(HERE/'INPUTS_FROZEN.json'),
        task_spec_sha256=sha(HERE/'task_spec.txt'),
        unchanged_prior_adapter_sha256=sha(HERE/'prior_adapter.py'),
        GT_pose_read=False)
    assert prereg['unchanged_prior_adapter_sha256']==sha(HERE.parent/'STAGE2A_BA_PRIOR_CANARY_20261202/prior_adapter.py')
    path=HERE/'PREREGISTRATION.json';assert not path.exists();write(path,prereg)
    runtime=RUNTIME+['PREREGISTRATION.json']
    hashes={name:dict(bytes=(HERE/name).stat().st_size,sha256=sha(HERE/name)) for name in runtime}
    code=f'''import pathlib,json,hashlib,shutil,subprocess
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
lock=json.loads((hist/'RUNTIME_SHA256.json').read_text());mismatch=[]
for rel,h in lock.items():
 p=hist/rel
 if hashlib.sha256(p.read_bytes()).hexdigest()!=h:mismatch.append(rel)
assert not mismatch,mismatch
scratch=pathlib.Path({SCRATCH!r});data=pathlib.Path({REMOTE!r})
assert not scratch.exists() and not data.exists()
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,memory.total,memory.used,memory.free','--format=csv'],text=True)
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader'],text=True).strip()
assert not compute
assert shutil.disk_usage('/root').free>2.7*1024**3
assert shutil.disk_usage(hist).free>10*1024**3
for p in [scratch/'runtime',scratch/'inputs',scratch/'upload',scratch/'tmp',data]:p.mkdir(parents=True,exist_ok=False)
print(json.dumps(dict(source_checked=len(lock),source_mismatches=mismatch,gpu=gpu,compute=compute,root_free=shutil.disk_usage(scratch).free,data_free=shutil.disk_usage(data).free)))
'''
    preflight=json.loads(remote(code));write(HERE/'PREPARATION_PREFLIGHT.json',preflight)
    archive=HERE/'runtime_package.tar'
    with tarfile.open(archive,'x') as out:
        for name in runtime:out.add(HERE/name,arcname=name,recursive=False)
    transfer(archive,SCRATCH+'/upload/runtime_package.tar')
    code=f'''import pathlib,tarfile,hashlib,json
root=pathlib.Path({SCRATCH!r});p=root/'upload/runtime_package.tar'
assert hashlib.sha256(p.read_bytes()).hexdigest()=={sha(archive)!r}
with tarfile.open(p) as t:
 for m in t.getmembers():assert m.name in {runtime!r} and m.isfile()
 t.extractall(root/'runtime')
expected={hashes!r}
for name,row in expected.items():
 p=root/'runtime'/name;assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
print(json.dumps(dict(status='RUNTIME_VERIFIED',files=expected,GT_pose_read=False)))
'''
    deploy=json.loads(remote(code));write(HERE/'RUNTIME_DEPLOYMENT.json',deploy)
    print('PREPARED',preflight['source_checked'],'frozen source files;',len(hashes),'runtime files',flush=True)


if __name__=='__main__':main()
