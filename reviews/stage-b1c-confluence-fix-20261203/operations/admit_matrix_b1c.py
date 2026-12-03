"""Freeze the scoring plan and both validated GPU traces before any matrix job."""
import json
import time

from control import HERE, write
from io_utils import sha
from protocol import TOP25_ARMS


def main():
    destination = HERE/'PRE_MATRIX_SEAL.json'
    assert not destination.exists()
    pre_gpu = json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text(encoding='utf-8'))
    for name, record in pre_gpu['files'].items():
        assert sha(HERE/name)==record['sha256'], name
    probe = json.loads((HERE/'GPU_CONTRACT_PROBES_PASS.json').read_text(encoding='utf-8'))
    assert probe['status']=='PASS' and not probe['GT_read']
    records = probe['probes']
    assert [row['arm'] for row in records] == list(TOP25_ARMS)
    for row in records:
        assert row['BA']['status']==row['budget']['status']==row['remote_cleanup']['status']=='PASS'
        assert row['validation']['BA_calls']==19
        captured = HERE/'probe_receipts'/row['probe_id']
        for name, record in row['files'].items():
            assert sha(captured/name)==record['sha256'], name
    names = [*pre_gpu['files'], 'PRE_GPU_CODE_SEAL.json', 'GPU_CONTRACT_PROBES_PASS.json',
             'PROBE_REMOTE_CLEANUP.json','admit_matrix_b1c.py','score_b1c.py','report_b1c.py',
             'FROZEN_RUNTIME_SHA256.json','SOURCE_REFERENCE_SHA256.json']
    for name in names:
        if name.endswith('.py'):
            compile((HERE/name).read_bytes(),str(HERE/name),'exec')
    write(destination,dict(status='CPU_GPU_CONTRACTS_VERIFIED_PRE_MATRIX',
        files={name:sha(HERE/name) for name in names},GT_read=False,
        probe_schedules=['7+12 Day004, base 0.010','4+15 bonn_crowd, base 0.001'],
        time=time.time()))
    print('B1C_PRE_MATRIX_SEALED',len(names),flush=True)


if __name__=='__main__':
    main()
