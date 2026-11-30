"""Reuse existing server-scoped GitHub API publication; no credential export."""
import base64
import csv
import hashlib
import io
import json
import pathlib
import time
import zipfile
import requests
from common import ROOT,HISTORY,read,write,sha,load

REPO='Pseven0108/GameCam-VO'
BRANCH='codex/scale-observation-motion-audit-20261130'
PREFIX='reviews/scale-observation-motion-audit-20261130/'


def blob_sha(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def public_get(url,stream=False):
    for attempt in range(3):
        try:
            result=requests.get(url,stream=stream,timeout=40,headers={'User-Agent':'GameCam-review-verifier'})
            result.raise_for_status();return result
        except requests.RequestException:
            if attempt==2:raise RuntimeError('Anonymous review verification failed') from None
            time.sleep(1)


def main():
    out=ROOT/'publication';out.mkdir(exist_ok=True)
    receipt=read(ROOT/'deliveries/PACKAGE_RECEIPT.json')
    archive=pathlib.Path(receipt['archive'])
    if archive.stat().st_size>5*1024**2 or sha(archive)!=receipt['sha256']:
        raise RuntimeError('Small sealed archive identity/size gate')
    transport=load('reused_scoped_audit_publication',ROOT.parent/'GameCam-VO/operations/TASK011E_ARCHIVE_RECOVERY_R9_20261129/publish_recovery_review.py')
    api=transport.api
    state_path=out/'STATE.json'
    if not state_path.exists():
        before=api('GET')
        if before['private']:raise RuntimeError('Preserve visibility')
        refs=api('GET','/git/matching-refs/heads/'+BRANCH)
        if any(r['ref']=='refs/heads/'+BRANCH for r in refs):raise RuntimeError('Preserve existing branch')
        data=archive.read_bytes()
        print('PUBLISHING_SMALL_ORIGINAL_REVIEW',len(data),flush=True)
        blob=api('POST','/git/blobs',dict(content=base64.b64encode(data).decode('ascii'),encoding='base64'))
        if blob['sha']!=blob_sha(data):raise RuntimeError('Original archive object mismatch')
        entries=[dict(path='review-packages/'+archive.name,mode='100644',type='blob',sha=blob['sha'])]
        expected={'review-packages/'+archive.name:blob['sha']}
        for path in sorted((ROOT/'deliveries/expanded').rglob('*')):
            if not path.is_file():continue
            name=PREFIX+path.relative_to(ROOT/'deliveries/expanded').as_posix()
            data=path.read_bytes()
            entries.append(dict(path=name,mode='100644',type='blob',content=data.decode('utf-8')))
            expected[name]=blob_sha(data)
        extras={
            '.gitattributes':'* -text\n',
            'README.md':'# Scale-observation motion-guidance audit\n\n'+f'[完整评审]({PREFIX}FINAL_REVIEW.md) · [完整原始ZIP](review-packages/{archive.name})\n\nCPU-only review of102 sealed observations,175 deduplicated motion cases,1726 scalar actions. No new GPU/SLAM run. Observations do not reliably guide motion corrections across the four windows.\n',
            PREFIX+'PUBLICATION_NOTE.md':'# Publication note\n\n'+f'[完整原始ZIP](../../review-packages/{archive.name})\n\nSHA-256: `{receipt["sha256"]}`\n\n报告、代码与全部派生标量复核数据在Git树展开。无原始RGB、GT相机文件、权重或环境二进制。由既有专用凭据包装器发布，仅调用GitHub API；不导出凭据、不操作实验进程或GPU，保留仓库可见性、默认分支和历史结果。\n',
            'review-packages/'+archive.name+'.sha256':receipt['sha256']+'  '+archive.name+'\n'
        }
        for name,content in extras.items():
            entries.append(dict(path=name,mode='100644',type='blob',content=content));expected[name]=blob_sha(content.encode())
        tree=api('POST','/git/trees',dict(tree=entries))['sha']
        commit=api('POST','/git/commits',dict(message='Publish CPU audit of scale observations and motion-correction guidance',tree=tree,parents=[]))['sha']
        write(state_path,dict(commit=commit,tree=tree,expected=expected,original_default_branch=before['default_branch'],ref_created=False))
    state=read(state_path)
    if not state['ref_created']:
        api('POST','/git/refs',dict(ref='refs/heads/'+BRANCH,sha=state['commit']))
        state['ref_created']=True;write(state_path,state)
    tree=api('GET','/git/trees/'+state['commit']+'?recursive=1')
    if tree['truncated'] or {r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}!=state['expected']:
        raise RuntimeError('Expanded tree identity mismatch')
    raw=f'https://raw.githubusercontent.com/{REPO}/{state["commit"]}/'
    if hashlib.sha256(public_get(raw+PREFIX+'FINAL_REVIEW.md').content).hexdigest()!=sha(ROOT/'FINAL_REVIEW.md'):
        raise RuntimeError('Public report mismatch')
    downloaded=out/'PUBLIC_VERIFY.zip'
    if not downloaded.exists():
        with public_get(raw+'review-packages/'+archive.name,stream=True) as response, downloaded.open('xb') as handle:
            for data in response.iter_content(2**20):handle.write(data)
    if sha(downloaded)!=receipt['sha256']:raise RuntimeError('Public original ZIP mismatch')
    with zipfile.ZipFile(downloaded) as package:
        assert package.testzip() is None
        rows=list(csv.DictReader(io.StringIO(package.read('SHA256_MANIFEST.csv').decode())))
        for row in rows:
            data=package.read(row['path'])
            if len(data)!=int(row['bytes']) or hashlib.sha256(data).hexdigest()!=row['sha256']:
                raise RuntimeError('Public internal manifest mismatch')
    after=api('GET')
    if after['private'] or after['default_branch']!=state['original_default_branch']:
        raise RuntimeError('Repository settings drift')
    result=dict(status='PUBLIC_VERIFIED',commit=state['commit'],branch=BRANCH,
        report_url=f'https://github.com/{REPO}/blob/{state["commit"]}/{PREFIX}FINAL_REVIEW.md',
        expanded_url=f'https://github.com/{REPO}/tree/{state["commit"]}/{PREFIX}',
        zip_url=f'https://github.com/{REPO}/raw/{state["commit"]}/review-packages/{archive.name}',
        public_tree_files_verified=len(state['expected']),internal_sha256_verified=len(rows),
        zip_sha256=receipt['sha256'],public_zip_crc_pass=True,anonymous_report_and_zip_verified=True,
        default_branch_unchanged=True,visibility_unchanged=True,credential_exported=False,
        scientific_GPU_runs=0,new_tracking_runs=0,local_delivered_zip_copies_removed=False)
    write(out/'PUBLIC_VERIFICATION.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
