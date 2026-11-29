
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
  value=torch.as_tensor(np.ascontiguousarray(values[3::8,3::8]),dtype=torch.float32)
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
