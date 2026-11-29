"""Finish real-state admission after correcting the diagnostic cache FP32 cast.

The first diagnostic assembly omitted the production observer's explicit FP32
cast. Its fail-closed dtype rejection is retained; no candidate code changed.
The already successful Linux107 and GPU12 checks are reused, not rerun.
"""
import json
from pathlib import Path
from validate_r10 import CODE,BASE,remote,atomic,PYTHON

if __name__=='__main__':
    prep=json.loads((BASE/'R10_PREPARATION.json').read_text(encoding='utf-8'))
    failure=json.loads((BASE/'R9_SEALED_FAILURE_VERIFICATION.json').read_text(encoding='utf-8'))
    real=CODE.split('# Read-only use of the old failed file:',1)[1]
    real='# Read-only use of the old failed file:'+real
    real=real.replace("value=torch.from_numpy(np.ascontiguousarray(values[3::8,3::8]))",
        "value=torch.as_tensor(np.ascontiguousarray(values[3::8,3::8]),dtype=torch.float32)")
    prologue=r'''
import json,os,pathlib,subprocess,sys,time,hashlib,shutil
spec=json.loads(sys.stdin.buffer.read());task=pathlib.Path(spec['remote_task']);root=task.parents[2]
temp=root/'cpu_test_tmp'
def dump(name,value):(root/name).write_text(json.dumps(value,indent=2)+'\n')
sys.path.insert(0,str(task))
import torch
from observer_fields import cpu_shadow_fields
from stream_snapshot_io import state_manifest,compare_manifests,save_snapshot,load_snapshot,StreamReader,_decode_metadata_bytes,file_sha
from collect_snapshots import argument_manifest
from native_binding import verify_upstream_source,verify_candidate_identity
source=verify_upstream_source();ext=verify_candidate_identity();ext_hash=file_sha(ext)
cpu=json.loads((root/'R10_CPU_REGRESSION.json').read_text())
gpu=json.loads((root/'R10_GPU_OBSERVER_ADMISSION.json').read_text())['cases']
assert cpu['status']=='PASS' and len(gpu)==12
'''
    code=prologue+real
    (BASE/'reports/REAL_STATE_ADMISSION_CORRECTED_SOURCE.py').write_text(code,encoding='utf-8')
    atomic(BASE/'reports/ADMISSION_FIRST_DIAGNOSTIC_STOP.json',dict(
        status='FAIL_CLOSED_DIAGNOSTIC_DTYPE',production_candidate_changed=False,
        reason='CPU reconstruction omitted native observer explicit dtype=torch.float32; helper rejected source dtype',
        first_Linux107_and_GPU12_checks_preserved=True,formal_models_started=0))
    result=json.loads(remote(code,json.dumps(dict(remote_task=prep['remote_task'],failed_snapshot=failure['partial'])).encode(),timeout=400,python=PYTHON))
    atomic(BASE/'reports/R10_DEPLOYMENT_ADMISSION.json',result)
    print(json.dumps(dict(cpu=result['cpu']['status'],cpu_tail=result['cpu']['stderr'][-350:],
        gpu=result['gpu']['status'],pairs=result['gpu']['pairs'],real_state=result['real_state'],free_GiB=result['disk_free_GiB']),indent=2))
