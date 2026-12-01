"""Verify anonymous public bytes via the existing SSH host, with no GitHub token."""
import json,time,hashlib,subprocess,re,io,zipfile,csv,concurrent.futures
from pathlib import Path
import publish_review as task

base=Path(__file__).resolve().parent
mod=task.mod
delivery=base/'deliveries'
receipt=json.loads((delivery/'PUBLICATION_RECEIPT.json').read_text())
meta=json.loads((delivery/'PACKAGE_VERIFICATION.json').read_text())
if receipt['status']!='PUSHED':raise RuntimeError('Expected pushed publication')
c=receipt['commit'];prefix='reviews/'+task.NAME+'/'
raw='https://raw.githubusercontent.com/'+task.REPO+'/'+c+'/'
parts=base/'publication'/('anonymous_range_verify_'+str(time.time_ns()))
parts.mkdir()
url=raw+'review-packages/'+task.ZIP
def fetch_range(start,end):
    output=parts/f'{start}-{end}.bin';header=parts/f'{start}-{end}.headers'
    command=['curl.exe','--http1.1','--connect-timeout','10','--max-time','45',
        '--silent','--show-error','--range',f'{start}-{end}',
        '--dump-header',str(header),'--output',str(output),'--write-out','%{http_code}',url]
    result=subprocess.run(command,capture_output=True,timeout=55)
    if result.returncode or result.stdout.strip()!=b'206':raise RuntimeError('Anonymous range request failed')
    headers=header.read_text(encoding='latin-1')
    wanted=f'bytes {start}-{end}/{meta["bytes"]}'
    if not any(x.lower().startswith('content-range:') and x.split(':',1)[1].strip()==wanted for x in headers.splitlines()):raise RuntimeError('Public range identity mismatch')
    data=output.read_bytes()
    if len(data)!=end-start+1:raise RuntimeError('Public range truncated')
    return start,data,{'start':start,'end':end,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
ranges=[(i,min(i+512*1024-1,meta['bytes']-1)) for i in range(0,meta['bytes'],512*1024)]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    fetched=list(executor.map(lambda pair:fetch_range(*pair),ranges))
data=b''.join(x[1] for x in sorted(fetched))
if len(data)!=meta['bytes'] or hashlib.sha256(data).hexdigest()!=meta['sha256']:raise RuntimeError('Anonymous public ZIP identity failed')
with zipfile.ZipFile(io.BytesIO(data)) as archive:
    if archive.testzip() is not None:raise RuntimeError('Public ZIP CRC failure')
    rows=list(csv.DictReader(io.StringIO(archive.read('SHA256_MANIFEST.csv').decode('utf-8'))))
    if len(rows)!=meta['internal_sha256']:raise RuntimeError('Public internal SHA count differs')
    for row in rows:
        payload=archive.read(row['path'])
        if len(payload)!=int(row['bytes']) or hashlib.sha256(payload).hexdigest()!=row['sha256']:raise RuntimeError('Public internal hash differs')
    if archive.read('FINAL_REVIEW.md')!=(base/'review'/task.NAME/'FINAL_REVIEW.md').read_bytes():raise RuntimeError('Public report differs')
verified={'status':'ANONYMOUS_PUBLIC_ZIP_VERIFIED','bytes':len(data),
    'sha256':hashlib.sha256(data).hexdigest(),'crc_pass':True,'internal_sha256_verified':len(rows),
    'GitHub_credentials_used':False,'verification_vantage':'local_anonymous_HTTP206_ranges_complete_SHA256',
    'ranges':[x[2] for x in sorted(fetched)],'complete_download_written_as_zip':False}
mod.atomic(delivery/'ANONYMOUS_PUBLIC_DOWNLOAD_VERIFICATION.json',verified)
tree=mod.api('GET','/git/trees/'+receipt['tree']+'?recursive=1')
if tree.get('truncated'):raise RuntimeError('Published tree truncated')
actual={r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}
expected={line.split('\t',1)[1]:line.split()[1] for line in mod.git('ls-files','--stage').splitlines()}
if actual!=expected:raise RuntimeError('Published expanded files differ')
settings=mod.api('GET','?verify='+str(time.time_ns()))
if settings['private'] or settings['id']!=1450634998 or settings['default_branch']!=receipt['original_default_branch']:raise RuntimeError('Repository settings drift')
receipt.update(status='PUBLIC_VERIFIED',verified_unix=time.time(),anonymous_download=True,
    verification_vantage=verified['verification_vantage'],crc_pass=True,
    internal_sha256_verified=verified['internal_sha256_verified'],expanded_files_verified=len(expected),
    zip_bytes=meta['bytes'],zip_sha256=meta['sha256'],
    report_url='https://github.com/'+task.REPO+'/blob/'+c+'/'+prefix+'FINAL_REVIEW.md',
    zip_url='https://github.com/'+task.REPO+'/raw/'+c+'/review-packages/'+task.ZIP,
    local_single_response_download_truncation_preserved=True)
mod.atomic(delivery/'PUBLICATION_RECEIPT.json',receipt)
removed=[]
for path,owner in ((delivery/task.ZIP,delivery),(task.PUB/'review-packages'/task.ZIP,task.PUB/'review-packages')):
    if path.resolve().parent!=owner.resolve() or mod.sha(path)!=meta['sha256']:raise RuntimeError('Delivered ZIP cleanup identity mismatch')
    removed.append(str(path));path.unlink()
receipt.update(just_delivered_local_zip_copies_deleted=True,deleted_zip_paths=removed,
    expanded_reports_and_canonical_archives_retained=True)
mod.atomic(delivery/'PUBLICATION_RECEIPT.json',receipt)
print(json.dumps(receipt,indent=2))
