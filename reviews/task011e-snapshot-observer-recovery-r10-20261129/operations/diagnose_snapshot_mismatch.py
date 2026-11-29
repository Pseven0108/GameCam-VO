"""Read-only forensic comparison of R9's sealed failed compressed snapshot."""
import datetime
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote, atomic, PYTHON

CODE = r'''
import os
os.environ['CUDA_VISIBLE_DEVICES']=''
import sys,json,time,pathlib
root=pathlib.Path('/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_R9_0bfeaf073183444e96d622d2debed3e1')
task=root/'repo/experiments/TASK011E'
sys.path.insert(0,str(task))
import stream_snapshot_io as sio
paths=sorted((task/'fixed_state/snapshots').rglob('*.partial'))
if len(paths)!=1:
    raise RuntimeError('Require exactly one sealed failure partial, found: '+repr([str(p) for p in paths]))
path=paths[0];before=path.stat();digest=sio.file_sha(path)
started=time.time()
import torch
if torch.cuda.is_initialized():raise RuntimeError('CPU diagnostic initialized CUDA')
with sio.StreamReader(path) as reader:
    verified=reader.verify_all();reader.seek(0)
    payload=sio._decode_metadata_bytes(torch.load(reader,map_location='cpu',weights_only=True))
expected=payload.pop('_storage_integrity')
actual=sio.state_manifest(payload)
def normalized(x):
    x=json.loads(json.dumps(x))
    for section in ('tensors','storages'):
        for row in x[section]:row.pop('device',None)
    return x
e,a=normalized(expected),normalized(actual)
differences=[]
for section in ('tensors','storages'):
    if len(e[section])!=len(a[section]):
        differences.append(dict(section=section,kind='COUNT',expected=len(e[section]),actual=len(a[section])))
    for i,(left,right) in enumerate(zip(e[section],a[section])):
        if left!=right:
            fields={k:dict(expected=left.get(k),actual=right.get(k)) for k in sorted(set(left)|set(right)) if left.get(k)!=right.get(k)}
            row=dict(section=section,index=i,fields=fields)
            if section=='tensors':row['path']=left['path']
            else:
                row['expected_tensor_paths']=[t['path'] for t in e['tensors'] if t['alias_group']==left['alias_group']]
                row['actual_tensor_paths']=[t['path'] for t in a['tensors'] if t['alias_group']==right['alias_group']]
            differences.append(row)
if e['scalar_and_container_sha256']!=a['scalar_and_container_sha256']:
    differences.append(dict(section='scalar_and_container_sha256',expected=e['scalar_and_container_sha256'],actual=a['scalar_and_container_sha256']))
after=path.stat();after_digest=sio.file_sha(path)
result=dict(when_unix=time.time(),path=str(path),bytes=before.st_size,sha256=digest,
    source_unchanged=(before.st_size==after.st_size and before.st_mtime_ns==after.st_mtime_ns and digest==after_digest),
    cpu_only=not torch.cuda.is_initialized(),torch_version=torch.__version__,stream_verification=verified,
    elapsed_seconds=time.time()-started,normalized_manifests_equal=(e==a),differences=differences,
    expected_manifest=expected,actual_manifest=actual,
    record_identity={k:payload[k] for k in ('sequence','seed','call','phase','attempt_id')})
print(json.dumps(result,allow_nan=False))
'''

if __name__ == '__main__':
    result = json.loads(remote(CODE, timeout=300, python=PYTHON))
    path = BASE / 'evidence' / 'R9_FAILED_SNAPSHOT_MANIFEST_DIAGNOSIS.json'
    if path.exists():
        raise FileExistsError(path)
    atomic(path, result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('expected_manifest','actual_manifest')}, indent=2))
