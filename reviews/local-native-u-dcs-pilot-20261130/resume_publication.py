"""Continue the already prepared publication after checking external state."""
import hashlib
import json
import os
import pathlib
import subprocess
import urllib.error
import zipfile
import publish_delivery as p
from dcs_utils import ROOT,read,write,sha

def maybe(token,path):
    try:return p.api(token,'GET',path)
    except urllib.error.HTTPError as e:
        if e.code==404:return None
        raise

def main():
    token=p.credential();prepared=read(p.PUB/'COMMIT_PREPARATION.json');commit=prepared['commit']
    receipt=read(ROOT/'deliveries/PACKAGE_RECEIPT.json');archive=pathlib.Path(receipt['archive'])
    assert sha(archive)==receipt['sha256'];before=read(p.PUB/'REPOSITORY_BEFORE.json')
    base='/repos/'+p.REPO
    branch=maybe(token,base+'/git/ref/heads/'+p.BRANCH)
    if branch is None:
        print('PUSH_PREPARED_COMMIT',commit,flush=True)
        result=subprocess.run(['git','-c','http.sslBackend=openssl','-c','http.version=HTTP/1.1',
            '--git-dir',str(p.PUB/'objects.git'),'push','https://github.com/'+p.REPO+'.git',commit+':refs/heads/'+p.BRANCH],
            capture_output=True,env=dict(os.environ,GCM_INTERACTIVE='Never',GIT_TERMINAL_PROMPT='0'))
        if result.returncode:raise RuntimeError('Prepared Git push failed: '+result.stderr.decode('utf-8','replace')[:400])
        branch=p.api(token,'GET',base+'/git/ref/heads/'+p.BRANCH)
    assert branch['object']['sha']==commit,'Existing publication branch mismatch; stop'
    print('PUBLIC_BRANCH_VERIFIED',flush=True)
    release=maybe(token,base+'/releases/tags/'+p.TAG)
    if release is None:
        release=p.api(token,'POST',base+'/releases',dict(tag_name=p.TAG,target_commitish=commit,
            name='Local native U + DCS: four environments, complete review',draft=True,prerelease=False,make_latest='false',
            body=f'Local VIPER bounded DCS pilot. Completion, intervention coverage and frozen development gate are in the report.\n\n'
                 f'[Fixed review](https://github.com/{p.REPO}/blob/{commit}/reviews/{p.SLUG}/FINAL_REVIEW.md)\n\n'
                 f'Complete original ZIP SHA-256: `{receipt["sha256"]}`. Remote instance connections:0.'))
        write(p.PUB/'RELEASE_DRAFT.json',dict(id=release['id'],tag=p.TAG,commit=commit))
    for path in [archive,ROOT/'deliveries'/(archive.name+'.sha256')]:
        current=p.api(token,'GET',base+'/releases/'+str(release['id']))
        existing=next((a for a in current['assets'] if a['name']==path.name),None)
        if existing:
            assert existing['size']==path.stat().st_size and existing.get('digest')=='sha256:'+sha(path),'Existing asset incomplete or identity mismatch'
        else:
            asset=p.upload(token,release['upload_url'],path)
            assert asset['size']==path.stat().st_size and asset.get('digest')=='sha256:'+sha(path)
        print('PUBLICATION_ASSET_IDENTITY_VERIFIED',path.name,flush=True)
    if release['draft']:p.api(token,'PATCH',base+'/releases/'+str(release['id']),dict(draft=False,make_latest='false'))
    release=p.api(token,'GET',base+'/releases/tags/'+p.TAG)
    assert not release['draft']
    assets=[]
    for name in [archive.name,archive.name+'.sha256']:
        asset=next(a for a in release['assets'] if a['name']==name)
        assert '/releases/download/'+p.TAG+'/' in asset['browser_download_url']
        assets.append(dict(name=name,bytes=asset['size'],sha256=asset['digest'].split(':',1)[1],url=asset['browser_download_url']))
    write(p.PUB/'RELEASE_PUBLICATION.json',dict(commit=commit,release_url=release['html_url'],assets=assets))
    tree=p.api(token,'GET',base+'/git/trees/'+commit+'?recursive=1');assert not tree['truncated']
    remote={r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}
    local={}
    for line in p.git('ls-tree','-rz','--full-tree',commit).split(b'\0'):
        if line:
            info,path=line.split(b'\t',1);local[path.decode()]=info.split()[2].decode()
    assert remote==local
    url=f'https://raw.githubusercontent.com/{p.REPO}/{commit}/reviews/{p.SLUG}/FINAL_REVIEW.md'
    with p.public_open(url,timeout=50) as source:assert hashlib.sha256(source.read()).hexdigest()==sha(ROOT/'FINAL_REVIEW.md')
    with p.public_open(assets[1]['url'],timeout=50) as source:assert hashlib.sha256(source.read()).hexdigest()==sha(ROOT/'deliveries'/(archive.name+'.sha256'))
    downloaded=p.PUB/'PUBLIC_VERIFY.zip';assert not downloaded.exists()
    with p.public_open(assets[0]['url'],timeout=60) as source,downloaded.open('xb') as output:p.shutil_copy_progress(source,output,receipt['bytes'])
    assert downloaded.stat().st_size==receipt['bytes'] and sha(downloaded)==receipt['sha256']
    with zipfile.ZipFile(downloaded) as z:assert z.testzip() is None
    after=p.api(token,'GET',base)
    assert after['private']==before['private'] and after['default_branch']==before['default_branch']
    result=dict(status='PUBLIC_VERIFIED',commit=commit,branch=p.BRANCH,release_url=release['html_url'],
        report_url=f'https://github.com/{p.REPO}/blob/{commit}/reviews/{p.SLUG}/FINAL_REVIEW.md',assets=assets,
        public_tree_files_matched=len(local),public_report_anonymous_download=True,public_checksum_anonymous_download=True,public_zip_anonymous_download=True,
        public_zip_sha256=sha(downloaded),public_zip_crc_pass=True,visibility_unchanged=True,default_branch_unchanged=True,
        remote_instance_connections=0,local_delivered_zip_copies_removed=False)
    write(p.PUB/'PUBLIC_VERIFICATION.json',result)
    assert archive.resolve()==(ROOT/'deliveries'/'GAMECAM_LOCAL_NATIVE_U_DCS_PILOT_REVIEW_20261130.zip').resolve()
    assert downloaded.resolve()==(p.PUB/'PUBLIC_VERIFY.zip').resolve()
    archive.unlink();downloaded.unlink();result['local_delivered_zip_copies_removed']=True
    write(p.PUB/'PUBLIC_VERIFICATION.json',result);print(json.dumps(result,indent=2),flush=True)

if __name__=='__main__':main()
