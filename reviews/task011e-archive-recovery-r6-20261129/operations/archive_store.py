"""Private local, byte-exact archive with immutable shared compressed blocks.

No historical server output is removed by this module. A separate pinned
transport may reclaim an R4 temporary file only after independently verified
local archival and a matching, durable receipt.
"""
import base64
import bisect
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
from stream_snapshot_io import BLOCK_SIZE,FOOTER,MAGIC,MINIMUM_FREE,StreamReader,file_sha


def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    partial=path.with_suffix(path.suffix+'.partial')
    with partial.open('x',encoding='utf-8') as writer:
        json.dump(value,writer,indent=2,allow_nan=False);writer.write('\n');writer.flush();os.fsync(writer.fileno())
    if path.exists():raise FileExistsError('Archive manifest already exists')
    partial.rename(path)


def store_file(source,root,logical_path,expected_sha,expected_bytes,snapshot=False):
    source=Path(source);root=Path(root);root.mkdir(parents=True,exist_ok=True)
    logical=logical_path.replace('\\','/')
    if logical.startswith('/') or '..' in logical.split('/'):raise ValueError('Invalid archive logical path')
    key=hashlib.sha256(logical.encode()).hexdigest();manifest=root/'manifests'/(key+'.archive.json')
    if manifest.exists():
        with ArchivedFile(manifest) as archive:
            if archive.size!=expected_bytes or archive.verify_file()!=expected_sha:raise ValueError('Existing archive drift')
        return manifest
    if source.stat().st_size!=expected_bytes or file_sha(source)!=expected_sha:raise ValueError('Transferred file drift')
    objects=root/'objects';objects.mkdir(exist_ok=True)
    segments=[];new_bytes=0
    def put(raw,offset):
        nonlocal new_bytes
        digest=hashlib.sha256(raw).hexdigest();target=objects/digest[:2]/(digest+'.bin')
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            if target.stat().st_size!=len(raw) or file_sha(target)!=digest:raise ValueError('Immutable archive object corrupted')
        else:
            if shutil.disk_usage(root).free<MINIMUM_FREE+len(raw)+1024**2:raise RuntimeError('LOCAL_ARCHIVE_STORAGE_BLOCKED')
            with target.open('xb') as output:output.write(raw);output.flush();os.fsync(output.fileno())
            new_bytes+=len(raw)
        segments.append(dict(offset=offset,bytes=len(raw),sha256=digest))
    raw_sha=None
    if snapshot:
        with StreamReader(source) as reader:
            verified=reader.verify_all();raw_sha=verified['raw_sha256'];frames=reader.frames
        with source.open('rb') as reader:
            put(reader.read(len(MAGIC)),0)
            for row in frames:
                reader.seek(row['file_offset']);raw=reader.read(row['compressed_bytes'])
                if hashlib.sha256(raw).hexdigest()!=row['compressed_sha256']:raise ValueError('Snapshot frame drift')
                put(raw,row['file_offset'])
            tail_offset=frames[-1]['file_offset']+frames[-1]['compressed_bytes'] if frames else len(MAGIC)
            reader.seek(tail_offset);put(reader.read(),tail_offset)
    else:
        with source.open('rb') as reader:
            offset=0
            for raw in iter(lambda:reader.read(BLOCK_SIZE),b''):
                put(raw,offset);offset+=len(raw)
    value=dict(format='GAMECAM_PRIVATE_BYTE_EXACT_ARCHIVE_V1',logical_path=logical,
        bytes=expected_bytes,sha256=expected_sha,raw_sha256=raw_sha,
        kind='compressed_snapshot' if snapshot else 'native_output',segments=segments,
        new_unique_object_bytes=new_bytes)
    atomic_json(manifest,value)
    with ArchivedFile(manifest) as reader:
        if reader.verify_file()!=expected_sha:raise ValueError('Archive reconstruction SHA mismatch')
        if snapshot:
            reader.seek(0)
            with StreamReader(reader) as raw:
                if raw.verify_all()['raw_sha256']!=raw_sha:raise ValueError('Archive reconstructed raw SHA mismatch')
    return manifest


class ArchivedFile(io.RawIOBase):
    def __init__(self,manifest):
        super().__init__();self.manifest=Path(manifest);self.root=self.manifest.parent.parent
        self.info=json.loads(self.manifest.read_text(encoding='utf-8'))
        if self.info['format']!='GAMECAM_PRIVATE_BYTE_EXACT_ARCHIVE_V1':raise ValueError('Unknown local archive')
        self.segments=self.info['segments'];self.offsets=[];offset=0
        for row in self.segments:
            if row['offset']!=offset or not 0<row['bytes']<=16*1024**2:raise ValueError('Invalid archive segment')
            if len(row['sha256'])!=64 or any(c not in '0123456789abcdef' for c in row['sha256']):raise ValueError('Invalid object identity')
            self.offsets.append(offset);offset+=row['bytes']
        if offset!=self.info['bytes']:raise ValueError('Incomplete archive')
        self.size=offset;self.position=0;self.cached=None;self.cached_data=None
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        pos=offset if whence==0 else self.position+offset if whence==1 else self.size+offset if whence==2 else -1
        if pos<0:raise ValueError('Invalid seek')
        self.position=pos;return pos
    def _object(self,index):
        if self.cached==index:return self.cached_data
        row=self.segments[index];path=self.root/'objects'/row['sha256'][:2]/(row['sha256']+'.bin')
        raw=path.read_bytes()
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Archived object hash mismatch')
        self.cached=index;self.cached_data=raw;return raw
    def read(self,size=-1):
        if size is None or size<0:size=self.size-self.position
        size=min(size,max(0,self.size-self.position));blocks=[]
        while size:
            index=bisect.bisect_right(self.offsets,self.position)-1
            data=self._object(index);offset=self.position-self.offsets[index]
            n=min(size,len(data)-offset);blocks.append(data[offset:offset+n]);size-=n;self.position+=n
        return b''.join(blocks)
    def readinto(self,buffer):
        raw=self.read(len(buffer));buffer[:len(raw)]=raw;return len(raw)
    def verify_file(self):
        position=self.position;self.seek(0);digest=hashlib.sha256()
        for raw in iter(lambda:self.read(BLOCK_SIZE),b''):digest.update(raw)
        self.seek(position)
        if digest.hexdigest()!=self.info['sha256']:raise ValueError('Reconstructed compressed-file hash mismatch')
        return digest.hexdigest()
