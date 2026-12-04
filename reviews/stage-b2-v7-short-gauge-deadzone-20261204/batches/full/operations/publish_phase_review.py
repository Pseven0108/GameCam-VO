"""Publish the verified gated-pipeline packet through the existing scoped REST credential CLI."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from control import HERE,remote,transfer,write

from build_phase_review import NAME, ZIP
ZIP_REMOTE='review-packages/'+NAME+'/'+ZIP
REPO='Pseven0108/GameCam-VO'
BRANCH='codex/'+NAME
EXPECTED_HEAD='6ed3f4f54f8661f0e7b384d4dc07a689dc69e959'
PUB=HERE/'publication/repo'
DELIVERY=HERE/'review_delivery'
RECEIPT=DELIVERY/'PUBLICATION_RECEIPT.json'


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(8*1024**2),b''):h.update(block)
    return h.hexdigest()


def git(*args):
    p=subprocess.run(['git','-c','core.longpaths=true','-c','core.attributesfile=NUL',*args],
        cwd=PUB,capture_output=True,env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never'))
    assert p.returncode==0,'Isolated publication operation failed: '+args[0]
    return p.stdout.decode('utf-8').strip()


def prepare():
    meta=json.loads((DELIVERY/'PACKAGE_VERIFICATION.json').read_text())
    plan=json.loads((DELIVERY/'PUBLICATION_PLAN.json').read_text())
    assert meta['status']=='LOCAL_PACKAGE_PASS' and plan['branch']==BRANCH and plan['repository']==REPO
    assert not PUB.exists(),'Preserve existing publication directory'
    PUB.mkdir(parents=True)
    for row in plan['files']:
        src=Path(row['local']);assert sha(src)==row['sha256']
        dst=PUB/row['path'];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
    git('init','--initial-branch',BRANCH)
    git('config','core.autocrlf','false');git('config','user.name','GameCam-VO Research')
    git('config','user.email','codex@users.noreply.github.com');git('add','--all')
    index={x.split('\t',1)[1]:x.split()[1] for x in git('ls-files','--stage').splitlines()}
    assert index=={r['path']:r['git_sha'] for r in plan['files']}
    git('commit','-m','Seal '+NAME+' review')
    bundle=HERE/'publication/review.bundle';git('bundle','create',str(bundle),'HEAD');git('bundle','verify',str(bundle))
    result=dict(status='LOCAL_PUBLICATION_COMMITTED',packet_commit=git('rev-parse','HEAD'),
        packet_tree=git('rev-parse','HEAD^{tree}'),expected_branch_head=EXPECTED_HEAD,
        branch=BRANCH,bundle=str(bundle),bundle_bytes=bundle.stat().st_size,bundle_sha256=sha(bundle),
        files=len(index),zip_sha256=meta['sha256'],zip_bytes=meta['bytes'],credential_exported=False,force_push=False)
    write(RECEIPT,result);return result


def publish(receipt):
    code=r'''import pathlib,json,subprocess,shutil
x=EXPECTED
wrapper='/usr/local/bin/gamecam-gh'
p=subprocess.run([wrapper,'api','repos/Pseven0108/GameCam-VO'],capture_output=True,text=True,timeout=60)
assert p.returncode==0,'Scoped repository metadata read failed'
meta=json.loads(p.stdout);assert meta['id']==1450634998 and not meta['private']
root=pathlib.Path('/dev/shm')/('gamecam-consensus-review-'+x['bundle_sha256'][:12])
if root.exists():
 owner=json.loads((root/'OWNER.json').read_text())
 assert owner['bundle_sha256']==x['bundle_sha256'] and owner['packet_commit']==x['packet_commit']
else:
 assert shutil.disk_usage('/dev/shm').free>5*x['bundle_bytes']+64*1024**2
 root.mkdir(mode=0o700);(root/'OWNER.json').write_text(json.dumps(x))
print(json.dumps(dict(stage=str(root),original_default_branch=meta['default_branch'])))
'''.replace('\n+','\n').replace('EXPECTED',repr(receipt))
    receipt.update(json.loads(remote(code,timeout=90)));write(RECEIPT,receipt)
    stage=receipt['stage']
    transfer(Path(receipt['bundle']),stage+'/review.bundle')
    transfer(HERE/'publish_rest_remote.py',stage+'/publish_rest_remote.py')
    files=[]
    for row in json.loads((DELIVERY/'PUBLICATION_PLAN.json').read_text())['files']:
        path=row['path']
        files.append(dict(path=path,bytes=row['bytes'],sha256=row['sha256'],git_sha=row['git_sha']))
    meta=dict(slug=NAME,files=files,packet_commit=receipt['packet_commit'],expected_parent=EXPECTED_HEAD,
        branch=BRANCH,stage=stage,bundle_sha256=receipt['bundle_sha256'],zip_sha256=receipt['zip_sha256'])
    write(DELIVERY/'REST_FILES.json',meta);transfer(DELIVERY/'REST_FILES.json',stage+'/REST_FILES.json')
    code=r'''import pathlib,json,subprocess,hashlib,sys
x=EXPECTED
root=pathlib.Path(x['stage']).resolve();assert root.parent==pathlib.Path('/dev/shm')
bundle=root/'review.bundle'
assert hashlib.sha256(bundle.read_bytes()).hexdigest()==x['bundle_sha256']
repo=root/'git'
if not (repo/'HEAD').is_file():subprocess.run(['git','init','--bare',str(repo)],capture_output=True,check=True)
subprocess.run(['git','--git-dir',str(repo),'bundle','unbundle',str(bundle)],capture_output=True,check=True)
marker=root/'PUBLISH_PID'
pid=int(marker.read_text()) if marker.exists() else None
proc=pathlib.Path('/proc')/str(pid)/'cmdline'
alive=pid is not None and proc.exists() and str(root/'publish_rest_remote.py').encode() in proc.read_bytes()
if not alive and not (root/'PUSH_RECEIPT.json').exists():
 with (root/'publish.log').open('a') as log:
  process=subprocess.Popen([sys.executable,str(root/'publish_rest_remote.py'),str(root/'REST_FILES.json')],
                           cwd=root,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 marker.write_text(str(process.pid));pid=process.pid
print(json.dumps(dict(pid=pid)))
'''.replace('EXPECTED',repr(receipt))
    worker=json.loads(remote(code,timeout=60))
    while True:
        code=f'''import json,pathlib
p=pathlib.Path({stage!r})
r=p/'PUSH_RECEIPT.json';f=p/'REST_PROGRESS.json'
proc=pathlib.Path('/proc')/str({worker['pid']!r})/'cmdline'
alive=proc.exists() and str(p/'publish_rest_remote.py').encode() in proc.read_bytes()
def read(file):
 try:return json.loads(file.read_text())
 except (OSError,ValueError):return None
print(json.dumps(dict(receipt=read(r),alive=alive,progress=read(f),
 tail=(p/'publish.log').read_text(errors='replace')[-2000:] if (p/'publish.log').exists() else '')))
'''
        try:
            state=json.loads(remote(code,timeout=35))
        except (OSError,RuntimeError,subprocess.TimeoutExpired):
            time.sleep(10)
            continue
        if state['receipt'] is not None:
            receipt.update(state['receipt'])
            write(RECEIPT,receipt)
            return receipt
        if not state['alive']:
            raise RuntimeError(state)
        p=state.get('progress') or {}
        print('PUBLICATION_PROGRESS',p.get('status'),p.get('batches_complete'),p.get('batches_total'),flush=True)
        time.sleep(20)


def public_fetch(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={'User-Agent':'GameCam-VO-Review'})
    for attempt in range(4):
        try:
            with opener.open(req,timeout=55) as f:
                assert f.status==200
                return f.read()
        except (urllib.error.URLError,TimeoutError):
            if attempt==3:
                raise
            time.sleep(2**attempt)


def verify_public_objects(receipt):
    code=f'''import json,subprocess
repo={REPO!r}
def api(suffix):
 return json.loads(subprocess.check_output(['/usr/local/bin/gamecam-gh','api','repos/'+repo+suffix],
                                           text=True,timeout=40))
metadata=api('')
assert metadata['id']==1450634998 and not metadata['private']
commit=api('/git/commits/'+{receipt['commit']!r})
assert commit['tree']['sha']=={receipt['tree']!r}
def directory(tree,name):
 return next(row['sha'] for row in api('/git/trees/'+tree)['tree']
             if row['type']=='tree' and row['path']==name)
actual={{}}
for group in ('reviews','review-packages'):
 outer=directory(commit['tree']['sha'],group)
 inner=directory(outer,{NAME!r})
 tree=api('/git/trees/'+inner+'?recursive=1')
 assert not tree.get('truncated')
 for row in tree['tree']:
  if row['type']=='blob':actual[group+'/'+{NAME!r}+'/'+row['path']]=row['sha']
print(json.dumps(dict(actual=actual,private=metadata['private'],default_branch=metadata['default_branch'])))
'''
    return json.loads(remote(code,timeout=120))


def verify(receipt):
    plan = json.loads((DELIVERY/'PUBLICATION_PLAN.json').read_text())['files']
    base = 'https://raw.githubusercontent.com/'+REPO+'/'+receipt['commit']+'/'
    data = public_fetch(base+ZIP_REMOTE)
    assert len(data) == receipt['zip_bytes']
    assert hashlib.sha256(data).hexdigest() == receipt['zip_sha256']
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read(NAME+'/PACKAGE_MANIFEST.json'))
        for row in manifest['files']:
            payload = archive.read(NAME+'/'+row['path'])
            assert len(payload) == row['bytes']
            assert hashlib.sha256(payload).hexdigest() == row['sha256']
    observed = verify_public_objects(receipt)
    actual = observed['actual']
    assert actual == {row['path']:row['git_sha'] for row in plan}
    for rel in ['FINAL_REVIEW.md','scoring/ALL_TRAJECTORY_METRICS.csv','scoring/SCORER_ADAPTATION_AUDIT.json']:
        expanded=HERE.parent.parent/'experiments'/HERE.name/'reviews'/NAME
        assert public_fetch(base+'reviews/'+NAME+'/'+rel) == (expanded/rel).read_bytes()
    assert not observed['private'] and observed['default_branch']==receipt['original_default_branch']
    receipt.update(status='PUBLIC_VERIFIED', verified_unix=time.time(),
                   anonymous_download=True, crc_pass=True,
                   internal_sha256_verified=len(manifest['files']),
                   expanded_files_verified=len(plan),
                   report_url='https://github.com/'+REPO+'/blob/'+receipt['commit']+'/reviews/'+NAME+'/FINAL_REVIEW.md',
                   zip_url='https://github.com/'+REPO+'/raw/'+receipt['commit']+'/'+ZIP_REMOTE)
    write(RECEIPT, receipt)
    # Delete only the two just-delivered ZIP copies after public verification.
    for path, owner in [(DELIVERY/ZIP, DELIVERY),
                        (PUB/'review-packages'/NAME/ZIP, PUB/'review-packages'/NAME)]:
        assert path.resolve().parent == owner.resolve()
        assert sha(path) == receipt['zip_sha256']
        path.unlink()
    receipt.update(just_delivered_local_zip_copies_deleted=True,
                   expanded_reports_and_raw_run_archives_retained=True)
    write(RECEIPT, receipt)
    code = r'''import json,pathlib,shutil
x=EXPECTED
root=pathlib.Path(x['stage']).resolve()
assert root.parent==pathlib.Path('/dev/shm')
owner=json.loads((root/'OWNER.json').read_text())
assert owner['bundle_sha256']==x['bundle_sha256']
pushed=json.loads((root/'PUSH_RECEIPT.json').read_text())
assert pushed['commit']==x['commit']
shutil.rmtree(root)
print(json.dumps(dict(own_publication_staging_removed=True)))
'''.replace('EXPECTED', repr(receipt))
    receipt.update(json.loads(remote(code, timeout=90)))
    write(RECEIPT, receipt)
    return receipt



def main():
    receipt=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else prepare()
    if receipt['status']=='LOCAL_PUBLICATION_COMMITTED':
        print('PUBLISHING_VIA_SCOPED_REST',receipt['files'],flush=True)
        receipt=publish(receipt)
    if receipt['status']=='PUBLICATION_PUSHED':
        print('VERIFYING_PUBLIC',receipt['commit'],flush=True)
        receipt=verify(receipt)
    print(json.dumps(receipt,indent=2),flush=True)

if __name__=='__main__':main()
