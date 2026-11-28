"""Assemble a complete local review; deliberately contains no publish/delete step."""
import csv
import datetime
import hashlib
import json
import pathlib
import shutil
import zipfile

ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
ARMS=['BASE','A5','CONSISTENCY_A5','UNIFORM_A5']

def sha(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024**2),b''):h.update(chunk)
    return h.hexdigest()

def copy_file(source,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,dest)

def main():
    results=json.loads((TASK/'evaluation/RESULTS.json').read_text())
    validation=json.loads((TASK/'reports/FINAL_VALIDATION.json').read_text())
    rows={r['arm']:r for r in results['results']}
    decision=results['decision'];candidate=rows['CONSISTENCY_A5'];a5=rows['A5'];uniform=rows['UNIFORM_A5']
    review=ROOT/'deliveries/GAMECAM_LOCAL_MPSFM_CONSISTENCY_PILOT_REVIEW'
    review.mkdir(exist_ok=False)
    for folder in ['scripts','src','tests','configs','reports','evaluation']:
        for p in (TASK/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
                copy_file(p,review/'candidate'/p.relative_to(TASK))
    for p in (TASK/'outputs').rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
            copy_file(p,review/'candidate'/p.relative_to(TASK))
    for p in (ROOT/'source_reference').rglob('*'):
        if p.is_file():copy_file(p,review/'source_reference'/p.relative_to(ROOT/'source_reference'))
    # Only the frozen model source tree, never weights or installed binaries.
    for p in (ROOT/'upstream/DROID-W').rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.so','.pth','.pt','.bin'}:
            copy_file(p,review/'frozen_droid_w_source'/p.relative_to(ROOT/'upstream/DROID-W'))
    for name in ['droid.cpp','droid_kernels.cu']:
        copy_file(ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/toolchain/native_api_compat'/name,
            review/'reused_a5_extension_source'/name)
    copy_file(ROOT/'README.md',review/'PROJECT_README.md')
    manifest=TASK/'data/train_004_01658-01721/INPUT_MANIFEST.json'
    copy_file(manifest,review/'data_identity/INPUT_MANIFEST.json')
    table='\n'.join(f"| {arm} | {rows[arm]['ate_sim3_rmse']:.6f} | {rows[arm]['ate_se3_rmse']:.6f} | {rows[arm]['raw_path_ratio']:.6f} | {rows[arm]['rpe15_rotation_rmse_deg']:.6f} | {rows[arm]['keyframes']} |" for arm in ARMS)
    improvement=100*(candidate['ate_sim3_rmse']/a5['ate_sim3_rmse']-1)
    versus_uniform=100*(candidate['ate_sim3_rmse']/uniform['ate_sim3_rmse']-1)
    report=f'''# Local MP-SfM-inspired cross-view prior consistency pilot

Decision: **{decision['conclusion']}**. All four first-attempt local GPU runs completed 64/64 poses. This is one existing Train development window and one seed, not a formal improvement certificate.

## Direct results

| Arm | Sim3 ATE RMSE | SE3 ATE RMSE | Raw path / GT path | RPE15 rotation (deg) | Keyframes |
| --- | ---: | ---: | ---: | ---: | ---: |
{table}

Distances are VIPER game units; independent physical metre accuracy is not established. Each complete trajectory has one global Sim3 fit; RPE pairs are never separately rescaled. Lower ATE/RPE is better; a path ratio close to1 only describes path length, not trajectory correctness.

CONSISTENCY_A5 Sim3 ATE change vs A5: {improvement:+.3f}%. Change vs UNIFORM_A5: {versus_uniform:+.3f}%. Negative changes indicate lower error. All secondary metrics and all four outcomes remain in FOUR_ARM_METRICS.csv.

SE3 ATE is slightly worse than A5 (1.837410 vs1.821102, about0.9%); raw path ratio is also marginally farther from1. RPE1/15 translation and RPE15 rotation are lower. This is not an across-all-metrics win. All four runs retained the exact same52 RGB keyframe identities, not merely the same count.

Historical local A5 controls scored0.759294 and0.759441; the current A5 is0.775620. Those are separate pilot results, not prespecified independent repeats of this candidate. This material variation prevents treating the current3.42% /1.71% differences as a stable or statistically established benefit. Their cause is not fully isolated; it must not be assigned solely to atomic reductions. The preregistered PROMISING_LOCAL_ONLY label means only that a separately approved replication may be justified, and never authorizes production promotion.

## What was tested

BASE used the installed original local DROID-W extension. A5 used the existing cached Native Confidence/Flip TTA strength. CONSISTENCY_A5 multiplied A5 by a conservative cross-view gate; UNIFORM_A5 multiplied A5 by one scalar per source frame, preserving A5's pre-existing spatial pattern. This uniform arm is a new local comparator, not the remote formal A7 arm.

Only Frontend main-loop Local BA was changed, including its predecision and retained-keyframe calls. Native initialization, second initialization, final BA and filler were left active and unchanged. Metric3D targets, native geometric weights, U updates, graph construction, keyframe selection rules and optimizer parameters were not replaced. The selected gate was held fixed during the two native inner BA iterations.

The candidate uses existing graph links to at most two strictly earlier frames within15 RGB frames. It projects the current geometric disparity into the earlier frames, excludes out-of-view, occluded and >10% geometry-inconsistent evidence, then compares the ratios of metric-prior disparity to geometric disparity. A >20% ratio disagreement in both earlier views sets g=0.5; missing/ambiguous evidence sets g=1. These thresholds were frozen before outcomes, with no tuning/retry.

This is a heuristic concept transfer from MP-SfM occlusion-aware depth consistency. It is not an exact reproduction of the paper's calibrated covariance consistency test, log-depth bundle adjustment, or full SfM pipeline. The paper's conflict-fraction threshold is not claimed as our per-pixel relative-error threshold.

## Matching contract and limits

For each source frame on the exact same BA input, m=(mono_disps>0), a=A5, s=sum(m*a*g)/sum(m*a). The spatial counterfactual is a*g and uniform is a*s. Empty/zero mass uses s=1. Both maps were computed and saved before the chosen native call.

Independent CPU validation passed {results['independent_mass_checks']} per-source same-state comparisons. The tolerance was2e-6 relative mass, declared before GPU runs. Matching holds inside each actual run's own state; different runs can develop different poses, U and keyframes. This is a total-frontend comparison, not fixed-state causal isolation.

The prior term uses C=Cg+m*a_total*alpha+(1-m*a_total)*eta and b=bg-m*a_total*alpha*(d-dm), alpha=0.01. Matching unweighted prior mass does not match eta-weighted curvature, residual RHS, or complete objective energy. Spatial allocation can therefore change both prior and eta effects; this experiment cannot attribute a result to corrected pixel-depth accuracy alone.

Cross-view attenuated pixel-visit fractions: spatial arm {candidate['attenuated_visit_fraction']:.6%}, uniform arm's own counterfactual {uniform['attenuated_visit_fraction']:.6%}. Mean retained prior mass relative to A5: {candidate['counterfactual_relative_prior_mass']:.6f} / {uniform['counterfactual_relative_prior_mass']:.6f}. Repeated BA pixel visits are diagnostic counts, not independent experiment samples.

## Validation and protection

- CPU synthetic projection, gauge, occlusion, matching and adapter tests:44/44 PASS.
- Frozen upstream Git blobs: {validation['upstream_git_blobs']} checked; shared weights:{validation['shared_weights']} unchanged.
- Protected existing files:{validation['protected_files']} unchanged. Frozen runtime files:{validation['frozen_runtime_files']} unchanged.
- Same-state native/A5 endpoint checks:{validation['endpoint_comparisons']} tolerance comparisons passed, live tensors/RNG unchanged. Native U floating reductions are not guaranteed bitwise deterministic.
- Established offline scorer comparisons:{len(validation['metric_comparisons'])} passed. Native YAMLs agree except output paths.
- Four new full local runs, zero retries, no new Metric3D/FiT3D prior forwards, no CUDA compilation. The native tracking network did run.
- No SSH connection, no remote file/process change, no shutdown/restart, no visibility/Git change or GitHub publication.

## Local protocol and research limits

VIPER Train Day004 RGB1658-1721, Camera=RGB-1,64 frames,640x360,stride1,seed43. RTX5060, WSL Torch2.7.1/cu128, native single-process Tracker and buffer96 with no capacity event. Cached original Metric3D/FiT3D results use the previously documented local SDPA backend. These common local deviations are not equivalent to remote buffer500/multiprocess/formal results. Live visualization was not started.

One short Train window cannot establish generalization or significance. Native U atomic reductions permit small repeat differences. Occlusion and current-map checks are self-consistency tests, not independent depth GT. Full BA projection inputs were not stored at every call; saved maps and decision receipts support mass/causality audits, while projection correctness has synthetic CPU coverage. No claim that a rejected pixel is truly wrong is made.

Frozen protocol field naming clarification: new_model_forwards=0 refers to cached prior/feature models, not the tracking network. minimum_past_agreements=2 names agreement of the two *conflict votes*, meaning both earlier views must disagree with the source prior ratio. The exact executable criterion is n>=2 and bad>=2. These are documentation clarifications, not post-outcome algorithm changes; the frozen JSON is preserved byte-for-byte.

## Next decision

No production integration is performed. If this window is promising, a separately frozen held-out, paired multi-window/seed study is still required. Otherwise preserve this negative/neutral result and do not expand this module or tune its thresholds on the scored window. Remote experiments remain untouched.

## Review contents

Start with this report, PROTOCOL.md, candidate/evaluation/FOUR_ARM_METRICS.csv, SAME_STATE_MASS_MATCH_CHECKS.csv, and FINAL_VALIDATION.json. All raw run logs, exported trajectories, native states, per-call gate maps, frozen runtime snapshots, source and CPU tests are included. Raw JPEG datasets, original camera GT files, weights and compiled environments are excluded; their identities/paths are retained for authorized reproduction.
'''
    (review/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    (TASK/'reports/FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text())
    (review/'PROTOCOL.md').write_text('# Frozen protocol V2\n\n```json\n'+json.dumps(protocol,indent=2,ensure_ascii=False)+'\n```\n',encoding='utf-8')
    math_text='''# Mathematical and evidence contract

With world-to-camera T_i,T_j, p_i=[(x-cx)/fx,(y-cy)/fy,1], geometric disparity d_i:
v_j=R_ji*p_i+t_ji*d_i, d_projected=d_i/v_j.z, uv_j=project(v_j).
Compare e=abs(log(dm_i/d_i)-log(sample(dm_j)/d_projected)).
A common monocular map scale (translations multiplied by s and geometric disparity divided by s) cancels in e and preserves projection; metric priors remain unchanged.

Occlusion: projected disparity<sample(geometric target disparity)/1.05.
Geometry ambiguity: abs(log(projected/target geometric disparity))>log1.10.
Only comparable observations can count as a prior-ratio conflict (e>log1.20).
Two nearest strictly past linked views within15 input timestamps must both conflict. Then g=.5, otherwise1.

The gate is a consistency heuristic with numerical and self-feedback limitations. It does not identify which frame's prior is wrong, does not estimate metric-depth variance, and does not classify dynamic objects.

Uniform control: a_uniform=a_A5*s with s=sum(m*a_A5*g)/sum(m*a_A5), preserving A5 spatial ordering. Only own-state source-prior mass is matched. Eta-weighted curvature and residual energy are intentionally not falsely claimed equal.
'''
    (review/'MATHEMATICAL_CONTRACT.md').write_text(math_text,encoding='utf-8')
    (review/'SOURCE_PROVENANCE.md').write_text('''# Primary references

- DROID-W frozen commit:c3414af6047d06bafc1a6645d09f23247f3b2cdc. Git blob verification and checkpoint hashes: candidate/reports/SOURCE_AND_ASSET_AUDIT_V2.json.
- MP-SfM official source, fixed commit fa49640862391437865b2fd89ca3db3e6948b63b:
  https://github.com/cvg/mpsfm/blob/fa49640862391437865b2fd89ca3db3e6948b63b/mpsfm/sfm/mapper/depthconsistency.py
- MP-SfM paper, CVPR2025: https://openaccess.thecvf.com/content/CVPR2025/papers/Pataki_MP-SfM_Monocular_Surface_Priors_for_Robust_Structure-from-Motion_CVPR_2025_paper.pdf

Only the occlusion-aware consistency idea is adapted. Local formulas, thresholds, soft gate and mass-matched comparator are our declared experimental implementation. A5 extension source is copied for review; its installed binary is reused read-only and identified by SHA256, not bundled.
''',encoding='utf-8')
    index=[]
    for p in sorted(review.rglob('*')):
        if p.is_file():index.append(dict(path=p.relative_to(review).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    with (review/'SHA256_MANIFEST.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(index)
    archive=ROOT/'deliveries/GAMECAM_LOCAL_MPSFM_CONSISTENCY_PILOT_REVIEW.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(review.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(review).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise RuntimeError('Review ZIP CRC failed')
        for row in index:
            if hashlib.sha256(z.read(row['path'])).hexdigest()!=row['sha256']:raise RuntimeError('Internal archive SHA mismatch')
        members=len(z.namelist())
    digest=sha(archive)
    archive.with_suffix('.zip.sha256').write_text(digest+'  '+archive.name+'\n')
    receipt=dict(archive=str(archive),sha256=digest,bytes=archive.stat().st_size,members=members,
        internal_sha256_checked=len(index),crc_pass=True,published=False,local_zip_deleted=False)
    (ROOT/'deliveries/DELIVERY_VERIFICATION.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))

if __name__=='__main__':main()
