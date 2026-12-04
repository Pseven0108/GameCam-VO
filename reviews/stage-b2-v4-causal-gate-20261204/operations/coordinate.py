"""Run the one candidate through the approved 10 + 10 + 28 stages."""
import os
import shutil
import subprocess
import sys
import time

from control import HERE,write
from io_utils import sha
from assemble_review import read

PHASES=('sentinel','confirmation','full')
EXPECTED_NEW={'sentinel':10,'confirmation':10,'full':28}


def run(where, script):
    print('PHASE_STEP',where.name,script,flush=True)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    subprocess.run([sys.executable,'-u',str(where/script)],cwd=where,env=env,check=True)


def ensure(where, script, marker):
    if not (where/marker).is_file():
        run(where,script)
    assert (where/marker).is_file(),marker


def stage(phase):
    path=HERE/'batches'/phase
    spec=dict(phase=phase,task=HERE.name+'_'+phase.upper())
    if not path.exists():
        shutil.copytree(HERE/'template',path,ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copyfile(HERE/'B2V4_PROTOCOL.json',path/'B2V4_PROTOCOL.json')
        write(path/'WORKFLOW_EXECUTION.json',spec)
    assert read(path/'WORKFLOW_EXECUTION.json')==spec
    return path


def reuse_probe(path, source):
    probe_receipt=source/'GPU_CONTRACT_PROBES_PASS.json'
    receipt=read(probe_receipt)
    assert receipt['status']=='PASS' and not receipt['GT_read']
    probe,=receipt['probes']
    for name in ('GPU_CONTRACT_PROBES_PASS.json','PROBE_REMOTE_CLEANUP.json'):
        shutil.copyfile(source/name,path/name)
    dest=path/'probe_receipts'/probe['probe_id']
    if not dest.exists():
        shutil.copytree(source/'probe_receipts'/probe['probe_id'],dest)
    for name,row in probe['files'].items():
        assert sha(dest/name)==row['sha256']
    write(path/'GPU_PROBE_REUSE_ADMISSION.json',dict(status='PASS',origin=source.name,
        probe_receipt_sha256=sha(probe_receipt),new_GPU_probe=False,
        scope='Same candidate algorithm, kernel parity and budget contract'))


def run_batch(phase):
    path=stage(phase)
    ensure(path,'preregister.py','PREREGISTRATION.json')
    ensure(path,'prepare_b1.py','PRE_GPU_CODE_SEAL.json')
    prereg=read(path/'PREREGISTRATION.json')
    assert prereg['new_GPU_runs']==EXPECTED_NEW[phase]
    if phase=='sentinel':
        ensure(path,'run_probe.py','GPU_CONTRACT_PROBES_PASS.json')
    elif not (path/'GPU_PROBE_REUSE_ADMISSION.json').is_file():
        reuse_probe(path,path.parent/'sentinel')
    ensure(path,'admit_matrix.py','PRE_MATRIX_SEAL.json')
    ensure(path,'run_matrix.py','MATRIX_COMPLETE.json')
    ensure(path,'verify_b1_seal.py','POST_SEAL_INTEGRITY_VERIFICATION.json')
    ensure(path,'score_pipeline.py','scoring/SCORING_COMPLETE.json')
    ensure(path,'report_phase.py','scoring/PHASE_GATE.json')
    decision=read(path/'scoring/PHASE_GATE.json')
    assert decision['pre_GT_seal_sha256']==sha(path/'PRE_GT_SEAL.json')
    seal=read(path/'POST_SEAL_INTEGRITY_VERIFICATION.json')
    if seal['time']<read(path/'scoring/SCORING_COMPLETE.json')['time']:
        run(path,'verify_b1_seal.py')
    ensure(path,'power_check.py','post_seal/POWER_POLICY_FINAL_CHECK.json')
    return dict(decision,batch=phase,local_path=str(path),new_runs=EXPECTED_NEW[phase])


def main():
    batches=[]
    for phase in PHASES:
        result=run_batch(phase)
        batches.append(result)
        if result['status']!='PASS':
            break
    final=batches[-1]
    disposition=('FULL_MATRIX_COMPLETED' if final['phase']=='full' else 'STOPPED_AT_'+final['phase'].upper())
    write(HERE/'PIPELINE_RESULT.json',dict(disposition=disposition,final_numeric_status=final['status'],
        batches=batches,formal_runs=sum(b['new_runs'] for b in batches),standalone_GPU_probes=1,
        keep_remote_online=True,time=time.time()))
    print('PHASE_PIPELINE_RESULT',disposition,final['status'],flush=True)
    ensure(HERE,'assemble_review.py','FINAL_REVIEW.md')
    ensure(HERE,'cleanup_owned.py','POWER_POLICY_FINAL_CHECK.json')
    ensure(HERE,'build_pipeline_review.py','review_delivery/PACKAGE_VERIFICATION.json')
    run(HERE,'publish_pipeline_review.py')
    run(HERE,'cleanup_owned.py')
    receipt=read(HERE/'review_delivery/PUBLICATION_RECEIPT.json')
    assert receipt['status']=='PUBLIC_VERIFIED' and receipt['anonymous_download'] and receipt['crc_pass']
    assert receipt['own_publication_staging_removed'] and receipt['just_delivered_local_zip_copies_deleted']
    write(HERE/'DELIVERY_COMPLETE.json',dict(status='PASS',commit=receipt['commit'],report=receipt['report_url'],
        zip=receipt['zip_url'],zip_sha256=receipt['zip_sha256'],disposition=disposition,
        keep_remote_online=True,formal_runs=sum(x['new_runs'] for x in batches),time=time.time()))
    print('B2_V4_DELIVERED',receipt['commit'],flush=True)


if __name__=='__main__':
    main()
