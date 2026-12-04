"""Build a hash-verified stage review without dense tensors or GT poses."""
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
from control import HERE,write
from workflow_protocol import B2,B1E_TASK,PHASE,NEW_COUNT,CANDIDATE_COUNT,HISTORY_COUNT

NAME='stage-b2-standard-robustness-20261204' if B2 else 'stage-b1e-consensus-gauge-20261204'
ZIP='GAMECAM_STAGE_B2_STANDARD_ROBUSTNESS_REVIEW.zip' if B2 else 'GAMECAM_STAGE_B1E_CONSENSUS_GAUGE_REVIEW.zip'
PREFIX='review-packages/'+NAME+'/'
OUT=HERE.parent.parent/'experiments'/HERE.name/'reviews'/NAME
DELIVERY=HERE/'review_delivery'

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)

def main():
    assert json.loads((HERE/'scoring/SCORING_COMPLETE.json').read_text(encoding='utf-8'))['status']=='COMPLETE'
    assert json.loads((HERE/'POST_SEAL_INTEGRITY_VERIFICATION.json').read_text(encoding='utf-8'))['status']=='PASS'
    assert not OUT.exists(),'Preserve any existing review directory'
    OUT.mkdir(parents=True)
    evidence=['FINAL_REVIEW.md','TASK_SPEC.md','PREREGISTRATION.json','MATRIX_COMPLETE.json','PRE_GT_SEAL.json',
        'PRE_GPU_CODE_SEAL.json','PRE_MATRIX_SEAL.json','PROBE_REMOTE_CLEANUP.json','POST_SEAL_INTEGRITY_VERIFICATION.json','POWER_POLICY_OVERRIDE.json',
        'FROZEN_RUNTIME_SHA256.json','SOURCE_REFERENCE_SHA256.json','CPU_B1_CHECKS.json','CPU_B1_CHECKS_REMOTE.json','CPU_BA_CHECKS.json','CPU_BA_CHECKS_REMOTE.json','GPU_CONTRACT_PROBES_PASS.json',
        'STAGE2C_FINAL_FULL_CONTRACT.json','INPUTS_FROZEN.json','INPUT_PACKAGES.json','VENDORED_SOURCE_SHA256.json',
        'FROZEN_SCORE_REFERENCES.json','WORKFLOW_EXECUTION.json','ALGORITHM_SNAPSHOT.json','B2_STATUS.json','FROZEN_SCORER_SHA256.json','ADDITIONAL_FROZEN_SCORER_HASHES.json',
        'HISTORICAL_REFERENCES.json','SOURCE_ADMISSION_AUDIT.json','SOURCE_BEFORE_MATRIX_AUDIT.json',
        'SOURCE_FINAL_AUDIT.json','RUNTIME_DEPLOYMENT.json','REMOTE_INPUT_PACKAGES_VERIFIED.json']
    if B2:evidence.append('PHASE1_REUSE_ADMISSION.json')
    for name in evidence:copy(HERE/name,OUT/name)
    copy(HERE/'post_seal/POWER_POLICY_FINAL_CHECK.json',OUT/'POWER_POLICY_FINAL_CHECK.json')
    for name in ('ALGORITHM.diff','ALGORITHM_COMMITS.json'):copy(HERE/'post_seal'/name,OUT/'operations'/name)
    scripts=['online_prior.py','b1_depth_adapter.py','reliability.py','task011b_controller.py',
        'probe_contract.py','run_probe.py','verify_b1_seal.py','check_b1_cpu.py','depth_video_native.py',
        'io_utils.py','final_telemetry.py','prior_adapter.py','frozen_launcher.py','gt_guard.py','observer.py',
        'protocol.py','workflow_protocol.py','stage2c_protocol.py','launch.py','run_one_remote.py','validate_run.py',
        'control.py','manage.py','run_matrix.py','prepare_b1.py','preregister.py','score_pipeline.py','report_phase.py',
        'ba_adapter.py','check_ba_cpu.py','power_check.py','build_phase_review.py','admit_matrix.py','snapshot_git.py',
        'finish_pipeline.py']
    for name in scripts:copy(HERE/name,OUT/'operations'/name)
    for probe in json.loads((HERE/'GPU_CONTRACT_PROBES_PASS.json').read_text())['probes']:
        root=HERE/'probe_receipts'/probe['probe_id']
        for rel in probe['files']:
            src=root/rel
            if src.suffix.lower() in ('.json','.jsonl'):
                copy(src,OUT/'gpu_probes'/probe['probe_id']/rel)
    generated=HERE/'post_seal/evaluation_scripts'
    if generated.exists():
        for src in generated.glob('*.py'):copy(src,OUT/'operations'/src.name)
    control=OUT/'operations/control.py';original_sha=sha(control)
    text=control.read_text(encoding='utf-8')
    text=text.replace("HOST = '"+'root@sc01-'+'ssh.gpuhome.cc'+"'","HOST = '<redacted-remote-host>'")
    text=text.replace("KEY = r'"+r'C:\Users\Administrator\.ssh\id_ed25519_'+"rivermind_codex'","KEY = '<local-SSH-key-path>'")
    control.write_text(text,encoding='utf-8')
    write(OUT/'CODE_REDACTIONS.json',dict(file='operations/control.py',original_sha256=original_sha,
        public_sha256=sha(control),redactions=['live SSH endpoint','local SSH key path'],algorithm_changed=False))
    for src in (HERE/'source_reference').rglob('*'):
        if src.is_file() and src.suffix.lower() in ('.py','.yaml','.yml','.cpp','.cu','.h','.json'):
            copy(src,OUT/'source_reference'/src.relative_to(HERE/'source_reference'))
    metric_sources={
        HERE.parent/'CLEAN_LATEST_REALWORLD_E1_20261201/score_part2.py':'metrics_reference/score_part2.py',
        HERE.parent/'CLEAN_LATEST_REALWORLD_E1_20261201/evaluate_canary.py':'metrics_reference/evaluate_canary.py',
        Path('D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/candidate/src/evaluation.py'):'metrics_reference/viper_evaluation.py',
    }
    for name in ['__init__.py','evaluation.py','geometry.py','sync.py']:
        metric_sources[HERE.parent.parent/'gamecam_vo'/name]='metrics_reference/gamecam_vo/'+name
    for src,rel in metric_sources.items():copy(src,OUT/rel)
    for folder in ['scoring','figures','smoke_checks','transfer_receipts']:
        root=HERE/folder
        for src in root.rglob('*'):
            if not src.is_file() or src.name=='ALL_METRICS_CHECKPOINT.csv':continue
            assert src.suffix.lower() in ('.csv','.json','.txt','.png','.svg','.jsonl'),src
            copy(src,OUT/folder/src.relative_to(root))
    tel_names={'BA_CALLS.jsonl','ONLINE_BA_CALLS.jsonl','ONLINE_PASSTHROUGH.jsonl','ROUTE2_FILTER_STATS.jsonl','METRIC3D_FLIP_CONTRACT.jsonl','PARENT_FINAL_AUDIT.jsonl','ENTRY_POINT_IDENTITY.jsonl',
        'RUNTIME_IDENTITY.jsonl','SEED_CONFIG_RECEIPT.jsonl','DATASET_RECEIPT.jsonl','STORAGE_RECEIPT.jsonl',
        'OBSERVER_RECEIPT.json','NATIVE_PHASE_EVENTS.jsonl','CAUSAL_EVENTS.jsonl','INPUT_K.jsonl','DEPTH_PREDICTIONS.jsonl'}
    complete=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'));exclusions=[]
    for run in complete['runs']:
        root=Path(run['directory']);target=OUT/'runs'/root.name
        for name in ['attempt.json','config.yaml','SEALED_SHA256.json','DELIVERY_VERIFIED.json','resources.jsonl',
                     'REMOTE_SCRATCH_CLEANUP.json','REMOTE_DUPLICATE_CLEANUP.json']:
            src=root/name
            if src.exists():copy(src,target/name)
        for name in tel_names:
            src=root/'telemetry'/name
            if src.exists():copy(src,target/'telemetry'/name)
        for src in root.rglob('*.npz'):
            exclusions.append(dict(run=root.name,path=src.relative_to(root).as_posix(),bytes=src.stat().st_size,
                reason='Retained at sealed local source; no NPZ in compact review; original SHA in PRE_GT_SEAL and per-run seal'))
    write(OUT/'PACKAGE_EXCLUSIONS.json',dict(raw_RGB_included=False,raw_GT_pose_coordinates_included=False,
        model_weights_included=False,environment_binaries_included=False,dense_NPZ_included=False,
        live_SSH_endpoint_included=False,private_key_bytes_included=False,dense_outputs_retained_locally=exclusions,
        raw_stdout='Retained locally under original per-run seals; compact review carries telemetry and receipts',
        private_GT_cache='post_seal/gt_cache is excluded entirely'))
    if B2:
        earlier=HERE.parent/B1E_TASK
        for name in ('FINAL_REVIEW.md','PRE_GT_SEAL.json','PRE_MATRIX_SEAL.json',
                     'ALGORITHM_SNAPSHOT.json','POST_SEAL_INTEGRITY_VERIFICATION.json',
                     'scoring/ALL_SUPPORTS_METRICS.csv','scoring/B2_ADMISSION.json',
                     'scoring/STAGE2C_FINAL_FULL_CHECKLIST.csv','scoring/BONN_ONLINE_ADMISSION.csv',
                     'scoring/HISTORICAL_METRIC_REPRODUCTION_CHECK.json','scoring/ROUTE2_DIAGNOSTICS.csv'):
            copy(earlier/name,OUT/'phase1'/name)
    (OUT/'README.md').write_text(f'# Stage {PHASE} Consensus Gauge review\n\n'
        f'Read FINAL_REVIEW.md for the {NEW_COUNT} new GPU runs, {CANDIDATE_COUNT} evaluated candidate trajectories '
        f'and {HISTORY_COUNT} frozen historical trajectories. '
        'This archive includes trajectory metrics, RPE, support comparisons, telemetry, seals and source with the Final BA diff. '
        'Dense outputs and raw evidence remain at their sealed local locations.\n',encoding='utf-8')
    for source in [HERE.parent.parent/'LICENSE',HERE.parent.parent/'baselines/droid_w/upstream/LICENSE']:
        if source.is_file():copy(source,OUT/'licenses'/('GameCam-VO_LICENSE' if source.parent==HERE.parent.parent else 'DROID-W_LICENSE'))
    patterns=[rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}',
        rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',
        rb'(?i)[?&](?:access_token|X-Amz-Signature|X-Goog-Signature|token)=[A-Za-z0-9_%-]{16,}',
        rb'root@sc01-'+rb'ssh\.gpuhome\.cc',
        rb'C:\\Users\\Administrator\\\.ssh\\id_ed25519_'+rb'rivermind_codex']
    files=[]
    for p in sorted(OUT.rglob('*')):
        if not p.is_file():continue
        assert p.suffix.lower() not in ('.npz','.npy','.pth','.pt','.so','.dll','.tar','.gz','.tgz','.pyc')
        if p.suffix.lower()!='.png':
            blob=p.read_bytes();matches=[i for i,pat in enumerate(patterns) if re.search(pat,blob)]
            assert not matches,(str(p),matches)
        files.append(dict(path=p.relative_to(OUT).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    write(OUT/'PACKAGE_MANIFEST.json',dict(files=files,secret_matches=0,NPZ_files=0,raw_GT_coordinate_files=0))
    DELIVERY.mkdir(exist_ok=True);archive=DELIVERY/ZIP
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(OUT.rglob('*')):
            if p.is_file():z.write(p,arcname=NAME+'/'+p.relative_to(OUT).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in files:assert hashlib.sha256(z.read(NAME+'/'+row['path'])).hexdigest()==row['sha256']
    digest=sha(archive);checksum=DELIVERY/(ZIP+'.sha256');checksum.write_text(digest+'  '+ZIP+'\n',encoding='ascii')
    write(DELIVERY/'PACKAGE_VERIFICATION.json',dict(status='LOCAL_PACKAGE_PASS',archive=str(archive),
        expanded_directory=str(OUT),bytes=archive.stat().st_size,sha256=digest,CRC_pass=True,
        expanded_files=len(files)+1,manifest_files_verified=len(files),NPZ_files=0,raw_GT_coordinate_files=0,secret_matches=0))
    plan=[]
    sources=[(p,'reviews/'+NAME+'/'+p.relative_to(OUT).as_posix()) for p in sorted(OUT.rglob('*')) if p.is_file()]
    sources += [(archive,PREFIX+ZIP),(checksum,PREFIX+ZIP+'.sha256'),(DELIVERY/'PACKAGE_VERIFICATION.json',PREFIX+'PACKAGE_VERIFICATION.json')]
    for src,rel in sources:
        blob=src.read_bytes();plan.append(dict(local=str(src),path=rel,bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest(),git_sha=hashlib.sha1(b'blob '+str(len(blob)).encode()+b'\0'+blob).hexdigest()))
    write(DELIVERY/'PUBLICATION_PLAN.json',dict(repository='Pseven0108/GameCam-VO',branch='codex/'+NAME,files=plan,credentials_included=False))
    print('PIPELINE_PACKAGE_PASS',len(files)+1,'files',archive.stat().st_size,'bytes',digest,flush=True)

if __name__=='__main__':main()
