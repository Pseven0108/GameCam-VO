"""Download only the approved normal checkpoint via the official public link."""
import pathlib,json,time,hashlib,subprocess,sys
import gdown
R=pathlib.Path(__file__).resolve().parent
rows=json.loads((R/'results/OFFICIAL_DOWNLOAD_LIST.json').read_text())
r=next(x for x in rows if 'exp001_cvpr2024' in x['path'] and x['path'].endswith('dsine.pt'))
dst=R/'assets/dsine_exp001_cvpr2024.pt'
assert not dst.exists()
started=time.perf_counter()
result=gdown.download(id=r['id'],output=str(dst),quiet=False,use_cookies=False,timeout=(15,60),retries=0)
assert result and dst.stat().st_size>100_000_000
h=hashlib.sha256()
with dst.open('rb') as f:
    for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
receipt=dict(status='DOWNLOADED',official_repository='https://github.com/baegwangbin/DSINE',official_drive_file_id=r['id'],
    official_relative_path=r['path'],local_file=dst.name,bytes=dst.stat().st_size,sha256=h.hexdigest(),seconds=time.perf_counter()-started,
    repository_commit=subprocess.check_output(['git','-C',str(R/'reference/DSINE'),'rev-parse','HEAD'],text=True).strip(),
    hash_status='Local identity hash, not a separately published author checksum',evaluation_datasets_downloaded=False)
(R/'results/DSINE_SOURCE.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2),flush=True)
