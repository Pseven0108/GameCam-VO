"""Linux CPU suite, bounded GPU field-copy pairs and real failure-state roundtrip."""
import json
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import PYTHON,remote,atomic

CODE=r'''
import json,os,pathlib,subprocess,sys,time,hashlib,shutil
spec=json.loads(sys.stdin.buffer.read());task=pathlib.Path(spec['remote_task']);root=task.parents[2]
temp=root/'cpu_test_tmp';temp.mkdir(exist_ok=True)
def dump(name,value):(root/name).write_text(json.dumps(value,indent=2)+'\n')
env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',
 TMPDIR=str(temp),TEMP=str(temp),TMP=str(temp),TASK011E_TEST_TMP=str(temp))
t=time.time()
p=subprocess.run([sys.executable,'-B','-m','unittest','discover','-p','test_*.py','-v'],cwd=task,env=env,capture_output=True)
cpu=dict(status='PASS' if p.returncode==0 else 'FAIL',exit_code=p.returncode,seconds=time.time()-t,
 stdout=p.stdout.decode(),stderr=p.stderr.decode())
dump('R10_CPU_REGRESSION.json',cpu)
assert p.returncode==0 and b'skipped=' not in p.stderr,p.stderr.decode()[-6000:]
sys.path.insert(0,str(task))
import torch
from observer_fields import cpu_shadow_fields
from stream_snapshot_io import state_manifest,compare_manifests,save_snapshot,load_snapshot,StreamReader,_decode_metadata_bytes,file_sha
from collect_snapshots import argument_manifest
from native_binding import verify_upstream_source,verify_candidate_identity
source=verify_upstream_source();ext=verify_candidate_identity();ext_hash=file_sha(ext)
gpu=[]
for case in range(12):
 slots=torch.tensor([0,2,11,17,31],dtype=torch.int64)
 a5=(torch.arange(5*45*80,dtype=torch.float32).reshape(5,45,80)%97)/100
 valid=((torch.arange(a5.numel()).reshape(a5.shape)+case)%7)!=0
 a5=torch.where(valid,a5,0.);a7=torch.where(a5>0,torch.full_like(a5,.4),0.)
 before=state_manifest((slots,a5,a7,valid))
 device=[x.to('cuda:0') for x in (slots,a5,a7,valid)]
 old=[torch.zeros((500,45,80),dtype=dtype,device='cuda:0') for dtype in (torch.float32,torch.float32,torch.bool)]
 for target,value in zip(old,device[1:]):target.index_copy_(0,device[0],value)
 host=cpu_shadow_fields((500,45,80),*[x.cpu() for x in device])
 assert all(torch.equal(x.cpu().view(torch.uint8),y.view(torch.uint8)) for x,y in zip(old,host)),'GPU/CPU auxiliary field mismatch'
 compare_manifests(before,state_manifest((slots,a5,a7,valid)))
 gpu.append(dict(case=case,full500_slot_three_fields_bitwise_equal=True,original_sources_unchanged=True))
 del old,host,device
torch.cuda.synchronize();torch.cuda.empty_cache()
dump('R10_GPU_OBSERVER_ADMISSION.json',dict(status='PASS',pairs=12,model_loaded=False,BA_called=False,cases=gpu))

# Read-only use of the old failed file: never accept or rewrite its invalid record.
failed=pathlib.Path(spec['failed_snapshot']['path']);digest=file_sha(failed)
assert digest==spec['failed_snapshot']['sha256']
rejected=False
try:load_snapshot(failed,map_location='cpu')
except ValueError as error:
 assert 'full-storage/layout/alias/scalar' in str(error)
 rejected=True
assert rejected,'Old corrupt auxiliary field must still be rejected'
with StreamReader(failed) as reader:
 reader.verify_all();reader.seek(0)
 payload=_decode_metadata_bytes(torch.load(reader,map_location='cpu',weights_only=True))
old_manifest=payload.pop('_storage_integrity')
args_before=state_manifest(payload['args']);argument_before=argument_manifest(payload['args'])
from uniform_control import coefficient_map,arm_config
import numpy as np
cache=task/'cache/val_039_00350-00413';meta=json.loads((cache/'CACHE_RECEIPT.json').read_text())
rows=payload['source_metadata']['frames'];slots=torch.tensor([r['source_slot'] for r in rows])
a5_source=[];cache_hashes=[]
for row in rows:
 ts=row['input_timestamp'];slot=row['source_slot'];path=cache/f'{ts:05d}.npz'
 locked=next(x for x in meta['records'] if x['timestamp']==ts)
 assert file_sha(path)==locked['sha256']
 with np.load(path,allow_pickle=False) as z:
  values,_=coefficient_map(z['native_depth'],z['flip_depth'][:,::-1],z['native_confidence'],z['tta_valid'],arm_config('A5'))
  value=torch.from_numpy(np.ascontiguousarray(values[3::8,3::8]))
 a5_source.append(torch.where(payload['native_valid'][slot]&(payload['args'][3][slot]>0),value,0.))
 cache_hashes.append(dict(timestamp=ts,sha256=locked['sha256']))
new_fields=cpu_shadow_fields(tuple(payload['a5'].shape),slots,torch.stack(a5_source),
 payload['a7'].index_select(0,slots),payload['native_valid'].index_select(0,slots))
derived=dict(payload);derived['a5'],derived['a7'],derived['native_valid']=new_fields
derived['source_metadata']=dict(payload['source_metadata'],
 diagnostic_derived_fixture=True,not_an_experiment_result=True,observer_auxiliary_storage='CPU_SOURCE_COPY_ZERO_INACTIVE_V1')
compare_manifests(args_before,state_manifest(derived['args']))
assert argument_before==argument_manifest(derived['args'])
testfile=temp/'R9_FAILURE_DERIVED_OBSERVER_ROUNDTRIP.pt.gcz'
assert not testfile.exists()
receipt=save_snapshot(derived,testfile,output_reserve=512*1024**2)
restored=load_snapshot(testfile,map_location='cpu',expected=receipt)
compare_manifests(state_manifest(derived),state_manifest(restored))
compare_manifests(args_before,state_manifest(restored['args']))
assert argument_before==argument_manifest(restored['args'])
assert file_sha(failed)==digest,'Sealed R9 partial changed'
assert file_sha(ext)==ext_hash
verify_upstream_source()
proof=dict(status='PASS',derived_fixture_only=True,not_an_experiment_success=True,
 old_failed_snapshot_rejected=True,failed_snapshot_unchanged=True,
 original_30_argument_full_storages_layout_alias_scalar_unchanged=True,
 compressed_full_roundtrip=True,receipt=receipt,cache_hashes=cache_hashes,
 corrected_a5_sha256=state_manifest(dict(a5=new_fields[0]))['storages'][0]['sha256'],
 original_extension_unchanged=True,frozen_source_unchanged=True)
dump('R10_REAL_FAILURE_DERIVED_ROUNDTRIP.json',proof)
assert testfile.parent.resolve()==temp.resolve() and file_sha(testfile)==receipt['sha256']
testfile.unlink() # Only this invocation's verified temporary diagnostic output.
proof['only_new_test_temporary_file_removed']=True
dump('R10_REAL_FAILURE_DERIVED_ROUNDTRIP.json',proof)
print(json.dumps(dict(cpu=cpu,gpu=dict(status='PASS',pairs=12,cases=gpu),real_state=proof,
 disk_free_GiB=shutil.disk_usage(task).free/1024**3)))
'''

if __name__=='__main__':
    prep=json.loads((BASE/'R10_PREPARATION.json').read_text(encoding='utf-8'))
    failure=json.loads((BASE/'R9_SEALED_FAILURE_VERIFICATION.json').read_text(encoding='utf-8'))
    atomic(BASE/'reports/ADMISSION_INPUT.json',dict(remote_task=prep['remote_task'],failed_snapshot=failure['partial']))
    (BASE/'reports/ADMISSION_REMOTE_SOURCE.py').write_text(CODE,encoding='utf-8')
    result=json.loads(remote(CODE,json.dumps(dict(remote_task=prep['remote_task'],failed_snapshot=failure['partial'])).encode(),timeout=600,python=PYTHON))
    atomic(BASE/'reports/R10_DEPLOYMENT_ADMISSION.json',result)
    print(json.dumps(dict(cpu=result['cpu']['status'],cpu_tail=result['cpu']['stderr'][-500:],
        gpu=result['gpu']['status'],pairs=result['gpu']['pairs'],real_state=result['real_state'],
        free_GiB=result['disk_free_GiB']),indent=2))
