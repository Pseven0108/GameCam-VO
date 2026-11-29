"""Compare the sealed A5 observer field to the exact cached CPU construction."""
import json
from pathlib import Path
from diagnose_snapshot_mismatch import CODE, BASE, remote, atomic, PYTHON

EXTRA = r'''
import numpy as np,hashlib,re
from uniform_control import coefficient_map,arm_config
from native_binding import verify_upstream_source
source=verify_upstream_source()
depth_source=(source/'src/depth_video.py').read_text()
slice_lines=[line.strip() for line in depth_source.splitlines() if 'slice_h' in line or 'slice_w' in line]
if not any('slice(self.down_scale//2-1,' in line.replace(' ','') for line in slice_lines):
    raise RuntimeError('Verify native 3::8 sampling before recomputation: '+repr(slice_lines))
window='val_039_00350-00413';cache=task/'cache'/window
meta=json.loads((cache/'CACHE_RECEIPT.json').read_text())
field=payload['a5'];nv=payload['native_valid'];mono=payload['args'][3]
scale=360//field.shape[-2]
if scale!=8 or scale!=640//field.shape[-1]:raise RuntimeError('Native downscale changed')
reconstructed=torch.zeros_like(field)
cache_proofs=[]
for row in payload['source_metadata']['frames']:
    slot=row['source_slot'];ts=row['input_timestamp']
    p=cache/f'{ts:05d}.npz'
    receipt=next(x for x in meta['records'] if x['timestamp']==ts)
    if sio.file_sha(p)!=receipt['sha256']:raise RuntimeError('Cache changed')
    with np.load(p,allow_pickle=False) as z:
        s,_=coefficient_map(z['native_depth'],z['flip_depth'][:,::-1],z['native_confidence'],z['tta_valid'],arm_config('A5'))
        sampled=torch.from_numpy(np.ascontiguousarray(s[3::8,3::8]))
    reconstructed[slot]=torch.where(nv[slot]&(mono[slot]>0),sampled,0.)
    cache_proofs.append(dict(slot=slot,timestamp=ts,sha256=receipt['sha256']))
flat=field.flatten();ref=reconstructed.flatten();changed=flat.view(torch.int32)!=ref.view(torch.int32)
idx=torch.nonzero(changed,as_tuple=False).flatten()
actual_sha=sio.state_manifest(dict(a5=field))['storages'][0]['sha256']
reference_sha=sio.state_manifest(dict(a5=reconstructed))['storages'][0]['sha256']
expected_sha=expected['storages'][13]['sha256']
samples=[]
for i in idx[:24].tolist():
    samples.append(dict(flat_index=i,slot=i//3600,y=(i%3600)//80,x=i%80,
        stored=float(flat[i]),reconstructed=float(ref[i]),
        stored_bits=int(flat.view(torch.int32)[i]),reference_bits=int(ref.view(torch.int32)[i])))
result['a5_diagnosis']=dict(sampling_source_lines=slice_lines,shape=list(field.shape),dtype=str(field.dtype),
    stored_sha256=actual_sha,reconstructed_sha256=reference_sha,recorded_manifest_sha256=expected_sha,
    recomputation_matches_saved_tensor=reference_sha==actual_sha,recomputation_matches_manifest=reference_sha==expected_sha,
    mismatch_elements=int(idx.numel()),max_absolute_difference=float((flat-ref).abs().max()),
    stored_finite=bool(torch.isfinite(field).all()),stored_min=float(field.min()),stored_max=float(field.max()),
    samples=samples,source_metadata=payload['source_metadata'],cache_proofs=cache_proofs)
print(json.dumps(result,allow_nan=False))
'''

if __name__ == '__main__':
    code=CODE.replace('print(json.dumps(result,allow_nan=False))',EXTRA)
    result=json.loads(remote(code, timeout=300, python=PYTHON))
    out=BASE/'evidence/R9_FAILED_A5_CONTENT_DIAGNOSIS.json'
    if out.exists():raise FileExistsError(out)
    atomic(out,result)
    print(json.dumps(result['a5_diagnosis'],indent=2))
