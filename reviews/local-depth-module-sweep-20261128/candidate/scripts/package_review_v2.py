"""Package source, expanded evidence and predictions; exclude weights/raw RGB/envs."""
import pathlib,hashlib,json,csv,zipfile,time
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()
def main():
    if not (TASK/'reports/FINAL_REVIEW.md').exists():raise RuntimeError('Final review missing')
    protect=json.loads((TASK/'reports/PROTECTION_AFTER.json').read_text())
    if not protect['all_unchanged']:raise RuntimeError('Protection gate failed')
    deliveries=ROOT/'deliveries';deliveries.mkdir(exist_ok=True)
    dest=deliveries/'GAMECAM_LOCAL_MODULE_SWEEP_REVIEW.zip'
    if dest.exists():raise FileExistsError(dest)
    files=[]
    for folder in ['scripts','src','tests','configs','reports','evaluation','evaluation_v2','outputs','prior_cache']:
        files.extend(p for p in (TASK/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    text_ext={'.py','.md','.txt','.json','.yaml','.yml','.toml','.cu','.cuh','.cpp','.h','.hpp'}
    for p in (ROOT/'upstream').rglob('*'):
        if p.is_file() and '.git' not in p.parts and (p.suffix.lower() in text_ext or p.name.lower().startswith(('license','notice','copying'))) and p.stat().st_size<10*1024**2:files.append(p)
    files+=list((ROOT/'toolchain/geometry_source').glob('*.cu'))+list((ROOT/'toolchain/geometry_source').glob('*.cpp'))
    files=sorted(set(files));files=[p for p in files if p.suffix not in {'.pyc','.pyo'}]
    manifest=deliveries/'SHA256_MANIFEST.csv'
    with manifest.open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader()
        for p in files:writer.writerow(dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    files.append(manifest)
    total=sum(p.stat().st_size for p in files);start=time.perf_counter()
    print('PACKAGE_START',len(files),'UNCOMPRESSED_BYTES',total,flush=True)
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
        for p in files:
            name=p.relative_to(ROOT).as_posix()
            if '/model_cache/' in name or '/python_deps/' in name:raise RuntimeError('Forbidden model/dependency content')
            z.write(p,name)
    print('PACKAGE_WRITTEN',dest.stat().st_size,flush=True)
    with zipfile.ZipFile(dest) as z:
        bad=z.testzip()
        if bad:raise RuntimeError('CRC failure '+bad)
        with z.open('deliveries/SHA256_MANIFEST.csv') as mf:
            lines=mf.read().decode('utf-8-sig').splitlines();entries=list(csv.DictReader(lines))
        checked=0
        for row in entries:
            with z.open(row['path']) as f:
                h=hashlib.sha256();count=0
                for block in iter(lambda:f.read(8*1024**2),b''):h.update(block);count+=len(block)
            if h.hexdigest()!=row['sha256'] or count!=int(row['bytes']):raise RuntimeError('Internal archive hash mismatch')
            checked+=1
        members=len(z.infolist())
    checksum=sha(dest)
    (deliveries/'GAMECAM_LOCAL_MODULE_SWEEP_REVIEW.zip.sha256').open('x').write(checksum+'  '+dest.name+'\n')
    result=dict(status='VERIFIED',package=str(dest),bytes=dest.stat().st_size,sha256=checksum,members=members,
        internal_hashes_checked=checked,CRC='PASS',uncompressed_bytes=total,seconds=time.perf_counter()-start,
        original_JPEGs_included=False,model_weights_included=False,environment_binaries_included=False,published=False)
    (deliveries/'PACKAGE_VERIFICATION.json').open('x').write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
