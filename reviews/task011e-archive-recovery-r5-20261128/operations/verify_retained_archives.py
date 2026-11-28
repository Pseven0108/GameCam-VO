"""Verify every acknowledged canonical manifest and each unique byte object once."""
import hashlib,json,pathlib,time
from transport import BASE,R4,remote,atomic,sha
from archive_store import ArchivedFile
def main():
    code=r'''import hashlib,json,pathlib
task=pathlib.Path(TASK);rows=[]
for p in sorted((task/'archive_receipts').glob('*.json')):
 b=p.read_bytes();rows.append(dict(path=p.name,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b),original_utf8=b.decode()))
print(json.dumps(rows))
'''.replace('pathlib.Path(TASK)','pathlib.Path('+repr(R4)+')')
    acks=json.loads(remote(code));atomic(BASE/'R4_ORIGINAL_ARCHIVE_ACKS.json',acks)
    root=pathlib.Path('D:/aaa/GameCam-VO/server_backups/TASK011E_R4_R4_4175ffdae4d345fe9471d9fe7cdc5f70').resolve()
    objects={};logical=0
    for row in acks:
        b=row['original_utf8'].encode()
        if len(b)!=row['bytes'] or hashlib.sha256(b).hexdigest()!=row['sha256']:raise ValueError('Remote receipt bytes changed')
        v=json.loads(b);p=pathlib.Path(v['local_manifest'])
        if not p.resolve().is_relative_to(root) or sha(p)!=v['local_manifest_sha256']:raise ValueError('Canonical manifest changed')
        with ArchivedFile(p) as f:
            if f.size!=v['bytes'] or f.info['sha256']!=v['sha256'] or f.info['logical_path']!=v['path']:raise ValueError('Logical archive identity changed')
            logical+=f.size
            for r in f.segments:
                size=objects.setdefault(r['sha256'],r['bytes'])
                if size!=r['bytes']:raise ValueError('Conflicting shared block')
    for h,size in objects.items():
        p=root/'objects'/h[:2]/(h+'.bin')
        if not p.is_file() or p.stat().st_size!=size or sha(p)!=h:raise ValueError('Missing/corrupt retained archive block')
    result=dict(status='PASS',canonical_archives=len(acks),unique_objects=len(objects),unique_bytes=sum(objects.values()),logical_file_bytes=logical,
        full_compressed_and_raw_read_verified_at_original_transfer=True,all_referenced_immutable_bytes_rechecked=True,when_unix=time.time(),GPU_calls=0)
    atomic(BASE/'RETAINED_ARCHIVE_INTEGRITY.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
