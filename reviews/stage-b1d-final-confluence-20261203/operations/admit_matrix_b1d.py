"""Freeze the scoring plan and all three validated GPU traces before any matrix job."""
import json
import time

from control import HERE, write
from io_utils import sha
from protocol import NEW_ARMS, SOFT_ARMS


def main():
    destination = HERE/'PRE_MATRIX_SEAL.json'
    assert not destination.exists()
    pre_gpu = json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text(encoding='utf-8'))
    for name, record in pre_gpu['files'].items():
        assert sha(HERE/name)==record['sha256'], name
    probe = json.loads((HERE/'GPU_CONTRACT_PROBES_PASS.json').read_text(encoding='utf-8'))
    assert probe['status']=='PASS' and not probe['GT_read']
    records = probe['probes']
    assert [row['arm'] for row in records] == list(NEW_ARMS)
    for row in records:
        assert row['BA']['status']==row['budget']['status']==row['remote_cleanup']['status']=='PASS'
        soft = row['arm'] in SOFT_ARMS
        assert row['validation']['BA_calls']==19
        assert row['validation']['CADP_final_calls']==(7 if soft else 0)
        assert row['validation']['native_final_calls']==(12 if soft else 19)
        if soft:
            assert row['soft_parity']['status']=='PASS' and row['soft_parity']['actual_final_pass1_input']
        captured = HERE/'probe_receipts'/row['probe_id']
        for name, record in row['files'].items():
            assert sha(captured/name)==record['sha256'], name
    names = [*pre_gpu['files'], 'PRE_GPU_CODE_SEAL.json', 'GPU_CONTRACT_PROBES_PASS.json',
             'PROBE_REMOTE_CLEANUP.json','admit_matrix_b1d.py','score_b1d.py','report_b1d.py',
             'FROZEN_RUNTIME_SHA256.json','SOURCE_REFERENCE_SHA256.json','STAGE2C_FINAL_FULL_CONTRACT.json']
    for name in names:
        if name.endswith('.py'):
            compile((HERE/name).read_bytes(),str(HERE/name),'exec')
    write(destination,dict(status='CPU_GPU_CONTRACTS_VERIFIED_PRE_MATRIX',
        files={name:sha(HERE/name) for name in names},GT_read=False,
        probe_schedules=['19 native on Bonn, base 0.001', '7 CADP + 12 native on Day004, base 0.010, each Soft arm'],
        time=time.time()))
    print('B1D_PRE_MATRIX_SEALED',len(names),flush=True)


if __name__=='__main__':
    main()
