"""Freeze the exact admitted runtime and post-seal scoring entry points."""
import json

from control import HERE,write
from io_utils import sha
from workflow_protocol import NEW_GPU_PROBE, PLAN


def main():
    path=HERE/'PRE_MATRIX_SEAL.json'
    assert not path.exists()
    locked=json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text(encoding='utf-8'))['files']
    for n,r in locked.items():
        assert sha(HERE/n)==r['sha256'],n
    probes=json.loads((HERE/'GPU_CONTRACT_PROBES_PASS.json').read_text(encoding='utf-8'))
    assert probes['status']=='PASS' and probes['GT_read'] is False
    probe,=probes['probes']
    assert probe['arm']==PLAN['arms']['a']['name']
    assert probe['soft_parity']['status']=='PASS' and probe['BA']['status']=='PASS' and probe['budget']['status']=='PASS'
    assert [row['gamma_depth_effective'] for row in probe['budget']['endpoints']]==[.010,.001*(1.00/.442),.001*(1.25/.442),.015]
    assert probe['budget']['gate_device_parity']['max_abs_difference']<=1e-5
    if not NEW_GPU_PROBE:
        inherited=json.loads((HERE/'GPU_PROBE_REUSE_ADMISSION.json').read_text(encoding='utf-8'))
        assert inherited['status']=='PASS' and inherited['probe_receipt_sha256']==sha(HERE/'GPU_CONTRACT_PROBES_PASS.json')
    assert probe['validation']['CADP_final_calls']==7 and probe['validation']['native_final_calls']==12
    assert probe['remote_cleanup']['status']=='PASS'
    for n,r in probe['files'].items():
        assert sha(HERE/'probe_receipts'/probe['probe_id']/n)==r['sha256'],n
    names=[*locked,'PRE_GPU_CODE_SEAL.json','GPU_CONTRACT_PROBES_PASS.json','PROBE_REMOTE_CLEANUP.json',
           'admit_matrix.py','score_pipeline.py','report_phase.py','stage2c_protocol.py',
           'STAGE2C_FINAL_FULL_CONTRACT.json','FROZEN_RUNTIME_SHA256.json','SOURCE_REFERENCE_SHA256.json']
    assert [row['gamma_depth_effective'] for row in probe['budget']['endpoints']]==[.010,.001*(1.00/.442),.001*(1.25/.442),.015]
    assert probe['budget']['gate_device_parity']['max_abs_difference']<=1e-5
    if not NEW_GPU_PROBE:names.append('GPU_PROBE_REUSE_ADMISSION.json')
    if (HERE/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json').is_file():
        names.append('BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json')
    for n in names:
        if n.endswith('.py'):
            compile((HERE/n).read_bytes(),str(HERE/n),'exec')
    write(path,dict(status='CPU_GPU_CONTRACTS_VERIFIED_PRE_MATRIX',
        files={n:sha(HERE/n) for n in names},GT_read=False))
    print('PRE_MATRIX_SEALED',len(names),flush=True)


if __name__=='__main__':
    main()
