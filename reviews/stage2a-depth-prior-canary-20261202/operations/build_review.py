"""Build the complete review packet, excluding raw RGB/GT, weights and binaries."""
import csv
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
import numpy as np
from control import HERE,write

NAME='stage2a-depth-prior-canary-20261202'
ZIP='GAMECAM_STAGE2A_DEPTH_PRIOR_CANARY_REVIEW.zip'


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def copy(source,target):
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)


def main():
    assert json.loads((HERE/'REPORT_COMPLETE.json').read_text())['status']=='REPORT_CREATED'
    assert json.loads((HERE/'scoring/SCORING_COMPLETE.json').read_text())['status']=='COMPLETE'
    dest=HERE/'review'/NAME;assert not dest.exists();dest.mkdir(parents=True)
    for name in ['FINAL_REVIEW.md','PREREGISTRATION.json','CPU_ADAPTER_CHECKS.json','CPU_SCORER_CHECKS.json','ENVIRONMENT_PREFLIGHT.json','FROZEN_IDENTITY_AUDIT.json','PREPARATION_PREFLIGHT.json','SOURCE_PREFLIGHT.json','SOURCE_FINAL_AUDIT.json','K_CORRECTION_PRE_GPU.json','STAGE1_GATE_PRECHECK.json','ENGINEERING_NOTES.json','GT_ACCESS_DEVIATION.json','MATRIX_COMPLETE.json','LOCAL_MATRIX_SEAL_VERIFIED.json','REPORT_COMPLETE.json']:
        copy(HERE/name,dest/name)
    for name in ['launch.py','run_one_remote.py','prior_adapter.py','observer.py','gate_math.py','scale_math.py','frozen_launcher.py','check_adapters.py','check_scorer_cpu.py','audit_stage1_gate.py','score_stage2a.py','report_stage2a.py','control.py','manage.py','run_remaining.py','build_review.py']:
        copy(HERE/name,dest/'operations'/name)
    for folder in ['scoring','figures','engineering_evidence','transfer_receipts','preflight_versions']:
        for p in (HERE/folder).rglob('*'):
            if p.is_file():
                target=dest/folder/p.relative_to(HERE/folder)
                if p.name=='ALIGNMENT_DETAILS.json':
                    details=json.loads(p.read_text(encoding='utf-8'))
                    for row in details.values():
                        if isinstance(row,dict):row.pop('gt_positions',None)
                    write(target,details)
                else:copy(p,target)
    # Input freeze metadata has hashes/indices/K only; no RGB or GT values.
    copy(HERE/'INPUTS_FROZEN.json',dest/'INPUTS_FROZEN.json')
    exclusions=[]
    for run in (HERE/'received').glob('*'):
        if not (run/'DELIVERY_VERIFIED.json').is_file():continue
        a=json.loads((run/'attempt.json').read_text())
        if a['status']!='COMPLETE':continue
        output=dest/'runs'/run.name
        for p in run.rglob('*'):
            if p.is_file() and p.suffix in ('.json','.jsonl','.log','.txt','.yaml'):
                copy(p,output/p.relative_to(run))
        for name in ['causal_emissions.npz','causal_updates.npz']:
            copy(run/'telemetry'/name,output/'telemetry'/name)
        video=next(run.glob('outputs/*/video.npz'))
        with np.load(video,allow_pickle=False) as z:
            q=output/'video_pose_core.npz';q.parent.mkdir(parents=True,exist_ok=True)
            np.savez_compressed(q,**{k:z[k] for k in ['timestamps','tum_poses','poses','intrinsics']})
        for p in run.rglob('*.npz'):
            if p.name not in ['causal_emissions.npz','causal_updates.npz']:
                exclusions.append(dict(path=str(p.relative_to(HERE)),bytes=p.stat().st_size,sha256=sha(p),reason='Dense maps/prior/U tensors retained locally; exact original seal plus small pose-only export provided'))
    stage1=HERE.parent/'STAGE1_RULER_CONFLICT_BENCH_20261201'
    m=json.loads((stage1/'INPUTS_FROZEN.json').read_text())
    for row in m['maps']:
        for p in (stage1/'observations'/row['id']).glob('RAW_*.npz'):
            copy(p,dest/'historical_raw_trajectories'/row['id']/p.name)
    write(dest/'PACKAGE_EXCLUSIONS.json',dict(raw_RGB_included=False,GT_pose_data_included=False,weights_included=False,environment_binaries_included=False,private_key_bytes_included=False,dense_outputs_retained_locally=exclusions))
    (dest/'README.md').write_text('# Stage2A review packet\n\nRead FINAL_REVIEW.md first. Sixteen complete seed43 runs; gate arm paused. No Stage2B.\n\nThe packet includes the original review, all tables and figures, exact isolated adapters, per-run configs/hashes/logs/resources, causal first releases and event updates, full predicted trajectories, pose-only final video exports and sealed historical raw trajectory references. Dense maps and priors remain locally with original SHA256 manifests. RGB, GT pose arrays, weights, environments and private key bytes are excluded. Scripts reference their original local/remote task paths; no credentials are embedded.\n\nThe original archive and every expanded packet file are verified by CRC/SHA256. See PACKAGE_MANIFEST.json.\n',encoding='utf-8')
    patterns=[rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}',rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',rb'(?i)[?&](?:access_token|X-Amz-Signature|X-Goog-Signature|token)=[A-Za-z0-9_%-]{16,}']
    files=[]
    for p in sorted(dest.rglob('*')):
        if p.is_file():
            if p.suffix not in ('.npz','.png','.pdf'):
                assert not any(re.search(q,p.read_bytes()) for q in patterns),p
            files.append(dict(path=p.relative_to(dest).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    write(dest/'PACKAGE_MANIFEST.json',dict(files=files,secret_matches=0))
    deliveries=HERE/'review_delivery';deliveries.mkdir(exist_ok=True);archive=deliveries/ZIP
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.write(p,arcname=NAME+'/'+p.relative_to(dest).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for p in files:
            assert hashlib.sha256(z.read(NAME+'/'+p['path'])).hexdigest()==p['sha256']
    h=sha(archive);(deliveries/(ZIP+'.sha256')).write_text(h+'  '+ZIP+'\n')
    write(deliveries/'PACKAGE_VERIFICATION.json',dict(status='LOCAL_PACKAGE_PASS',archive=str(archive),bytes=archive.stat().st_size,sha256=h,CRC_pass=True,expanded_files=len(files)+1,manifest_files_verified=len(files),secret_matches=0))
    print('PACKET_VERIFIED',archive.stat().st_size,len(files)+1,h,flush=True)


if __name__=='__main__':main()
