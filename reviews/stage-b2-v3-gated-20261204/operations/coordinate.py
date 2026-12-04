"""Execute one preregistered batch at a time and decide from sealed review artifacts."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT/'template'
BATCH_DIR = ROOT/'batches'
PLAN = json.loads((ROOT/'B2V3_PROTOCOL.json').read_text(encoding='utf-8'))
SCORING = 'scoring/PHASE_GATE.json'
ENV = dict(os.environ, CUDA_VISIBLE_DEVICES='-1', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def run(where, script):
    print('PIPELINE_STEP',where.name,script,flush=True)
    subprocess.run([sys.executable,'-u',str(where/script)],cwd=where,env=ENV,check=True)


def stage(variant, phase):
    name=f'{variant}_{phase}'
    path=BATCH_DIR/name
    spec=dict(variant=variant,phase=phase,batch=name,task=f'STAGE_B2_V3_{name.upper()}_20261204')
    if path.exists():
        assert read(path/'WORKFLOW_EXECUTION.json')==spec
        return path
    path.parent.mkdir(exist_ok=True)
    shutil.copytree(TEMPLATE,path,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copyfile(ROOT/'B2V3_PROTOCOL.json',path/'B2V3_PROTOCOL.json')
    write(path/'WORKFLOW_EXECUTION.json',spec)
    if variant=='d':
        p=path/'protocol.py'
        s=p.read_text(encoding='utf-8')
        primary='RANGE_FACTOR_FLOOR=.45\nRANGE_Q50_MULTIPLIER=2.0\nNORM_QUANTILE=.85\nSTRENGTH_SAT_C=.12'
        backup='RANGE_FACTOR_FLOOR=.60\nRANGE_Q50_MULTIPLIER=2.5\nNORM_QUANTILE=.80\nSTRENGTH_SAT_C=.07'
        assert s.count(primary)==1
        p.write_text(s.replace(primary,backup),encoding='utf-8',newline='\n')
    if name!='c_sentinel':
        source=BATCH_DIR/'c_sentinel'
        expected=read(source/'GPU_CONTRACT_PROBES_PASS.json')
        assert expected['status']=='PASS' and not expected['GT_read']
        for f in ('GPU_CONTRACT_PROBES_PASS.json','PROBE_REMOTE_CLEANUP.json'):
            shutil.copyfile(source/f,path/f)
        probe,=expected['probes']
        target=path/'probe_receipts'/probe['probe_id']
        shutil.copytree(source/'probe_receipts'/probe['probe_id'],target)
        for rel,row in probe['files'].items():
            assert sha(target/rel)==row['sha256']
        write(path/'GPU_PROBE_REUSE_ADMISSION.json',dict(status='PASS',origin='c_sentinel',
            probe_receipt_sha256=sha(path/'GPU_CONTRACT_PROBES_PASS.json'),new_GPU_probe=False,
            scope='Frozen kernel parity and dispatch ABI; the active weighting constants are independently CPU-checked'))
    return path


def run_batch(variant, phase):
    path=stage(variant,phase)
    required=[
        ('PREREGISTRATION.json','preregister.py'),
        ('PRE_GPU_CODE_SEAL.json','prepare_b1.py'),
        ('GPU_CONTRACT_PROBES_PASS.json','run_probe.py'),
        ('PRE_MATRIX_SEAL.json','admit_matrix.py'),
        ('MATRIX_COMPLETE.json','run_matrix.py'),
        ('POST_SEAL_INTEGRITY_VERIFICATION.json','verify_b1_seal.py'),
        ('scoring/SCORING_COMPLETE.json','score_pipeline.py'),
        (SCORING,'report_phase.py'),
        ('post_seal/POWER_POLICY_FINAL_CHECK.json','power_check.py'),
    ]
    for marker, script in required:
        if not (path/marker).is_file():
            run(path,script)
    result=read(path/SCORING)
    assert result['pre_GT_seal_sha256']==sha(path/'PRE_GT_SEAL.json')
    if phase!='full':
        assert result['engineering_pass'],'Treat technical audit failures separately from numerical cutoffs'
    seal=read(path/'POST_SEAL_INTEGRITY_VERIFICATION.json')
    if seal['time']<read(path/'scoring/SCORING_COMPLETE.json')['time']:
        run(path,'verify_b1_seal.py')
    result=dict(result,batch=path.name,local_path=str(path),new_runs=read(path/'PREREGISTRATION.json')['new_GPU_runs'])
    return result


def main():
    completed=[]
    winner=None
    primary=run_batch('c','sentinel')
    completed.append(primary)
    if primary['status']=='PASS':
        winner='c'
    elif primary['fallback_admitted']:
        print('CONTINGENT_SENTINEL_D_ADMITTED',flush=True)
        backup=run_batch('d','sentinel')
        completed.append(backup)
        if backup['status']=='PASS':
            winner='d'
    disposition='STOPPED_AT_SENTINEL'
    if winner is not None:
        confirm=run_batch(winner,'confirmation')
        completed.append(confirm)
        disposition='STOPPED_AT_CONFIRMATION'
        if confirm['status']=='PASS':
            full=run_batch(winner,'full')
            completed.append(full)
            disposition='FULL_MATRIX_COMPLETED'
    evaluation=dict(disposition=disposition,winner=winner,batches=completed,
        new_GPU_runs=sum(x['new_runs'] for x in completed),standalone_GPU_probes=1,
        keep_remote_online=True,time=time.time())
    write(ROOT/'PIPELINE_RESULT.json',evaluation)
    print('B2_V3_PIPELINE_RESULT',disposition,evaluation['new_GPU_runs'],flush=True)
    run(ROOT,'assemble_review.py')
    if not (ROOT/'review_delivery/PACKAGE_VERIFICATION.json').is_file():
        run(ROOT,'build_pipeline_review.py')
    run(ROOT,'publish_pipeline_review.py')
    for item in completed:
        run(Path(item['local_path']),'power_check.py')
    r=read(ROOT/'review_delivery/PUBLICATION_RECEIPT.json')
    assert r['status']=='PUBLIC_VERIFIED' and r['anonymous_download'] and r['crc_pass']
    assert r['own_publication_staging_removed'] and r['just_delivered_local_zip_copies_deleted']
    write(ROOT/'DELIVERY_COMPLETE.json',dict(status='PASS',commit=r['commit'],report=r['report_url'],zip=r['zip_url'],
        zip_sha256=r['zip_sha256'],disposition=disposition,keep_remote_online=True,time=time.time()))
    print('B2_V3_DELIVERED',r['commit'],flush=True)


if __name__=='__main__':
    main()
