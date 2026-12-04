"""Run the micro gates and only the newly admitted trajectory cases."""
import os
import shutil
import subprocess
import sys
import time

from control import HERE,write
from io_utils import sha


def read(path):
    import json
    return json.loads(path.read_text(encoding='utf-8'))


def run(where,script):
    print('V7_PHASE_STEP',where.name,script,flush=True)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    subprocess.run([sys.executable,'-u',str(where/script)],cwd=where,env=env,check=True)


def ensure(where,script,marker):
    if not (where/marker).is_file():
        run(where,script)
    assert (where/marker).is_file(),marker


def stage(phase,admitted=()):
    batch='micro_a' if phase=='micro' else phase
    path=HERE/'batches'/batch
    spec=dict(phase=phase,arm='a',batch=batch,task=HERE.name+'_'+batch.upper(),
              admitted_v4=[list(key) for key in admitted])
    if not path.exists():
        shutil.copytree(HERE/'template',path,ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copyfile(HERE/'B2V7_PROTOCOL.json',path/'B2V7_PROTOCOL.json')
        if phase in ('confirmation','full'):
            shutil.copyfile(HERE/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json',
                            path/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json')
        write(path/'WORKFLOW_EXECUTION.json',spec)
    assert read(path/'WORKFLOW_EXECUTION.json')==spec
    return path


def reuse_probe(path):
    plan=read(HERE/'B2V7_PROTOCOL.json')
    prior=HERE.parent/'STAGE_B2_V6_SHORT_DAMPING_FIX_20261204'
    assert read(prior/'DELIVERY_COMPLETE.json')['commit']==plan['parent_B2v6']
    source=prior/'batches/micro_a'
    file=source/'GPU_CONTRACT_PROBES_PASS.json'
    frozen=read(source/'PRE_MATRIX_SEAL.json')['files']
    assert sha(file)==frozen[file.name]
    for name in plan['unchanged_v6_algorithm_files']:
        assert sha(path/name)==sha(source/name)==frozen[name]
    receipt=read(file)
    assert receipt['status']=='PASS' and not receipt['GT_read']
    probe,=receipt['probes']
    assert probe['arm']==plan['probe']['origin_arm']
    assert probe['budget']['endpoints'][1]['unit_valid_domain']['valid_eta_factor_max']==0.
    for name in ('GPU_CONTRACT_PROBES_PASS.json','PROBE_REMOTE_CLEANUP.json'):
        shutil.copyfile(source/name,path/name)
    target=path/'probe_receipts'/probe['probe_id']
    if not target.exists():
        shutil.copytree(source/'probe_receipts'/probe['probe_id'],target)
    for name,row in probe['files'].items():
        assert sha(target/name)==row['sha256']
    write(path/'GPU_PROBE_REUSE_ADMISSION.json',dict(status='PASS',origin='stage_b2_v6a/micro_a',source_commit=plan['parent_B2v6'],
        probe_receipt_sha256=sha(file),new_GPU_probe=False,
        scope='Frozen CUDA kernel, unchanged online dispatch and unchanged BA through Pass 2. The new gauge deadzone is verified by local and remote CPU tests.'))


def run_batch(phase,admitted=()):
    path=stage(phase,admitted)
    ensure(path,'preregister.py','PREREGISTRATION.json')
    ensure(path,'prepare_b1.py','PRE_GPU_CODE_SEAL.json')
    expected_new={'micro':3,'confirmation':20-len(admitted),'full':25}[phase]
    assert read(path/'PREREGISTRATION.json')['new_GPU_runs']==expected_new
    if not (path/'GPU_PROBE_REUSE_ADMISSION.json').is_file():
        reuse_probe(path)
    ensure(path,'admit_matrix.py','PRE_MATRIX_SEAL.json')
    ensure(path,'run_matrix.py','MATRIX_COMPLETE.json')
    ensure(path,'verify_b1_seal.py','POST_SEAL_INTEGRITY_VERIFICATION.json')
    ensure(path,'score_pipeline.py','scoring/SCORING_COMPLETE.json')
    ensure(path,'report_phase.py','scoring/PHASE_GATE.json')
    result=read(path/'scoring/PHASE_GATE.json')
    assert result['pre_GT_seal_sha256']==sha(path/'PRE_GT_SEAL.json')
    if read(path/'POST_SEAL_INTEGRITY_VERIFICATION.json')['time']<read(path/'scoring/SCORING_COMPLETE.json')['time']:
        run(path,'verify_b1_seal.py')
    ensure(path,'power_check.py','post_seal/POWER_POLICY_FINAL_CHECK.json')
    return dict(result,batch=path.name,local_path=str(path),new_runs=expected_new)


def main():
    batches=[run_batch('micro')]
    winner=batches[-1] if batches[-1]['status']=='PASS' else None
    reuse_file=HERE/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json'
    if winner is None:
        write(reuse_file,dict(status='NOT_REACHED',reason='No Phase 1a winner',runs=[],admitted_count=0,GT_read=False))
        disposition='STOPPED_AT_MICRO_GATE'
    else:
        from pathlib import Path
        micro=Path(winner['local_path'])
        if not reuse_file.exists():
            run(micro,HERE/'audit_v4_reuse.py')
        proof=read(reuse_file)
        assert proof['status']=='AUDITED' and proof['candidate']==winner['candidate']
        admitted=[(r['sequence'],r['seed']) for r in proof['runs'] if r['admitted']]
        assert len(proof['runs'])==11 and len(admitted)==proof['admitted_count']
        batches.append(run_batch('confirmation',admitted))
        disposition='STOPPED_AT_CONFIRMATION'
        if batches[-1]['status']=='PASS':
            batches.append(run_batch('full',admitted))
            disposition='FULL_MATRIX_COMPLETED'
    last=batches[-1]
    total=sum(batch['new_runs'] for batch in batches)
    write(HERE/'PIPELINE_RESULT.json',dict(disposition=disposition,final_numeric_status=last['status'],
        winner=winner['candidate'] if winner else None,batches=batches,formal_runs=total,
        standalone_GPU_probes=0,inherited_GPU_contracts=1,keep_remote_online=True,time=time.time()))
    print('V7_PIPELINE_RESULT',disposition,last['status'],total,flush=True)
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
        keep_remote_online=True,formal_runs=total,time=time.time()))
    print('B2_V7_DELIVERED',receipt['commit'],flush=True)


if __name__=='__main__':
    main()
