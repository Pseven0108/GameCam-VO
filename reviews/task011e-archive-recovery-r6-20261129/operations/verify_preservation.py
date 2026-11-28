"""Verify all retained canonical objects and the protected R5 failure evidence."""
import hashlib
import json
import pathlib
import time

from archive_store import ArchivedFile
from transport import BASE, atomic, remote, sha


def main():
    inv = json.loads((BASE / 'R5_SEALED_SUCCESS_INVENTORY.json').read_text())
    sources = sorted({r['source_stage'] for r in inv['reused_jobs']} | {inv['source_task']})
    code = r'''
import json,pathlib,hashlib,time
rows=[]
for source in __SOURCES__:
 for p in sorted((pathlib.Path(source)/'archive_receipts').glob('*.json')):
  raw=p.read_bytes();v=json.loads(raw)
  assert v['status']=='VERIFIED_LOCAL_CANONICAL_ARCHIVE' and v['local_full_read_verified'] is True
  rows.append(dict(source=source,receipt_sha256=hashlib.sha256(raw).hexdigest(),value=v))
verified=[]
for row in __PROTECTED__:
 p=pathlib.Path(row['path']);assert p.is_file() and p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
 verified.append(row)
print(json.dumps(dict(archive_receipts=rows,protected_files=verified,when_unix=time.time())))
'''.replace('__SOURCES__', repr(sources)).replace('__PROTECTED__', repr(inv['protected_files']))
    result = json.loads(remote(code, timeout=90))
    atomic(BASE / 'RETAINED_SOURCE_RECEIPTS.json', result)
    roots = pathlib.Path('D:/aaa/GameCam-VO/server_backups').resolve()
    objects = {}
    logical = 0
    for item in result['archive_receipts']:
        value = item['value']
        manifest = pathlib.Path(value['local_manifest'])
        if not manifest.resolve().is_relative_to(roots) or sha(manifest) != value['local_manifest_sha256']:
            raise ValueError('Retained canonical manifest changed')
        with ArchivedFile(manifest) as reader:
            if reader.size != value['bytes'] or reader.info['sha256'] != value['sha256'] or reader.info['logical_path'] != value['path']:
                raise ValueError('Retained archive file identity changed')
            logical += reader.size
            for row in reader.segments:
                key = (reader.root, row['sha256'])
                if objects.setdefault(key, row['bytes']) != row['bytes']:
                    raise ValueError('Conflicting immutable object length')
    for (root, digest), size in objects.items():
        p = root / 'objects' / digest[:2] / (digest + '.bin')
        if not p.is_file() or p.stat().st_size != size or sha(p) != digest:
            raise ValueError('Missing or damaged retained byte object')
    value = dict(status='PASS', canonical_archives=len(result['archive_receipts']), unique_objects=len(objects),
        unique_bytes=sum(objects.values()), logical_file_bytes=logical, protected_R5_files=len(result['protected_files']),
        original_raw_and_compressed_full_read_certificates_preserved=True, all_immutable_objects_reverified=True,
        GPU_calls=0, when_unix=time.time(), historical_files_changed=0)
    atomic(BASE / 'RETAINED_ARCHIVE_INTEGRITY.json', value)
    print(json.dumps(value, indent=2))


if __name__ == '__main__':
    main()
