"""Apply the exact phase boundary, then finish the authorized delivery."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from control import HERE, write
from io_utils import sha
from workflow_protocol import B2,B1E_TASK,B2_TASK,CANDIDATE,IMMUTABLE_TRACKING


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def run_steps(directory,names):
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    for name in names:
        print('FINALIZE_STEP',directory.name,name,flush=True)
        subprocess.run([sys.executable,'-u',str(directory/name)],cwd=directory,check=True,env=env)


def gate(phase1):
    scoring=phase1/'scoring'
    seal=sha(phase1/'PRE_GT_SEAL.json')
    checked=read(phase1/'POST_SEAL_INTEGRITY_VERIFICATION.json')
    decision=read(scoring/'B2_ADMISSION.json')
    assert checked['status']=='PASS' and not checked['mismatches'] and checked['pre_GT_seal_sha256']==seal
    assert decision['pre_GT_seal_sha256']==seal
    checks=read_csv(scoring/'STAGE2C_FINAL_FULL_CHECKLIST.csv')
    bonn=[r for r in read_csv(scoring/'BONN_ONLINE_ADMISSION.csv') if r['support']=='PAIRWISE_INTERSECTION']
    assert len(checks)==54 and all(r['seed']=='43' and r['method']==CANDIDATE for r in checks)
    stage_ok=all(r['passed']=='True' for r in checks)
    bonn_ok={r['field'] for r in bonn}=={'se3_ate_rmse','sim3_ate_rmse'} and all(float(r['parent_ratio'])<=1.05 for r in bonn)
    engineering=read(scoring/'TELEMETRY_AUDIT.json')
    coverage_ok=engineering['status']=='PASS' and engineering['full_candidate_coverage']==engineering['candidate_runs']==13
    admitted=stage_ok and bonn_ok and coverage_ok
    assert admitted==decision['practical_B2_admission']
    return admitted,decision


def setup_b2(phase1):
    admitted,_=gate(phase1)
    assert admitted
    root=phase1.parent/B2_TASK
    if root.exists():
        assert read(root/'WORKFLOW_EXECUTION.json')==dict(phase='B2',task=B2_TASK)
        return root
    algo=read(phase1/'ALGORITHM_SNAPSHOT.json')
    for name in IMMUTABLE_TRACKING:
        assert sha(phase1/name)==algo['immutable_tracking'][name]
    assert sha(phase1/'ba_adapter.py')==algo['final_adapter_sha256']
    standard=phase1.parent/'STAGE2C_STANDARD_ROBUSTNESS_20261202'
    locked=read(standard/'PRE_GPU_CODE_SEAL.json')['files']
    for name in ('INPUTS_FROZEN.json','INPUT_PACKAGES.json'):
        item=locked[name]
        assert sha(standard/name)==(item['sha256'] if isinstance(item,dict) else item)
    root.mkdir()
    write(root/'WORKFLOW_EXECUTION.json',dict(phase='B2',task=B2_TASK))
    for file in phase1.glob('*.py'):
        shutil.copyfile(file,root/file.name)
    for name in (
            'FROZEN_RUNTIME_SHA256.json','SOURCE_REFERENCE_SHA256.json','VENDORED_SOURCE_SHA256.json',
            'FROZEN_SCORER_SHA256.json','ADDITIONAL_FROZEN_SCORER_HASHES.json','SOURCE_ADMISSION_AUDIT.json',
            'GEOMETRY_SUPPORT.json','STAGE2C_FINAL_FULL_CONTRACT.json','GPU_CONTRACT_PROBES_PASS.json',
            'PROBE_REMOTE_CLEANUP.json'):
        shutil.copyfile(phase1/name,root/name)
    for name in ('INPUTS_FROZEN.json','INPUT_PACKAGES.json'):
        shutil.copyfile(standard/name,root/name)
    shutil.copytree(phase1/'source_reference',root/'source_reference')
    for probe in read(root/'GPU_CONTRACT_PROBES_PASS.json')['probes']:
        source=phase1/'probe_receipts'/probe['probe_id']
        target=root/'probe_receipts'/probe['probe_id']
        shutil.copytree(source,target)
        for rel,record in probe['files'].items():
            assert sha(target/rel)==record['sha256']
    write(root/'PHASE1_REUSE_ADMISSION.json',dict(status='PASS',
        B1e_seal_sha256=sha(phase1/'PRE_GT_SEAL.json'),B1e_algorithm=algo,GPU_probe_reused=True))
    return root


def publish_current():
    names=['power_check.py']
    if not (HERE/'post_seal/ALGORITHM_COMMITS.json').is_file():
        names.append('snapshot_git.py')
    if not (HERE/'review_delivery/PACKAGE_VERIFICATION.json').is_file():
        names.append('build_phase_review.py')
    names.append('publish_phase_review.py')
    run_steps(HERE,names)
    from power_check import check
    result=check('POWER_POLICY_AFTER_PUBLICATION.json')
    r=read(HERE/'review_delivery/PUBLICATION_RECEIPT.json')
    assert r['status']=='PUBLIC_VERIFIED' and r['anonymous_download'] and r['crc_pass']
    assert r['just_delivered_local_zip_copies_deleted'] and r['own_publication_staging_removed']
    assert result['status']=='PASS' and not any(result['temporary'].values())
    write(HERE/'post_seal/DELIVERY_COMPLETE.json',dict(status='PASS',commit=r['commit'],report=r['report_url'],
        zip=r['zip_url'],power=result['policy'],time=time.time()))
    print('PIPELINE_DELIVERED',r['commit'],flush=True)


def main():
    if B2:
        assert (HERE/'PHASE1_REUSE_ADMISSION.json').is_file()
        assessment=read(HERE/'scoring/STAGE2C_GATE_ASSESSMENT.json')
        write(HERE/'B2_STATUS.json',dict(status='COMPLETE',evaluation=assessment['status'],B2_started=True,
                                       B1e_pre_GT_seal_sha256=sha(HERE.parent/B1E_TASK/'PRE_GT_SEAL.json')))
        publish_current()
        return
    if '--wait' in sys.argv:
        while True:
            stopping=HERE/'MATRIX_STOPPED.json'
            if stopping.is_file():
                raise RuntimeError('B1e stopped on a technical failure')
            try:
                report=HERE/'FINAL_REVIEW.md'
                scoring=read(HERE/'scoring/SCORING_COMPLETE.json')
                verified=read(HERE/'POST_SEAL_INTEGRITY_VERIFICATION.json')
                if report.is_file() and verified['time']>=scoring['time']:
                    break
            except (FileNotFoundError,json.JSONDecodeError):
                pass
            time.sleep(10)
    admitted,decision=gate(HERE)
    write(HERE/'B2_STATUS.json',dict(status='AUTHORIZED_BY_GATES' if admitted else 'NOT_STARTED',
                                    B2_started=False,admission=decision))
    if not admitted:
        publish_current()
        return
    root=setup_b2(HERE)
    steps=[]
    for marker,step in (
            ('PREREGISTRATION.json','preregister.py'),('PRE_GPU_CODE_SEAL.json','prepare_b1.py'),
            ('PRE_MATRIX_SEAL.json','admit_matrix.py'),('MATRIX_COMPLETE.json','run_matrix.py')):
        if not (root/marker).is_file():
            steps.append(step)
    steps.append('verify_b1_seal.py')
    if not (root/'scoring/SCORING_COMPLETE.json').is_file():
        steps.append('score_pipeline.py')
    steps.extend(('report_phase.py','verify_b1_seal.py','finish_pipeline.py'))
    print('B2_AUTO_ADMITTED',root,flush=True)
    run_steps(root,steps)
    final=read(root/'post_seal/DELIVERY_COMPLETE.json')
    write(HERE/'B2_STATUS.json',dict(status='COMPLETE',B2_started=True,delivery=final))


if __name__=='__main__':
    main()
