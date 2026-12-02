"""Create a privacy-audited review package from sealed Stage 2B-v4 evidence."""
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
import numpy as np
from control import HERE, write

NAME = 'stage2b-v4-route2-canary-20261202'
ZIP = 'GAMECAM_STAGE2B_V4_ROUTE2_CANARY_REVIEW.zip'
OUT = HERE.parent.parent / 'experiments' / HERE.name / 'reviews' / NAME


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def remove_ground_truth_coordinates(value):
    if isinstance(value, dict):
        for key in list(value):
            if key.lower() in {'gt_positions', 'ground_truth_positions', 'gt_poses', 'ground_truth_poses'}:
                del value[key]
            else:
                remove_ground_truth_coordinates(value[key])
    elif isinstance(value, list):
        for item in value:
            remove_ground_truth_coordinates(item)


def main():
    assert json.loads((HERE / 'REPORT_COMPLETE.json').read_text())['status'] == 'REPORT_CREATED'
    assert json.loads((HERE / 'scoring/SCORING_COMPLETE.json').read_text())['status'] == 'COMPLETE'
    assert json.loads((HERE / 'numerical_audit/TELEMETRY_AUDIT.json').read_text())['status'] == 'PASS'
    assert not OUT.exists(), 'Preserve any existing review packet'
    OUT.mkdir(parents=True)
    for name in [
        'FINAL_REVIEW.md', 'TASK_SPEC.md', 'PREREGISTRATION.json',
        'CPU_BA_CHECKS.json', 'CPU_BA_CHECKS_REMOTE.json', 'PREPARATION_PREFLIGHT.json',
        'RUNTIME_DEPLOYMENT.json', 'SOURCE_FINAL_AUDIT.json', 'SOURCE_POST_SEAL_AUDIT.json',
        'SOURCE_PROVENANCE.json', 'SMOKE_CHECK.json', 'PRE_GT_SEAL.json',
        'LOCAL_MATRIX_SEAL_VERIFIED.json', 'POST_SEAL_RECHECK.json', 'MATRIX_COMPLETE.json',
        'SCORER_ADAPTATION_AUDIT.json', 'POWER_POLICY_OVERRIDE.json', 'REPORT_COMPLETE.json',
        'INPUTS_FROZEN.json', 'FROZEN_SCORER_SHA256.json', 'BASELINE_REFERENCES.json', 'PRE_GPU_CODE_SEAL.json', 'POWER_POLICY_FINAL_CHECK.json', 'SCORING_PROTOCOL_RECHECK.json', 'KERNEL_DAMPING_READONLY.json',
    ]:
        copy(HERE / name, OUT / name)
    for name in [
        'launch.py', 'run_one_remote.py', 'prior_adapter.py', 'observer.py', 'ba_adapter.py', 'final_telemetry.py', 'validate_run.py', 'analyze_mask_coverage.py',
        'gt_guard.py', 'frozen_launcher.py', 'check_ba_cpu.py', 'audit_telemetry.py',
        'finalize_prediction_seal.py', 'score_stage2bv4.py', 'report_stage2bv4.py',
        'control.py', 'manage.py', 'run_matrix.py', 'build_review_v4.py', 'prepare.py', 'setup_v4.py',
    ]:
        copy(HERE / name, OUT / 'operations' / name)
    for src in (HERE / 'source_reference').rglob('*.py'):
        copy(src, OUT / 'source_reference' / src.relative_to(HERE / 'source_reference'))
    metric_sources=json.loads((HERE/'SCORING_PROTOCOL_RECHECK.json').read_text())['current_metric_dependencies']
    for name,expected_hash in metric_sources.items():
        src=Path(name)
        assert sha(src)==expected_hash
        copy(src,OUT/'metrics_reference'/src.name)
    # Public source is useful for review, but remove the live SSH endpoint and key path.
    control = (OUT / 'operations/control.py').read_text(encoding='utf-8')
    control = control.replace("HOST = '" + 'root@sc01-' + 'ssh.gpuhome.cc' + "'",
                              "HOST = '<redacted-remote-host>'")
    control = control.replace("KEY = r'" + r'C:\Users\Administrator\.ssh\id_ed25519_' +
                              'rivermind_codex' + "'",
                              "KEY = '<local-SSH-key-path>'")
    (OUT / 'operations/control.py').write_text(control, encoding='utf-8')

    for folder in ['scoring', 'figures', 'numerical_audit', 'transfer_receipts']:
        src_root = HERE / folder
        if not src_root.exists():
            continue
        for src in src_root.rglob('*'):
            if not src.is_file():
                continue
            dst = OUT / folder / src.relative_to(src_root)
            if src.name == 'ALIGNMENT_DETAILS.json':
                data = json.loads(src.read_text(encoding='utf-8'))
                remove_ground_truth_coordinates(data)
                write(dst, data)
            else:
                copy(src, dst)

    exclusions = []
    for run in sorted((HERE / 'received').glob('*')):
        if not (run / 'DELIVERY_VERIFIED.json').is_file():
            continue
        attempt = json.loads((run / 'attempt.json').read_text(encoding='utf-8'))
        assert attempt['status'] == 'COMPLETE' and attempt['seed'] == 43
        target = OUT / 'runs' / run.name
        for src in run.rglob('*'):
            if src.is_file() and src.suffix in ('.json', '.jsonl', '.log', '.txt', '.yaml'):
                copy(src, target / src.relative_to(run))
        for name in ['causal_emissions.npz', 'causal_updates.npz']:
            copy(run / 'telemetry' / name, target / 'telemetry' / name)
        videos = list(run.glob('outputs/*/video.npz'))
        assert len(videos) == 1
        with np.load(videos[0], allow_pickle=False) as archive:
            keys = ['timestamps', 'tum_poses', 'poses', 'intrinsics']
            assert all(key in archive.files for key in keys)
            dst = target / 'video_pose_core.npz'
            dst.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(dst, **{key: archive[key] for key in keys})
        for src in run.rglob('*.npz'):
            if src.name not in ['causal_emissions.npz', 'causal_updates.npz']:
                exclusions.append(dict(path=src.relative_to(HERE).as_posix(), bytes=src.stat().st_size,
                    sha256=sha(src), reason='Dense priors/maps/state retained locally; sealed hash plus pose-only export provided'))
    write(OUT / 'PACKAGE_EXCLUSIONS.json', dict(
        raw_RGB_included=False, raw_GT_pose_data_included=False, model_weights_included=False,
        environment_binaries_included=False, private_key_bytes_included=False,
        live_remote_host_included=False, dense_outputs_retained_locally=exclusions,
        reused_stage2a_parent_outputs='See the fixed Stage2A review commit linked in README.md'))
    (OUT / 'README.md').write_text(
        '# Stage 2B-v4 Route-2 review packet\n\n'
        'Read FINAL_REVIEW.md first. This packet contains all 16 seed-43 v4 runs and the complete pre-GT output seal, '
        'per-run prediction trajectories and causal emissions, both-support metrics, baseline comparisons, '
        'telemetry, figures, CPU checks and the isolated adapter. The 16 reused parent runs are documented '
        'in the published Stage 2A review at commit '
        '`0908a85b27fe99ec5a5d5216fc9c44cc16893866`.\n\n'
        'Raw RGB, GT pose arrays/coordinates, model weights, environment binaries, private key bytes, the '
        'live SSH endpoint and dense map/prior tensors are excluded. GT-derived alignment detail coordinates '
        'are recursively removed; metric values and hashes remain. Large dense outputs remain locally with '
        'their exact hashes in PACKAGE_EXCLUSIONS.json.\n', encoding='utf-8')

    patterns = [
        rb'gh[pousr]_[A-Za-z0-9]{30,}', rb'github_pat_[A-Za-z0-9_]{50,}',
        rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',
        rb'(?i)[?&](?:access_token|X-Amz-Signature|X-Goog-Signature|token)=[A-Za-z0-9_%-]{16,}',
        rb'root@sc01-' + rb'ssh\.gpuhome\.cc',
        rb'C:\\Users\\Administrator\\\.ssh\\id_ed25519_' + rb'rivermind_codex',
    ]
    files = []
    for path in sorted(OUT.rglob('*')):
        if not path.is_file():
            continue
        if path.suffix not in ('.npz', '.png', '.pdf'):
            data = path.read_bytes()
            matches = [i for i, pattern in enumerate(patterns) if re.search(pattern, data)]
            assert not matches, (path, matches)
        files.append(dict(path=path.relative_to(OUT).as_posix(), bytes=path.stat().st_size, sha256=sha(path)))
    write(OUT / 'PACKAGE_MANIFEST.json', dict(files=files, secret_matches=0,
        ground_truth_coordinate_keys_removed_recursively=True))
    delivery = HERE / 'review_delivery'
    delivery.mkdir(exist_ok=True)
    archive = delivery / ZIP
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(OUT.rglob('*')):
            if path.is_file():
                z.write(path, arcname=NAME+'/'+path.relative_to(OUT).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in files:
            assert hashlib.sha256(z.read(NAME+'/'+row['path'])).hexdigest() == row['sha256']
    archive_sha = sha(archive)
    checksum = delivery / (ZIP+'.sha256')
    checksum.write_text(archive_sha+'  '+ZIP+'\n', encoding='ascii')
    write(delivery / 'PACKAGE_VERIFICATION.json', dict(status='LOCAL_PACKAGE_PASS',
        archive=str(archive), expanded_directory=str(OUT), bytes=archive.stat().st_size, sha256=archive_sha,
        CRC_pass=True, expanded_files=len(files)+1, manifest_files_verified=len(files),
        secret_matches=0, gt_coordinate_keys_removed=True))
    publication_files=[]
    sources=[(p,'reviews/'+NAME+'/'+p.relative_to(OUT).as_posix()) for p in sorted(OUT.rglob('*')) if p.is_file()]
    sources += [(archive,'review-packages/'+ZIP),(checksum,'review-packages/'+ZIP+'.sha256'),
                (delivery/'PACKAGE_VERIFICATION.json','review-packages/PACKAGE_VERIFICATION.json')]
    for source,rel in sources:
        payload=source.read_bytes()
        publication_files.append(dict(local=str(source),path=rel,bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest(),
            git_sha=hashlib.sha1(b'blob '+str(len(payload)).encode()+b'\0'+payload).hexdigest()))
    write(delivery/'PUBLICATION_PLAN.json',dict(repository='Pseven0108/GameCam-VO',branch='codex/'+NAME,
        files=publication_files,credentials_included=False))
    print('V4_REVIEW_PACKET_PASS', archive.stat().st_size, len(files)+1, archive_sha, flush=True)


if __name__ == '__main__':
    main()
