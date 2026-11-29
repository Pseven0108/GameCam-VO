"""Publish the sealed engineering review using server-scoped credentials only."""
import csv,hashlib,io,json,os,pathlib,re,shutil,subprocess,time,urllib.request,zipfile
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import atomic,remote,sha
BASE=pathlib.Path(__file__).resolve().parent

NAME='task011e-graphagg-allocation-recovery-r9-20261129'
ZIP='GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip'
BRANCH='codex/task011e-graphagg-recovery-r9-20261129'
REPO='Pseven0108/GameCam-VO'
PUB=BASE/'publication/repo'
DELIVERY=BASE/'deliveries'

def git(*args):
    p=subprocess.run(['git','-c','core.longpaths=true',*args],cwd=PUB,capture_output=True)
    if p.returncode:raise RuntimeError('Isolated local Git operation failed: '+args[0])
    return p.stdout.decode('utf-8').strip()

def api(method,path='',value=None):
    if path and not path.startswith(('/','?')):raise ValueError('Unexpected API path')
    code='''import json,subprocess,sys
x=json.load(sys.stdin)
args=['/usr/local/bin/gamecam-gh','api','repos/Pseven0108/GameCam-VO'+x['path'],'--method',x['method']]
body=None
if x['value'] is not None:args+=['--input','-'];body=json.dumps(x['value']).encode()
p=subprocess.run(args,input=body,capture_output=True,timeout=120)
if p.returncode:raise RuntimeError('Scoped GitHub operation failed without exporting credentials')
sys.stdout.buffer.write(p.stdout)
'''
    return json.loads(remote(code,json.dumps(dict(method=method,path=path,value=value)).encode(),timeout=150))

def prepare():
    if PUB.exists():raise FileExistsError('Preserve existing publication work')
    PUB.mkdir(parents=True)
    shutil.copytree(BASE/'review'/NAME,PUB/'reviews'/NAME)
    (PUB/'review-packages').mkdir()
    for name in [ZIP,ZIP+'.sha256','PACKAGE_VERIFICATION.json']:
        shutil.copyfile(DELIVERY/name,PUB/'review-packages'/name)
    (PUB/'.gitattributes').write_text('* -text\n',encoding='utf-8')
    (PUB/'README.md').write_text('# GameCam-VO TASK011E R9 engineering recovery\n\n2026-11-29. The original 79 successful jobs are preserved and reused.\nR9 resumes order80 with an explicit-output-size adapter to the installed\nscatter_mean. The previously failing GraphAgg call60 has passed.\nThe 285-condition study remains RUNNING_NOT_FINAL.\n\n- [完整中文工程评审](reviews/task011e-graphagg-allocation-recovery-r9-20261129/FINAL_REVIEW.md)\n- [全部展开证据](reviews/task011e-graphagg-allocation-recovery-r9-20261129/)\n- [完整评审ZIP](review-packages/GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip)\n- [ZIP SHA-256](review-packages/GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip.sha256)\n\n96/96 Linux CPU tests and 12/12 deployed GPU synthetic-feature pairs passed.\nThese checks do not prove full-network/trajectory bitwise equivalence.\nThe underlying cause of the original invalid allocation is not established.\nFrozen BA, source, extension, weights, data, arms, seeds, input sizes, order,\nand the10GiB disk safety floor remain unchanged. No shutdown is authorized.\nThis isolated review branch preserves the public visibility and default branch.\nRaw data, model weights, tensor blocks and credentials are excluded.\n',encoding='utf-8')
    (PUB/'REVIEW_INDEX.md').write_text('# 工程评审索引\n\n[Task011E R9 GraphAgg恢复与独立续跑](reviews/task011e-graphagg-allocation-recovery-r9-20261129/FINAL_REVIEW.md)。\n\n状态RUNNING_NOT_FINAL。原79项成功结果未重算。不是285项最终评审。\n',encoding='utf-8')
    (PUB/'PROJECT_STATUS.md').write_text('# 本次工程状态\n\nTASK011E_R9_RUNNING_NOT_FINAL。原故障GraphAgg call60已通过，独立Attempt继续原串行任务；完整轨迹与科学结果以最终终态为准。服务器保持开机。\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
    checked=0
    for p in PUB.rglob('*'):
        if p.is_file() and p.suffix.lower()!='.zip':
            if any(pattern.search(p.read_bytes()) for pattern in patterns):raise RuntimeError('Secret-pattern publication block')
            checked+=1
    git('init','--initial-branch',BRANCH)
    git('config','core.autocrlf','false')
    git('config','user.name','GameCam-VO Research')
    git('config','user.email','codex@users.noreply.github.com')
    git('add','--all')
    git('commit','-m','TASK011E R9: preserve79 successes, bound scatter output allocation and resume isolated attempt')
    result=dict(status='COMMITTED_NOT_PUSHED',commit=git('rev-parse','HEAD'),tree=git('rev-parse','HEAD^{tree}'),
        branch=BRANCH,secret_scan_files=checked,secret_matches=0,credential_exported=False,
        visibility_changed=False,default_branch_changed=False,study_status='RUNNING_NOT_FINAL')
    atomic(DELIVERY/'PUBLICATION_RECEIPT.json',result)
    return result

def push(receipt):
    bundle=BASE/'publication/review.bundle'
    if not bundle.exists():git('bundle','create',str(bundle),'HEAD')
    git('bundle','verify',str(bundle))
    expected=dict(commit=receipt['commit'],branch=BRANCH,bytes=bundle.stat().st_size,sha256=sha(bundle))
    code='''import hashlib,json,os,pathlib,shutil,subprocess,sys
x=EXPECTED
root=pathlib.Path('/dev/shm')/('gamecam-task011e-r9-publication-'+x['commit'][:12])
if root.exists():raise FileExistsError('Preserve existing publication staging')
if shutil.disk_usage('/dev/shm').free<3*x['bytes']+32*1024**2:raise RuntimeError('Insufficient independent staging space')
root.mkdir(mode=0o700);(root/'OWNER.json').write_text(json.dumps(x))
bundle=root/'review.bundle';h=hashlib.sha256();n=0
with bundle.open('xb') as f:
 for b in iter(lambda:sys.stdin.buffer.read(1024**2),b''):h.update(b);f.write(b);n+=len(b)
if n!=x['bytes'] or h.hexdigest()!=x['sha256']:raise RuntimeError('Bundle identity mismatch')
env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never',TMPDIR=str(root))
for key in ('GIT_TRACE','GIT_TRACE_CURL','GIT_CURL_VERBOSE','GIT_TRACE_PACKET'):env.pop(key,None)
base=['git','-c','credential.helper=','-c','credential.helper=!/usr/local/bin/gamecam-gh auth git-credential','-c','credential.useHttpPath=true']
def run(args):
 p=subprocess.run(args,capture_output=True,env=env,timeout=120)
 if p.returncode:raise RuntimeError('Scoped publication Git operation failed')
 return p.stdout.decode().strip()
repo=root/'git';run(base+['init','--bare',str(repo)])
g=base+['--git-dir',str(repo)]
run(g+['remote','add','origin','https://github.com/Pseven0108/GameCam-VO.git'])
before=run(g+['ls-remote','origin','refs/heads/'+x['branch']])
if before and before.split()[0]!=x['commit']:raise RuntimeError('Preserve different existing branch')
run(g+['bundle','unbundle',str(bundle)])
run(g+['push','--porcelain','origin',x['commit']+':refs/heads/'+x['branch']])
after=run(g+['ls-remote','origin','refs/heads/'+x['branch']])
if after.split()[0]!=x['commit']:raise RuntimeError('Remote commit mismatch')
if root.resolve().parent!=pathlib.Path('/dev/shm') or json.loads((root/'OWNER.json').read_text())!=x:raise RuntimeError('Cleanup identity mismatch')
shutil.rmtree(root)
print(json.dumps(dict(status='PUSHED',commit=x['commit'],credential_exported=False,force_push=False,own_staging_removed=True,research_processes_modified=False)))
'''.replace('EXPECTED',repr(expected))
    return json.loads(remote(code,bundle.read_bytes(),timeout=300))

def verify(receipt):
    meta=json.loads((DELIVERY/'PACKAGE_VERIFICATION.json').read_text())
    c=receipt['commit'];prefix='reviews/'+NAME+'/'
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def fetch(path):
        url='https://raw.githubusercontent.com/'+REPO+'/'+c+'/'+path
        with opener.open(url,timeout=45) as f:
            if f.status!=200:raise RuntimeError('Anonymous public read failed')
            return f.read()
    report_path=prefix+'FINAL_REVIEW.md'
    if fetch(report_path)!=(BASE/'review'/NAME/'FINAL_REVIEW.md').read_bytes():raise RuntimeError('Published report differs')
    data=fetch('review-packages/'+ZIP)
    if len(data)!=meta['bytes'] or hashlib.sha256(data).hexdigest()!=meta['sha256']:raise RuntimeError('Published ZIP differs')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip() is not None:raise RuntimeError('Public CRC failure')
        rows=list(csv.DictReader(io.StringIO(z.read('SHA256_MANIFEST.csv').decode('utf-8'))))
        if len(rows)!=meta['internal_sha256']:raise RuntimeError('Internal manifest count differs')
        for row in rows:
            b=z.read(row['path'])
            if len(b)!=int(row['bytes']) or hashlib.sha256(b).hexdigest()!=row['sha256']:raise RuntimeError('Public internal SHA failure')
    tree=api('GET','/git/trees/'+receipt['tree']+'?recursive=1')
    if tree.get('truncated'):raise RuntimeError('Published tree truncated')
    actual={r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}
    expected={line.split('\t',1)[1]:line.split()[1] for line in git('ls-files','--stage').splitlines()}
    if actual!=expected:raise RuntimeError('Published expanded files differ')
    after=api('GET','?verify='+str(time.time_ns()))
    if after['private'] or after['default_branch']!=receipt['original_default_branch']:raise RuntimeError('Repository settings drift')
    receipt.update(status='PUBLIC_VERIFIED',verified_unix=time.time(),anonymous_download=True,
        crc_pass=True,internal_sha256_verified=len(rows),expanded_files_verified=len(expected),
        zip_bytes=meta['bytes'],zip_sha256=meta['sha256'],
        report_url='https://github.com/'+REPO+'/blob/'+c+'/'+report_path,
        zip_url='https://github.com/'+REPO+'/raw/'+c+'/review-packages/'+ZIP)
    atomic(DELIVERY/'PUBLICATION_RECEIPT.json',receipt)
    for p,owner in [(DELIVERY/ZIP,DELIVERY),(PUB/'review-packages'/ZIP,PUB/'review-packages')]:
        if p.resolve().parent!=owner.resolve() or sha(p)!=meta['sha256']:raise RuntimeError('Delivered ZIP cleanup identity mismatch')
        p.unlink()
    receipt.update(just_delivered_local_zip_copies_deleted=True,expanded_reports_and_canonical_archives_retained=True)
    atomic(DELIVERY/'PUBLICATION_RECEIPT.json',receipt)
    return receipt

def main():
    rp=DELIVERY/'PUBLICATION_RECEIPT.json'
    receipt=json.loads(rp.read_text()) if rp.exists() else prepare()
    meta=api('GET','?verify='+str(time.time_ns()))
    if meta['id']!=1450634998 or meta['private']:raise RuntimeError('Public repository identity mismatch')
    receipt.setdefault('original_default_branch',meta['default_branch']);atomic(rp,receipt)
    if receipt['status']=='COMMITTED_NOT_PUSHED':
        print('PUBLISHING_ENGINEERING_REVIEW',receipt['commit'],flush=True)
        atomic(DELIVERY/'SERVER_PUSH_RECEIPT.json',push(receipt))
        receipt['status']='PUSHED';atomic(rp,receipt)
    if receipt['status']=='PUSHED':receipt=verify(receipt)
    print(json.dumps(receipt,indent=2),flush=True)

if __name__=='__main__':main()
