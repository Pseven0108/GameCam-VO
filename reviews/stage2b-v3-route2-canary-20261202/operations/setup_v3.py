"""Reuse frozen I/O and transport; never read or adapt a scorer pre-seal."""
import hashlib
import json
import shutil
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'STAGE2B_V2_ROUTE2_CANARY_20261202'
ARMS = ['R2v3_M3D_CleanPass1_FreePass2Gauge', 'R2v3_M3D_CleanMicroTail']


def main():
    assert not (HERE / 'PREREGISTRATION.json').exists()
    copied = {}
    for name in ['INPUTS_FROZEN.json','K_CORRECTION_PRE_GPU.json','GEOMETRY_SUPPORT.json',
                 'prior_adapter.py','frozen_launcher.py','gt_guard.py']:
        shutil.copyfile(OLD / name, HERE / name)
        copied[name] = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
    for rel in ['src/depth_video.py','src/slam.py','src/backend.py','src/frontend.py']:
        dest = HERE / 'source_reference' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(OLD / 'source_reference' / rel, dest)
    for name in ['control.py','launch.py','run_one_remote.py','observer.py','manage.py','run_matrix.py',
                 'audit_frozen_runtime.py','finalize_prediction_seal.py']:
        text = (OLD / name).read_text(encoding='utf-8').replace(OLD.name, HERE.name)
        text = text.replace("'30999'", "'30283'")
        if name == 'launch.py':
            text = text.replace("choices=['R2v2_M3D_PostInitMaskFinal','R2v2_DA3_PostInitMaskFinal','R2v2_M3D_FinalOnly']", 'choices='+repr(ARMS))
            text = text.replace("prior_arm='M3D_FocalFix' if a.arm in ('R2v2_M3D_FinalOnly','R2v2_M3D_PostInitMaskFinal') else 'DA3_Direct'", "prior_arm='M3D_FocalFix'")
        if name == 'observer.py':
            text = text.replace('ROUTE2_PIXEL_FILTER', 'NATIVE_M3D_ONLINE_FINAL_ONLY_V3')
            text = text.replace("        if phase[0]=='FINAL_GLOBAL_BA' and not v.metric_depth_reg:raise RuntimeError('Route2 Final BA prior-on contract violated')\n", '')
            # Observational wrappers only: no assignment to solver coefficients.
            text = text.replace("        params['gamma_depth']=effective;context['cuda_expected']=dict(gamma_prior=prior,gamma_depth=effective)",
                                "        context['cuda_expected']=dict(gamma_prior=prior,gamma_depth=effective)")
            text = text.replace("        finally:params['gamma_depth']=base;context.pop('cuda_expected',None)",
                                "        finally:context.pop('cuda_expected',None)")
            text = text.replace("final_pass=context.get('final_pass'),alpha_prior=alpha,", "final_pass=context.get('final_pass'),route2_stats=context.get('route2_stats'),alpha_prior=alpha,")
        if name == 'manage.py':
            text = text.replace("('R2v2_M3D_PostInitMaskFinal','R2v2_DA3_PostInitMaskFinal','R2v2_M3D_FinalOnly')", repr(tuple(ARMS)))
            text = text.replace("['R2v2_M3D_PostInitMaskFinal','R2v2_DA3_PostInitMaskFinal','R2v2_M3D_FinalOnly']", repr(ARMS))
        if name in ('run_matrix.py','finalize_prediction_seal.py'):
            text = text.replace('24','16').replace('all24','all16').replace('ALL24','ALL16').replace('ALL_24','ALL_16')
        if name == 'run_matrix.py':
            start = text.index('ARMS='); end = text.index('\n', start)
            text = text[:start]+'ARMS='+repr(ARMS)+text[end:]
            text = text.replace('R2v2_M3D_PostInitMaskFinal', ARMS[0])
        if name == 'run_one_remote.py':
            text = text.replace("choices=['R2v2_M3D_PostInitMaskFinal','R2v2_DA3_PostInitMaskFinal','R2v2_M3D_FinalOnly']", 'choices='+repr(ARMS))
        (HERE / name).write_text(text, encoding='utf-8', newline='\n')
    scorers = {}
    for base, name in [(OLD, 'score_stage2bv2.py'),
                       (HERE.parent / 'STAGE2A_BA_PRIOR_CANARY_20261202', 'score_stage2a.py')]:
        path = base / name
        scorers[str(path)] = dict(bytes=path.stat().st_size,
                                  sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (HERE / 'FROZEN_SCORER_SHA256.json').write_text(json.dumps(dict(
        status='BYTE_HASH_ONLY_PRE_GT', files=scorers, scorer_source_semantically_read=False), indent=2))
    (HERE / 'SOURCE_PROVENANCE.json').write_text(json.dumps(dict(
        unchanged_assets=copied, previous_runtime=str(OLD),
        API_mapping=dict(disps_sens='mono_disps', gamma_metric_depth="cfg.tracking.uncertainty_params.gamma_depth"),
        algorithm_patch_scope='SLAM.backend only; no online DepthVideo.ba/CUDA dispatch override'), indent=2))
    (HERE / 'POWER_POLICY_OVERRIDE.json').write_text(json.dumps(dict(
        policy='KEEP_REMOTE_ONLINE', shutdown_after_experiment=False,
        supersedes='All earlier shutdown-after-completion requests',
        authorization='Latest user instruction and v3 task: keep cloned remote instance online',
        created_unix=time.time()), indent=2))
    print('V3_WRAPPERS_CREATED_NO_SCORER_OR_GT_READ')


if __name__ == '__main__':
    main()
