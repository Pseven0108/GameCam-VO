"""Run independent evaluation and delivery after the matrix controller seals every output."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from control import HERE, write
from io_utils import sha


def main():
    marker = HERE/'MATRIX_COMPLETE.json'
    while not marker.is_file():
        if (HERE/'MATRIX_STOPPED.json').is_file():
            raise RuntimeError('Matrix stopped. Preserve the run evidence.')
        time.sleep(20)
    complete=json.loads(marker.read_text(encoding='utf-8'))
    assert complete['status']=='ALL52_DELIVERED_AND_VERIFIED'
    assert len(complete['runs'])==52 and len(complete['auxiliary'])==52
    assert sha(HERE/'PRE_GT_SEAL.json')==complete['seal_sha256']
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='-1', PYTHONDONTWRITEBYTECODE='1')

    def run(script):
        print('B1C_FINALIZE',script,flush=True)
        subprocess.run([sys.executable,str(HERE/script)],cwd=HERE,env=env,check=True)

    run('verify_b1_seal.py')
    halted = HERE/'scoring/SCORING_COMPLETE.json'
    if not halted.is_file():
        run('score_b1c.py')
    run('report_b1c.py')
    run('verify_b1_seal.py')
    run('power_check_b1c.py')
    if not (HERE/'review_delivery/PACKAGE_VERIFICATION.json').is_file():
        run('build_review_b1c.py')
    run('publish_review_b1c.py')
    from power_check_b1c import check
    check('POWER_POLICY_AFTER_PUBLICATION.json')
    receipt=json.loads((HERE/'review_delivery/PUBLICATION_RECEIPT.json').read_text())
    assert receipt['status']=='PUBLIC_VERIFIED' and receipt['crc_pass']
    write(HERE/'post_seal/DELIVERY_COMPLETE.json',dict(status='PASS',commit=receipt['commit'],
         report=receipt['report_url'],zip=receipt['zip_url'],power='KEEP_REMOTE_ONLINE',time=time.time()))
    print('B1C_DELIVERED',receipt['commit'],flush=True)


if __name__=='__main__':
    main()
