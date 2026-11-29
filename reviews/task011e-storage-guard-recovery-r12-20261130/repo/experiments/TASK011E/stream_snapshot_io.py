"""Indexed, lossless torch-serialization byte stream; never stages a raw file.

No torch/model/CUDA import occurs at module import. Compression uses Python's
existing zlib binding, not a new dependency or native BA extension. Independently
compressed bounded blocks permit the seekable reads required by torch.load.
"""
import bisect
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import zlib

MAGIC=b'GAMECAM_SNAPSHOT_STREAM_V1\n'
END=b'GCS1END!'
FOOTER=struct.Struct('<Q32s8s')
MINIMUM_FREE=10*1024**3
BLOCK_SIZE=4*1024**2
MAX_INDEX=16*1024**2


class SpaceFloorError(RuntimeError):
    pass


def file_sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as reader:
        for block in iter(lambda:reader.read(BLOCK_SIZE),b''):digest.update(block)
    return digest.hexdigest()


class StreamWriter:
    """torch.save file-like sink with <=4MiB raw buffering and disk guards."""
    def __init__(self,path,minimum_free=MINIMUM_FREE,space_provider=None,wait_for_space=None,output_reserve=0):
        self.path=Path(path)
        if minimum_free<MINIMUM_FREE:raise ValueError('The10GiB safety floor is immutable')
        self.minimum_free=minimum_free
        if output_reserve<0:raise ValueError('Negative output reserve')
        self.output_reserve=output_reserve
        self.space_provider=space_provider or (lambda:shutil.disk_usage(self.path.parent).free)
        self.wait_for_space=wait_for_space;self.backpressure_seconds=0.
        self.frames=[];self.pending=bytearray();self.raw_sha=hashlib.sha256()
        self.raw_bytes=0;self.closed=False;self.max_pending_bytes=0
        self.file=self.path.open('xb')
        try:self._emit(MAGIC)
        except BaseException:self.file.close();raise

    def _emit(self,data):
        view=memoryview(data)
        for offset in range(0,len(view),BLOCK_SIZE):
            block=view[offset:offset+BLOCK_SIZE]
            # Includes file-system metadata/allocation slack. Guard every
            # compressed write, not the fictitious uncompressed2.8GB size.
            required=self.minimum_free+self.output_reserve+len(block)+1024**2
            # Use the same capacity observation for the wait decision and
            # admission. Two unconditional reads allowed metadata allocation
            # between reads to fail without ever invoking archive backpressure.
            available=self.space_provider()
            if available<required and self.wait_for_space is not None:
                # Wait for one extra bounded block above the immutable reserve
                # so receipt/log metadata does not consume the entire margin.
                self.backpressure_seconds+=self.wait_for_space(required+BLOCK_SIZE)
                available=self.space_provider()
            if available<required:
                raise SpaceFloorError('SNAPSHOT_COMPRESSED_STORAGE_BLOCKED: retain10GiB; '
                    f'required={required}; observed_free={available}')
            self.file.write(block);self.file.flush()
            if self.space_provider()<self.minimum_free:
                raise SpaceFloorError('Concurrent filesystem consumption crossed floor; preserve partial')

    def _frame(self,raw):
        compressed=zlib.compress(raw,1)
        row=dict(raw_offset=self.raw_bytes,raw_bytes=len(raw),file_offset=self.file.tell(),
            compressed_bytes=len(compressed),raw_sha256=hashlib.sha256(raw).hexdigest(),
            compressed_sha256=hashlib.sha256(compressed).hexdigest())
        self._emit(compressed);self.frames.append(row)
        self.raw_sha.update(raw);self.raw_bytes+=len(raw)

    def write(self,data):
        if self.closed:raise ValueError('Snapshot stream closed')
        # Keep native serializer write boundaries. Large stable storages then
        # have identical compressed blocks across snapshots, permitting a
        # byte-exact, deduplicated local archive without changing the snapshot.
        if self.pending:self._frame(self.pending);self.pending.clear()
        data=memoryview(data).cast('B');length=len(data)
        while len(data):
            take=min(BLOCK_SIZE-len(self.pending),len(data))
            self.pending.extend(data[:take]);data=data[take:]
            self.max_pending_bytes=max(self.max_pending_bytes,len(self.pending))
            if len(self.pending)==BLOCK_SIZE:
                self._frame(self.pending);self.pending.clear()
        return length

    def flush(self):
        if not self.file.closed:self.file.flush()

    def finish(self):
        if self.closed:raise ValueError('Duplicate finalization')
        if self.pending:self._frame(self.pending);self.pending.clear()
        index=dict(format='GAMECAM_SNAPSHOT_STREAM_V1',codec='zlib-level1',
            raw_bytes=self.raw_bytes,raw_sha256=self.raw_sha.hexdigest(),
            block_size=BLOCK_SIZE,frames=self.frames)
        raw=json.dumps(index,separators=(',',':'),allow_nan=False).encode('utf-8')
        if len(raw)>MAX_INDEX:raise RuntimeError('Snapshot index exceeds bound')
        self._emit(raw);self._emit(FOOTER.pack(len(raw),hashlib.sha256(raw).digest(),END))
        self.file.flush();os.fsync(self.file.fileno());self.file.close();self.closed=True
        return dict(format=index['format'],codec=index['codec'],raw_bytes=self.raw_bytes,
            raw_sha256=index['raw_sha256'],blocks=len(self.frames),
            bytes=self.path.stat().st_size,sha256=file_sha(self.path),
            maximum_raw_buffer_bytes=self.max_pending_bytes,archive_backpressure_seconds=self.backpressure_seconds,
            reserved_for_native_output_bytes=self.output_reserve,safety_floor_bytes=self.minimum_free)

    def abort(self):
        # Keep the unique partial file as failure evidence; never auto-delete.
        if not self.file.closed:self.file.close()
        self.closed=True


class StreamReader(io.RawIOBase):
    """Seekable file-like uncompressed view, holding one bounded frame in RAM."""
    def __init__(self,path):
        super().__init__()
        self.path=Path(path) if isinstance(path,(str,os.PathLike)) else None
        self.file=self.path.open('rb') if self.path is not None else path
        try:
            self.file.seek(0,2);self.size=self.file.tell();self.file.seek(0)
            if self.file.read(len(MAGIC))!=MAGIC:raise ValueError('Unknown snapshot compression format')
            if self.size<len(MAGIC)+FOOTER.size:raise ValueError('Truncated snapshot stream')
            self.file.seek(-FOOTER.size,2);length,digest,end=FOOTER.unpack(self.file.read(FOOTER.size))
            if end!=END or not 0<length<=MAX_INDEX:raise ValueError('Missing/invalid snapshot commit footer')
            start=self.size-FOOTER.size-length
            if start<len(MAGIC):raise ValueError('Invalid index range')
            self.file.seek(start);raw=self.file.read(length)
            if hashlib.sha256(raw).digest()!=digest:raise ValueError('Snapshot index hash mismatch')
            self.index=json.loads(raw);self.frames=self.index['frames']
            if self.index['format']!='GAMECAM_SNAPSHOT_STREAM_V1' or self.index['codec']!='zlib-level1':
                raise ValueError('Unsupported format/codec')
            raw_offset=0;file_offset=len(MAGIC)
            for row in self.frames:
                if row['raw_offset']!=raw_offset or row['file_offset']!=file_offset:raise ValueError('Noncontiguous block index')
                if not 0<row['raw_bytes']<=BLOCK_SIZE:raise ValueError('Invalid raw block size')
                if not 0<row['compressed_bytes']<=BLOCK_SIZE+65536:raise ValueError('Invalid compressed block size')
                raw_offset+=row['raw_bytes'];file_offset+=row['compressed_bytes']
            if raw_offset!=self.index['raw_bytes'] or file_offset!=start:raise ValueError('Snapshot length mismatch')
            self.raw_offsets=[row['raw_offset'] for row in self.frames]
            self.position=0;self.cached_index=None;self.cached_data=None
        except BaseException:
            self.file.close();raise

    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        position=offset if whence==0 else self.position+offset if whence==1 else self.index['raw_bytes']+offset if whence==2 else -1
        if position<0:raise ValueError('Invalid seek')
        self.position=position;return position

    def _block(self,index):
        if self.cached_index==index:return self.cached_data
        row=self.frames[index];self.file.seek(row['file_offset']);compressed=self.file.read(row['compressed_bytes'])
        if len(compressed)!=row['compressed_bytes'] or hashlib.sha256(compressed).hexdigest()!=row['compressed_sha256']:
            raise ValueError('Compressed snapshot block hash mismatch')
        decoder=zlib.decompressobj()
        raw=decoder.decompress(compressed,row['raw_bytes']+1)
        if len(raw)!=row['raw_bytes'] or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError('Invalid compressed snapshot block')
        if hashlib.sha256(raw).hexdigest()!=row['raw_sha256']:raise ValueError('Raw snapshot block hash mismatch')
        self.cached_index=index;self.cached_data=raw;return raw

    def read(self,size=-1):
        if size is None or size<0:size=self.index['raw_bytes']-self.position
        size=min(size,max(0,self.index['raw_bytes']-self.position))
        result=[]
        while size:
            index=bisect.bisect_right(self.raw_offsets,self.position)-1
            raw=self._block(index);offset=self.position-self.frames[index]['raw_offset']
            take=min(size,len(raw)-offset);result.append(raw[offset:offset+take]);size-=take;self.position+=take
        return b''.join(result)

    def readinto(self,buffer):
        data=self.read(len(buffer));buffer[:len(data)]=data;return len(data)

    def verify_all(self):
        digest=hashlib.sha256()
        for index in range(len(self.frames)):digest.update(self._block(index))
        if digest.hexdigest()!=self.index['raw_sha256']:raise ValueError('Full uncompressed snapshot hash mismatch')
        return dict(raw_bytes=self.index['raw_bytes'],raw_sha256=digest.hexdigest(),blocks=len(self.frames))

    def close(self):
        if not self.file.closed:self.file.close()
        super().close()


def state_manifest(payload):
    """Hash full unique Tensor storages, layout/alias graph and scalar tree."""
    import torch
    storages=[];tensors=[];seen={}
    def visit(value,path):
        if torch.is_tensor(value):
            if value.layout!=torch.strided:raise ValueError('Only native dense-strided tensors are admitted')
            storage=value.untyped_storage();key=(str(value.device),storage._cdata)
            group=seen.get(key)
            if group is None:
                group=len(storages);seen[key]=group;digest=hashlib.sha256();n=storage.nbytes()
                byte_view=torch.empty(0,dtype=torch.uint8,device=value.device).set_(storage,0,(n,),(1,))
                for offset in range(0,n,BLOCK_SIZE):
                    array=byte_view[offset:offset+BLOCK_SIZE].detach().cpu().numpy()
                    digest.update(memoryview(array))
                storages.append(dict(alias_group=group,bytes=n,sha256=digest.hexdigest(),device=str(value.device)))
            row=dict(path=path,dtype=str(value.dtype),shape=list(value.shape),stride=list(value.stride()),
                storage_offset=value.storage_offset(),alias_group=group,device=str(value.device),
                requires_grad=value.requires_grad,is_conj=value.is_conj(),is_neg=value.is_neg())
            tensors.append(row);return dict(kind='tensor',index=len(tensors)-1)
        if isinstance(value,dict):
            return dict(kind='dict',items=[[visit(key,path+'.key'),visit(item,path+'.'+str(key))] for key,item in value.items()])
        if isinstance(value,(list,tuple)):
            return dict(kind=type(value).__name__,items=[visit(item,path+'.'+str(i)) for i,item in enumerate(value)])
        if isinstance(value,float):return dict(kind='float',bits=struct.pack('!d',value).hex())
        if isinstance(value,(bool,int,str)) or value is None:return dict(kind=type(value).__name__,value=value)
        if isinstance(value,bytes):return dict(kind='bytes',value=value.hex())
        raise ValueError('Unregistered snapshot value type: '+type(value).__name__+' at '+path)
    tree=visit(payload,'root')
    raw=json.dumps(tree,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')
    return dict(scalar_and_container_sha256=hashlib.sha256(raw).hexdigest(),tensors=tensors,storages=storages)


def compare_manifests(expected,actual,remapped_devices=False):
    if remapped_devices:
        def normalize(value):
            result=json.loads(json.dumps(value))
            for section in ('tensors','storages'):
                for row in result[section]:row.pop('device',None)
            return result
        equal=normalize(expected)==normalize(actual)
    else:equal=expected==actual
    if not equal:raise ValueError('Snapshot full-storage/layout/alias/scalar integrity mismatch')


_BYTES_TAG='__gamecam_snapshot_bytes_v1__'


def _encode_metadata_bytes(value):
    # PyTorch2.1's weights-only loader cannot load the Python2-style
    # _codecs.encode reducer used by pickle for bytes. Hex is a safe builtin
    # representation, decoded before integrity checks. Tensors are untouched.
    if isinstance(value,bytes):return {_BYTES_TAG:value.hex()}
    if isinstance(value,dict):
        if _BYTES_TAG in value:raise ValueError('Reserved metadata codec key')
        if any(isinstance(key,bytes) for key in value):raise ValueError('Bytes dictionary keys are not native metadata')
        return {key:_encode_metadata_bytes(item) for key,item in value.items()}
    if isinstance(value,list):return [_encode_metadata_bytes(item) for item in value]
    if isinstance(value,tuple):return tuple(_encode_metadata_bytes(item) for item in value)
    return value


def _decode_metadata_bytes(value):
    if isinstance(value,dict):
        if set(value)=={_BYTES_TAG}:return bytes.fromhex(value[_BYTES_TAG])
        return {key:_decode_metadata_bytes(item) for key,item in value.items()}
    if isinstance(value,list):return [_decode_metadata_bytes(item) for item in value]
    if isinstance(value,tuple):return tuple(_decode_metadata_bytes(item) for item in value)
    return value


def save_snapshot(record,path,minimum_free=MINIMUM_FREE,space_provider=None,wait_for_space=None,output_reserve=0):
    import torch
    if '_storage_integrity' in record:raise ValueError('Reserved integrity field')
    integrity=state_manifest(record)
    payload=dict(record,_storage_integrity=integrity)
    encoded=_encode_metadata_bytes(payload)
    writer=StreamWriter(path,minimum_free,space_provider,wait_for_space,output_reserve)
    try:
        torch.save(encoded,writer)
        receipt=writer.finish()
        receipt.update(full_tensor_count=len(integrity['tensors']),unique_storages=len(integrity['storages']),
            unique_storage_bytes=sum(row['bytes'] for row in integrity['storages']),
            state_manifest_sha256=hashlib.sha256(json.dumps(integrity,sort_keys=True,separators=(',',':')).encode()).hexdigest())
        return receipt
    except BaseException:writer.abort();raise


def load_snapshot(path,map_location='cpu',expected=None):
    """Shared reader for audit and future authorized FSR; no BA is executed."""
    import torch
    path=Path(path)
    archived=path.name.endswith('.archive.json')
    if archived:
        from archive_store import ArchivedFile
        source=ArchivedFile(path)
        if expected:
            if source.size!=expected['bytes'] or source.verify_file()!=expected['sha256']:
                source.close();raise ValueError('Registered archived snapshot hash/size mismatch')
        compressed=True
    else:
        source=path
        if expected:
            if path.stat().st_size!=expected['bytes'] or file_sha(path)!=expected['sha256']:
                raise ValueError('Registered compressed snapshot hash/size mismatch')
        with path.open('rb') as probe:compressed=probe.read(len(MAGIC))==MAGIC
    if not compressed:
        # Sealed historical torch snapshots remain readable without rewriting.
        return torch.load(path,map_location=map_location,weights_only=True)
    with StreamReader(source) as reader:
        verification=reader.verify_all();reader.seek(0)
        payload=_decode_metadata_bytes(torch.load(reader,map_location=map_location,weights_only=True))
    if '_storage_integrity' not in payload:raise ValueError('Missing full state integrity certificate')
    integrity=payload.pop('_storage_integrity')
    compare_manifests(integrity,state_manifest(payload),remapped_devices=map_location is not None)
    if expected and expected.get('raw_sha256')!=verification['raw_sha256']:
        raise ValueError('Registered raw serialization hash mismatch')
    return payload
