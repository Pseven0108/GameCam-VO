"""Lossless NPZ output with exact compressed-size admission.

No temporary uncompressed file, no rounding/quantization and no optimization
changes. The 10 GiB disk floor is checked before and during the only disk write.
Compression happens in CPU RAM, available on the approved 100 GiB container.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import zipfile
from pathlib import Path

FLOOR=10*1024**3
MARGIN=16*1024**2
CHUNK=8*1024**2


def sha_array(value):
    import numpy as np
    array=np.asarray(value)
    return {'shape':list(array.shape),'dtype':str(array.dtype),
            'sha256':hashlib.sha256(array.tobytes(order='C')).hexdigest()}


def lzma_npz(values):
    """Standard NumPy-readable NPZ; lossless storage-only capacity fallback."""
    import numpy as np
    payload=io.BytesIO()
    with zipfile.ZipFile(payload,'w',compression=zipfile.ZIP_LZMA,allowZip64=True) as archive:
        for key,value in values.items():
            with archive.open(key+'.npy','w',force_zip64=True) as member:
                np.lib.format.write_array(member,np.asarray(value),allow_pickle=False)
    return payload


def save_video_npz(file,*args,floor=FLOOR,margin=MARGIN,disk_usage=shutil.disk_usage,**kwargs):
    import numpy as np
    path=Path(file)
    values={**{f'arr_{i}':v for i,v in enumerate(args)},**kwargs}
    if path.exists():return append_native_scale(path,values,floor=floor,margin=margin,disk_usage=disk_usage)
    for key,value in values.items():
        if np.asarray(value).dtype.hasobject:raise TypeError('Object array is not allowed: '+key)
    logical=sum(np.asarray(v).nbytes for v in values.values())
    hashes={k:sha_array(v) for k,v in values.items()}
    payload=io.BytesIO()
    # NumPy's standard lossless ZIP codec; no source/model state is changed.
    np.savez_compressed(payload,**values)
    exact=payload.tell();free=disk_usage(path.parent).free
    codec='numpy.savez_compressed';attempted=[{'codec':codec,'bytes':exact}]
    # Keep the default writer whenever it fits. If not, try a stronger standard
    # ZIP codec in RAM before failing; do not discard an otherwise valid BA state
    # just because the default storage compression was insufficient.
    if free < floor+exact+margin and free > floor+margin+65536:
        payload.close();payload=lzma_npz(values);exact=payload.tell()
        codec='standard_npz_zip_lzma';attempted.append({'codec':codec,'bytes':exact})
        free=disk_usage(path.parent).free
    receipt={'codec':codec,'attempted_compressions':attempted,'logical_bytes':logical,
             'compressed_bytes':exact,'free_before_bytes':free,
             'floor_bytes':floor,'margin_bytes':margin,'arrays':hashes,
             'uncompressed_disk_temporary':False,'compression_location':'CPU_RAM'}
    if free < floor+exact+margin:
        receipt['status']='STORAGE_BLOCKED_BEFORE_WRITE'
        path.with_suffix('.storage.blocked.json').write_text(json.dumps(receipt,indent=2))
        raise RuntimeError(f'STORAGE_BLOCKED: actual compressed video needs {exact} bytes, free {free}, floor {floor}, margin {margin}')
    payload.seek(0)
    with path.open('xb') as dest:
        while True:
            block=payload.read(CHUNK)
            if not block:break
            if disk_usage(path.parent).free < floor+len(block)+margin:
                raise RuntimeError('STORAGE_BLOCKED: disk changed during compressed write; partial output retained')
            dest.write(block)
        dest.flush();os.fsync(dest.fileno())
    payload.close()
    with np.load(path,allow_pickle=False) as saved:
        actual={k:sha_array(saved[k]) for k in saved.files}
    if actual!=hashes:raise RuntimeError('Lossless NPZ round-trip failed')
    receipt.update(status='SAVED_AND_ROUNDTRIP_VERIFIED',file_bytes=path.stat().st_size,
                   free_after_bytes=disk_usage(path.parent).free,roundtrip_pass=True)
    path.with_suffix('.storage.json').write_text(json.dumps(receipt,indent=2))
    print('[LOSSLESS-VIDEO] '+json.dumps({k:v for k,v in receipt.items() if k!='arrays'}),flush=True)
    return receipt


def append_native_scale(path,values,*,floor,margin,disk_usage):
    """Allow only official kf_traj_eval's metadata-only `scale` addition.

    Previously written image/depth/pose members remain byte-for-byte unchanged.
    Arbitrary overwrites or changed arrays fail closed.
    """
    import numpy as np
    receipt_path=path.with_suffix('.storage.json')
    if not receipt_path.is_file():raise FileExistsError('Refusing to overwrite an unowned saved video: '+str(path))
    receipt=json.loads(receipt_path.read_text())
    with np.load(path,allow_pickle=False) as saved:
        existing={k:sha_array(saved[k]) for k in saved.files}
    proposed={k:sha_array(v) for k,v in values.items()}
    if receipt['arrays']!=existing or set(proposed)-set(existing)!={'scale'} or any(proposed.get(k)!=v for k,v in existing.items()):
        raise FileExistsError('Only an unchanged video plus official scale metadata may be appended')
    scale=np.asarray(values['scale'])
    if scale.ndim!=0 or not np.isfinite(scale).all():raise ValueError('Invalid native evaluation scale metadata')
    payload=io.BytesIO();np.lib.format.write_array(payload,scale,allow_pickle=False)
    with zipfile.ZipFile(path,'r') as archive:
        if archive.testzip() is not None:raise RuntimeError('Existing video CRC failed')
        overhead=len(archive.infolist())*256+65536
    if disk_usage(path.parent).free < floor+payload.tell()+overhead+margin:
        raise RuntimeError('STORAGE_BLOCKED: metadata append would breach 10GiB reserve')
    with zipfile.ZipFile(path,'a',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('scale.npy',payload.getvalue())
    with np.load(path,allow_pickle=False) as saved:
        actual={k:sha_array(saved[k]) for k in saved.files}
    if actual!=proposed:raise RuntimeError('Metadata append array hash mismatch')
    with path.with_suffix('.storage.history.jsonl').open('a') as history:history.write(json.dumps(receipt)+'\n')
    receipt.update(arrays=actual,file_bytes=path.stat().st_size,compressed_bytes=path.stat().st_size,
                   native_scale_metadata_appended=True,original_array_members_unchanged=True,
                   free_after_bytes=disk_usage(path.parent).free,roundtrip_pass=True)
    receipt_path.write_text(json.dumps(receipt,indent=2))
    print('[LOSSLESS-VIDEO] Official scale appended without rewriting image/depth/pose arrays.',flush=True)
    return receipt
