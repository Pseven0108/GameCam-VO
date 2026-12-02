"""Prepare v4 wrappers using source and byte hashes only; never read trajectories."""
import hashlib
import json
import shutil
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'STAGE2B_V3_ROUTE2_CANARY_20261202'
ARMS=['R2v4_M3D_SafeP1_Free12Gauge','R2v4_M3D_WarmP1_DualFreeGauge']


def main():
    assert not (HERE/'control.py').exists()
    immutable=['INPUTS_FROZEN.json','K_CORRECTION_PRE_GPU.json','GEOMETRY_SUPPORT.json',
               'prior_adapter.py','frozen_launcher.py','gt_guard.py']
    for name in immutable:shutil.copyfile(OLD/name,HERE/name)
    for name in ['control.py','launch.py','run_one_remote.py','observer.py','manage.py',
                 'run_matrix.py','audit_frozen_runtime.py','finalize_prediction_seal.py',
                 'prepare.py','check_ba_cpu.py']:
        code=(OLD/name).read_text(encoding='utf-8').replace(OLD.name,HERE.name)
        code=code.replace('R2v3_M3D_CleanPass1_FreePass2Gauge',ARMS[0])
        code=code.replace('R2v3_M3D_CleanMicroTail',ARMS[1])
        (HERE/name).write_text(code,encoding='utf-8',newline='\n')
    for rel in ['src/depth_video.py','src/slam.py','src/backend.py','src/frontend.py']:
        path=HERE/'source_reference'/rel;path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(OLD/'source_reference'/rel,path)
    code=(OLD/'ba_adapter.py').read_text(encoding='utf-8')
    clean=code[code.index('def clean_static('):code.index('def micro_tail_mask(')].replace('<= 0.50','<= 1.25')
    gauge=code[code.index('def restore_similarity('):code.index('def make_backend(')].replace('.clamp(0.1, 10.0)','.clamp(0.05, 20.0)')
    prefix='"""V4 final-only adapter; native BA and CUDA entry points are never replaced."""\nimport sys\nimport torch\nfrom final_telemetry import FinalKernelObserver\n\n'
    prefix+='ARMS='+repr(tuple(ARMS))+'\n'
    prefix+='SCHEDULES={ARMS[0]:(7,[12]),ARMS[1]:(4,[7,12])}\n\n'
    (HERE/'ba_adapter.py').write_text(prefix+clean+gauge,encoding='utf-8',newline='\n')
    hashes={}
    for name in ['score_stage2bv3.py','report_stage2bv3.py']:
        path=OLD/name
        hashes[str(path)]=dict(bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (HERE/'FROZEN_SCORER_SHA256.json').write_text(json.dumps(dict(status='BYTE_HASH_ONLY_PRE_GT',files=hashes,
        scorer_source_semantically_read=False),indent=2),encoding='utf-8')
    (HERE/'SOURCE_PROVENANCE.json').write_text(json.dumps(dict(
        unchanged_assets={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in immutable},
        engineering_source=str(OLD),scientific_parent='M3D_FocalFix',
        algorithm_scope='SLAM.backend only',no_online_BA_or_CUDA_replacements=True),indent=2),encoding='utf-8')
    (HERE/'POWER_POLICY_OVERRIDE.json').write_text(json.dumps(dict(policy='KEEP_REMOTE_ONLINE',
        shutdown_after_experiment=False,instance_destruction_authorized=False,
        authorization='Explicit Stage2B-v4 instruction: never shut down or destroy the instance',
        created_unix=time.time()),indent=2),encoding='utf-8')
    print('V4_WRAPPERS_CREATED_NO_GT_OR_SCORED_TRAJECTORY_READ')


if __name__=='__main__':main()
