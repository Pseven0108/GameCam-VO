"""Drive only the four registered Phase 1d physics trajectories."""
import os
import shutil
import subprocess
import sys
import time

from control import HERE,write
from io_utils import sha
from assemble_review import read


def run(where, script):
    print('PHYSICS_STEP',where.name,script,flush=True)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    subprocess.run([sys.executable,'-u',str(where/script)],cwd=where,env=env,check=True)


def ensure(where, script, marker):
    if not (where/marker).is_file():
        run(where,script)
    assert (where/marker).is_file(),marker


def main():
    plan=read(HERE/'B2V3_PROTOCOL.json')
    low,cap=(HERE/'batches'/n for n in ('p1','p234'))
    batches=(low,cap)
    for batch in batches:
        ensure(batch,'preregister.py','PREREGISTRATION.json')
        ensure(batch,'prepare_b1.py','PRE_GPU_CODE_SEAL.json')
    assert [read(p/'PREREGISTRATION.json')['new_GPU_runs'] for p in batches]==[1,3]
    ensure(cap,'run_probe.py','GPU_CONTRACT_PROBES_PASS.json')
    receipt=read(cap/'GPU_CONTRACT_PROBES_PASS.json')
    probe,=receipt['probes']
    assert probe['probe_id']=='budget_probe' and probe['budget']['gamma_depth_effective']==.015
    if not (low/'GPU_PROBE_REUSE_ADMISSION.json').is_file():
        for name in ('GPU_CONTRACT_PROBES_PASS.json','PROBE_REMOTE_CLEANUP.json'):
            shutil.copyfile(cap/name,low/name)
        dest=low/'probe_receipts/budget_probe'
        if not dest.exists():
            shutil.copytree(cap/'probe_receipts/budget_probe',dest)
        for name,row in probe['files'].items():
            assert sha(dest/name)==row['sha256']
        write(low/'GPU_PROBE_REUSE_ADMISSION.json',dict(status='PASS',origin='p234',
            probe_receipt_sha256=sha(low/'GPU_CONTRACT_PROBES_PASS.json'),new_GPU_probe=False,
            scope='Frozen CADP parity and ABI. Exact B2b online formula and binding were tested on both CPUs.'))
    for batch in batches:
        ensure(batch,'admit_matrix.py','PRE_MATRIX_SEAL.json')
        ensure(batch,'run_matrix.py','MATRIX_COMPLETE.json')
        ensure(batch,'verify_b1_seal.py','POST_SEAL_INTEGRITY_VERIFICATION.json')
    seal=HERE/'PRE_GT_SEAL.json'
    hashes={p.name:sha(p/'PRE_GT_SEAL.json') for p in batches}
    if not seal.is_file():
        for p in batches:
            assert not (p/'scoring/SCORING_COMPLETE.json').exists()
        write(seal,dict(status='ALL_FOUR_RUNS_SEALED_BEFORE_GT',batches=hashes,
            exact_cases=plan['batches'],GT_read=False,time=time.time()))
    assert read(seal)['batches']==hashes
    for batch in batches:
        ensure(batch,'score_pipeline.py','scoring/SCORING_COMPLETE.json')
        run(batch,HERE/'finish_phase.py')
        run(batch,'verify_b1_seal.py')
        ensure(batch,'power_check.py','post_seal/POWER_POLICY_FINAL_CHECK.json')
    run(HERE,'assemble_review.py')
    run(HERE,'cleanup_owned.py')
    ensure(HERE,'build_pipeline_review.py','review_delivery/PACKAGE_VERIFICATION.json')
    run(HERE,'publish_pipeline_review.py')
    run(HERE,'cleanup_owned.py')
    r=read(HERE/'review_delivery/PUBLICATION_RECEIPT.json')
    assert r['status']=='PUBLIC_VERIFIED' and r['anonymous_download'] and r['crc_pass']
    assert r['own_publication_staging_removed'] and r['just_delivered_local_zip_copies_deleted']
    write(HERE/'DELIVERY_COMPLETE.json',dict(status='PASS',commit=r['commit'],report=r['report_url'],
        zip=r['zip_url'],zip_sha256=r['zip_sha256'],formal_runs=4,standalone_gpu_probes=1,
        keep_remote_online=True,time=time.time()))
    print('PHYSICS_PROBE_DELIVERED',r['commit'],flush=True)


if __name__=='__main__':
    main()
