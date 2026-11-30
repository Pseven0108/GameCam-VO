"""Publish this sealed review through local Git credentials, never via SSH.

Creates a separate public review branch/release; no source checkout, default
branch, remote experiment, visibility setting or historical review is changed.
"""
import datetime
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dsine_utils import ROOT, sha, write

REPO='Pseven0108/GameCam-VO'
BRANCH='codex/native-u-dsine-pilot-20261130'
TAG='local-native-u-dsine-pilot-20261130'
SLUG='local-native-u-dsine-pilot-20261130'
PUB=ROOT/'publication'

def credential():
    result=subprocess.run(['git','-c','credential.interactive=never','credential','fill'],
        input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,timeout=20,
        env=dict(os.environ,GCM_INTERACTIVE='Never',GIT_TERMINAL_PROMPT='0'),check=True)
    fields=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    return fields['password']

def api(token,method,path,body=None):
    import requests
    headers={'User-Agent':'GameCam-VO-local-review','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
    if token:headers['Authorization']='Bearer '+token
    for attempt in range(3 if method=='GET' else 1):
        try:
            response=requests.request(method,'https://api.github.com'+path,json=body,headers=headers,timeout=50)
            if response.status_code>=400:
                raise urllib.error.HTTPError('https://api.github.com'+path,response.status_code,'GitHub API status',None,None)
            return response.json()
        except (requests.RequestException,ValueError):
            if method!='GET' or attempt==2:raise
            time.sleep(1)


class PublicStream:
    def __init__(self,url,timeout):
        import requests
        self.response=requests.get(url,headers={'User-Agent':'GameCam-VO-local-review'},stream=True,timeout=timeout)
        if self.response.status_code!=200:raise RuntimeError('Anonymous download HTTP '+str(self.response.status_code))
        assert all('Authorization' not in r.request.headers for r in [*self.response.history,self.response])
        self.response.raw.decode_content=True
    def __enter__(self):return self
    def __exit__(self,*args):self.response.close()
    def read(self,n=-1):return self.response.raw.read(None if n<0 else n,decode_content=True)


def public_open(url,timeout=60):return PublicStream(url,timeout)


def absent(token,path):
    try:api(token,'GET',path)
    except urllib.error.HTTPError as exc:
        if exc.code==404:return
        raise
    raise RuntimeError('Existing publication target; will not overwrite it')

def git(*args,input=None):
    result=subprocess.run(['git','-c','http.sslBackend=openssl','-c','http.version=HTTP/1.1','--git-dir',str(PUB/'objects.git'),*args],input=input,
        capture_output=True,env=dict(os.environ,GCM_INTERACTIVE='Never',GIT_TERMINAL_PROMPT='0'))
    if result.returncode:raise RuntimeError('Git operation failed: '+result.stderr.decode('utf-8','replace')[:600])
    return result.stdout

def create_commit(expanded,receipt):
    bare=PUB/'objects.git'
    subprocess.run(['git','init','--bare','--initial-branch='+BRANCH,str(bare)],capture_output=True,check=True)
    prefix='reviews/'+SLUG+'/'
    paths=[(prefix+p.relative_to(expanded).as_posix(),p.read_bytes()) for p in sorted(expanded.rglob('*'))
           if p.is_file() and p.suffix.lower() not in {'.npz','.npy','.zip'}]
    omitted=[dict(path=p.relative_to(expanded).as_posix(),bytes=p.stat().st_size,sha256=sha(p))
             for p in sorted(expanded.rglob('*')) if p.is_file() and p.suffix.lower() in {'.npz','.npy','.zip'}]
    asset=f'https://github.com/{REPO}/releases/download/{TAG}/'+Path(receipt['archive']).name
    note=(f'# Publication note\n\n[完整原始 ZIP]({asset})\n\nSHA-256: `{receipt["sha256"]}`\n\n'
          '报告、代码、统计、日志与源代码证据在 Git 树中展开。大型派生张量在完整 Release ZIP 中保留；'
          '清单记录每项哈希。没有更改远端实验、仓库可见性、默认分支或历史结果。\n')
    paths.append((prefix+'PUBLICATION_NOTE.md',note.encode()))
    paths.append((prefix+'EXPANDED_CONTENTS.json',(json.dumps(dict(complete_archive_url=asset,
          complete_archive_sha256=receipt['sha256'],derived_binary_files_in_complete_zip=omitted),indent=2)+'\n').encode()))
    paths.append((prefix+Path(receipt['archive']).name+'.sha256',(receipt['sha256']+'  '+Path(receipt['archive']).name+'\n').encode()))
    readme=('# 原生U + DSINE：本地四环境开发实验\n\n'
            f'[完整评审](reviews/{SLUG}/FINAL_REVIEW.md) · [完整原始 ZIP]({asset})\n\n'
            '2026-11-30，VIPER四个开发窗口，完成数量与停止门槛见评审；本地RTX5060；结果与预设门槛见评审。未操作远端实例。\n')
    paths.extend([('README.md',readme.encode()),('.gitattributes',b'* -text\n')])
    message=b'Publish native-U DSINE four-environment pilot and complete evidence'
    stream=bytearray(('commit refs/heads/'+BRANCH+'\ncommitter GameCam-VO Research <codex@users.noreply.github.com> '
                      +str(int(time.time()))+' +0800\n').encode())
    stream.extend(('data '+str(len(message))+'\n').encode()+message+b'\n')
    for path,data in paths:
        stream.extend(('M 100644 inline '+json.dumps(path,ensure_ascii=False)+'\n').encode())
        stream.extend(('data '+str(len(data))+'\n').encode()+data+b'\n')
    stream.extend(b'\ndone\n')
    git('fast-import','--quiet','--done',input=bytes(stream))
    commit=git('rev-parse','refs/heads/'+BRANCH).decode().strip()
    write(PUB/'COMMIT_PREPARATION.json',dict(commit=commit,branch=BRANCH,expanded_files=len(paths),
          binary_files_in_release_zip=len(omitted),remote_instance_connections=0))
    return commit

def upload(token,url,path):
    parsed=urllib.parse.urlsplit(url.split('{',1)[0])
    target=parsed.path+'?'+urllib.parse.urlencode({'name':path.name})
    connection=http.client.HTTPSConnection(parsed.hostname,timeout=60)
    connection.putrequest('POST',target)
    for key,value in {'Authorization':'Bearer '+token,'User-Agent':'GameCam-VO-local-review',
        'Accept':'application/vnd.github+json','Content-Type':'application/octet-stream',
        'Content-Length':str(path.stat().st_size)}.items():connection.putheader(key,value)
    connection.endheaders()
    sent=0;next_progress=0
    with path.open('rb') as f:
        for block in iter(lambda:f.read(2*1024**2),b''):
            connection.send(block);sent+=len(block)
            percent=int(100*sent/path.stat().st_size)
            if percent>=next_progress:
                print(json.dumps(dict(upload=path.name,percent=percent)),flush=True);next_progress=percent+10
    response=connection.getresponse();raw=response.read();connection.close()
    if response.status!=201:raise RuntimeError('Upload HTTP '+str(response.status))
    return json.loads(raw)

def main():
    receipt=json.loads((ROOT/'deliveries/PACKAGE_RECEIPT.json').read_text())
    archive=Path(receipt['archive']);assert sha(archive)==receipt['sha256']
    expanded=ROOT/'deliveries/expanded'
    PUB.mkdir(exist_ok=False)
    token=credential();before=api(token,'GET','/repos/'+REPO)
    write(PUB/'REPOSITORY_BEFORE.json',dict(default_branch=before['default_branch'],private=before['private']))
    assert not before['private'],'Visibility drift; stop without changing it'
    absent(token,'/repos/'+REPO+'/git/ref/heads/'+BRANCH)
    absent(token,'/repos/'+REPO+'/releases/tags/'+TAG)
    commit=create_commit(expanded,receipt)
    git('push','https://github.com/'+REPO+'.git',commit+':refs/heads/'+BRANCH)
    assert api(token,'GET','/repos/'+REPO+'/git/ref/heads/'+BRANCH)['object']['sha']==commit
    release=api(token,'POST','/repos/'+REPO+'/releases',dict(tag_name=TAG,target_commitish=commit,
        name='Local native U + DSINE: four environments, complete review',draft=True,prerelease=False,make_latest='false',
        body=f'Local VIPER four development windows, bounded normal-consistency pilot with four arms. Completion and frozen gates in report.\n\n'
             f'[Fixed review](https://github.com/{REPO}/blob/{commit}/reviews/{SLUG}/FINAL_REVIEW.md)\n\n'
             f'Complete original ZIP SHA-256: `{receipt["sha256"]}`. No remote instance connection or experiment change.'))
    assets=[]
    for path in [archive,ROOT/'deliveries'/(archive.name+'.sha256')]:
        asset=upload(token,release['upload_url'],path)
        assert asset['size']==path.stat().st_size and asset.get('digest')=='sha256:'+sha(path)
        assets.append(dict(name=path.name,bytes=asset['size'],sha256=sha(path),url=asset['browser_download_url']))
        write(PUB/'ASSET_UPLOAD_VERIFICATION.json',assets)
    release=api(token,'PATCH','/repos/'+REPO+'/releases/'+str(release['id']),dict(draft=False,make_latest='false'))
    release=api(token,'GET','/repos/'+REPO+'/releases/tags/'+TAG)
    assets=[dict(name=a['name'],bytes=a['size'],sha256=a['digest'].split(':',1)[1],url=a['browser_download_url']) for a in release['assets']]
    assets.sort(key=lambda a:a['name'].endswith('.sha256'))
    write(PUB/'RELEASE_PUBLICATION.json',dict(commit=commit,release_url=release['html_url'],assets=assets))
    # Authenticated tree metadata; anonymous raw/report/ZIP downloads, with no signed URL output.
    tree=api(token,'GET','/repos/'+REPO+'/git/trees/'+commit+'?recursive=1')
    assert not tree['truncated']
    remote={r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}
    local={}
    for line in git('ls-tree','-rz','--full-tree',commit).split(b'\0'):
        if line:
            info,path=line.split(b'\t',1);local[path.decode()]=info.split()[2].decode()
    assert remote==local
    report_url=f'https://raw.githubusercontent.com/{REPO}/{commit}/reviews/{SLUG}/FINAL_REVIEW.md'
    with public_open(report_url,timeout=50) as f:report_bytes=f.read()
    assert hashlib.sha256(report_bytes).hexdigest()==sha(ROOT/'FINAL_REVIEW.md')
    downloaded=PUB/'PUBLIC_VERIFY.zip'
    with public_open(assets[0]['url'],timeout=60) as response,downloaded.open('xb') as output:
        shutil_copy_progress(response,output,assets[0]['bytes'])
    assert sha(downloaded)==receipt['sha256'] and downloaded.stat().st_size==receipt['bytes']
    with zipfile.ZipFile(downloaded) as z:assert z.testzip() is None
    after=api(token,'GET','/repos/'+REPO)
    assert after['default_branch']==before['default_branch'] and after['private']==before['private']
    result=dict(status='PUBLIC_VERIFIED',commit=commit,branch=BRANCH,release_url=release['html_url'],
        report_url=f'https://github.com/{REPO}/blob/{commit}/reviews/{SLUG}/FINAL_REVIEW.md',assets=assets,
        public_tree_files_matched=len(local),public_report_sha256=sha(ROOT/'FINAL_REVIEW.md'),
        public_zip_sha256=sha(downloaded),public_zip_crc_pass=True,default_branch_unchanged=True,
        visibility_unchanged=True,remote_instance_connections=0,local_delivered_zip_copies_removed=False)
    write(PUB/'PUBLIC_VERIFICATION.json',result)
    assert archive.resolve()==(ROOT/'deliveries'/archive.name).resolve() and archive.name.startswith('GAMECAM_LOCAL_NATIVE_U_DSINE_')
    assert downloaded.resolve()==(PUB/'PUBLIC_VERIFY.zip').resolve()
    archive.unlink();downloaded.unlink()
    result['local_delivered_zip_copies_removed']=True;write(PUB/'PUBLIC_VERIFICATION.json',result)
    print(json.dumps(result,indent=2),flush=True)

def shutil_copy_progress(source,target,total):
    done=0;last=-10
    for block in iter(lambda:source.read(2*1024**2),b''):
        target.write(block);done+=len(block);percent=int(100*done/total)
        if percent>=last+10:
            print(json.dumps(dict(public_download_percent=percent)),flush=True);last=percent

if __name__=='__main__':
    try:
        main()
    except BaseException as exc:
        # Redirect failures can contain short-lived signed URLs; log type/status only.
        PUB.mkdir(exist_ok=True)
        response=getattr(exc,'response',None)
        write(PUB/'PUBLICATION_STOPPED.json',dict(status='STOPPED',exception_type=type(exc).__name__,
            http_status=getattr(exc,'code',None) or getattr(response,'status_code',None),
            message='Detailed exception omitted to protect credentials and transient signed URLs',remote_instance_connections=0))
        print('PUBLICATION_STOPPED',type(exc).__name__,flush=True)
        raise SystemExit(1)

