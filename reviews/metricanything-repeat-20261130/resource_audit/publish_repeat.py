"""Scoped GitHub API publication using the established credential wrapper."""
import base64
import csv
import hashlib
import io
import json
import pathlib
import time
import zipfile
import requests
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from common import ROOT,read,write,sha,load

REPO='Pseven0108/GameCam-VO'
BRANCH='codex/metricanything-repeat-20261130-r3'
PREFIX='reviews/metricanything-repeat-20261130/'


def blob_sha(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def fetch(url,stream=False):
    for attempt in range(3):
        try:
            response=requests.get(url,stream=stream,timeout=45,headers={'User-Agent':'GameCam-review-verifier'});response.raise_for_status();return response
        except requests.RequestException:
            if attempt==2:raise RuntimeError('Anonymous published-byte verification failed') from None
            time.sleep(1)


def main():
    out=ROOT/'publication';out.mkdir(exist_ok=True)
    receipt=read(ROOT/'deliveries/PACKAGE_RECEIPT.json');archive=pathlib.Path(receipt['archive'])
    if sha(archive)!=receipt['sha256'] or archive.stat().st_size>25*1024**2:
        raise RuntimeError('Archive integrity/API-size gate; preserve sealed review')
    transport=load('reused_scoped_metricanything_publication',ROOT.parent/'GameCam-VO/operations/TASK011E_ARCHIVE_RECOVERY_R9_20261129/publish_recovery_review.py')
    api=transport.api;state_path=out/'STATE.json'
    if not state_path.exists():
        before=api('GET')
        if before['private']:raise RuntimeError('Preserve visibility')
        refs=api('GET','/git/matching-refs/heads/'+BRANCH)
        if any(row['ref']=='refs/heads/'+BRANCH for row in refs):raise RuntimeError('Preserve existing branch')
        data=archive.read_bytes();print('PUBLISHING_ORIGINAL_ZIP',len(data),flush=True)
        blob=api('POST','/git/blobs',dict(content=base64.b64encode(data).decode('ascii'),encoding='base64'))
        if blob['sha']!=blob_sha(data):raise RuntimeError('Archive Git object mismatch')
        entries=[dict(path='review-packages/'+archive.name,mode='100644',type='blob',sha=blob['sha'])]
        expected={'review-packages/'+archive.name:blob['sha']};binary=[]
        for file in sorted((ROOT/'deliveries/expanded').rglob('*')):
            if not file.is_file():continue
            relative=file.relative_to(ROOT/'deliveries/expanded').as_posix()
            if file.suffix in {'.npz','.npy','.zip'}:
                binary.append(dict(path=relative,bytes=file.stat().st_size,sha256=sha(file)));continue
            name=PREFIX+relative;data=file.read_bytes();expected[name]=blob_sha(data)
            try:content=data.decode('utf-8')
            except UnicodeDecodeError:
                small=api('POST','/git/blobs',dict(content=base64.b64encode(data).decode('ascii'),encoding='base64'))
                if small['sha']!=expected[name]:raise RuntimeError('Raw log Git object mismatch')
                entries.append(dict(path=name,mode='100644',type='blob',sha=small['sha']))
            else:entries.append(dict(path=name,mode='100644',type='blob',content=content))
        score=read(ROOT/'results/SCORING_COMPLETE.json')
        verdict=','.join(g['environment'] for g in score['environment_gates'] if g['eligible_for_further_research']) or 'none'
        extras={'.gitattributes':'* -text\n',
          'README.md':'# MetricAnything prompt-free Student DepthMap: 24-condition repeatability\n\n'+f'[完整评审]({PREFIX}FINAL_REVIEW.md) · [完整原始ZIP](review-packages/{archive.name})\n\nFour fixed VIPER64-frame windows,two methods,seeds44/45/46;24 terminal conditions. Eligible environments under prospective development gates: '+verdict+'. Historical seed43 is excluded from new gates. Both prior resource interruptions and the first-condition resource review are retained.\n',
          PREFIX+'PUBLICATION_NOTE.md':'# Publication note\n\n'+f'[完整原始ZIP](../../review-packages/{archive.name})\n\nSHA-256: `{receipt["sha256"]}`\n\n报告、代码、标量数据、日志和源码证据在Git树展开；派生位姿与参考地图在原始ZIP中，见EXPANDED_CONTENTS.json。其余稠密缓存与地图原件留在本地并有哈希清单。原始RGB、GT相机文件、权重、环境和CUDA二进制不分发。采用已有专用凭据包装器发布；不导出凭据、不操作研究实例进程/GPU，保留默认分支、可见性和历史结果。\n',
          PREFIX+'EXPANDED_CONTENTS.json':json.dumps(dict(binary_files_in_complete_original_zip=binary,zip_sha256=receipt['sha256'],zip_path='review-packages/'+archive.name),indent=2)+'\n',
          'review-packages/'+archive.name+'.sha256':receipt['sha256']+'  '+archive.name+'\n'}
        for name,content in extras.items():
            entries.append(dict(path=name,mode='100644',type='blob',content=content));expected[name]=blob_sha(content.encode())
        print('CREATING_EXPANDED_REVIEW',len(entries),flush=True)
        tree=api('POST','/git/trees',dict(tree=entries))['sha']
        commit=api('POST','/git/commits',dict(message='Publish MetricAnything 24-condition repeatability and CPU diagnostic review',tree=tree,parents=[]))['sha']
        write(state_path,dict(commit=commit,tree=tree,expected=expected,original_default_branch=before['default_branch'],ref_created=False))
    state=read(state_path)
    if not state['ref_created']:
        api('POST','/git/refs',dict(ref='refs/heads/'+BRANCH,sha=state['commit']));state['ref_created']=True;write(state_path,state)
    tree=api('GET','/git/trees/'+state['commit']+'?recursive=1')
    if tree['truncated'] or {r['path']:r['sha'] for r in tree['tree'] if r['type']=='blob'}!=state['expected']:raise RuntimeError('Expanded tree mismatch')
    raw=f'https://raw.githubusercontent.com/{REPO}/{state["commit"]}/'
    if hashlib.sha256(fetch(raw+PREFIX+'FINAL_REVIEW.md').content).hexdigest()!=sha(ROOT/'FINAL_REVIEW.md'):raise RuntimeError('Public report mismatch')
    downloaded=out/'PUBLIC_VERIFY.zip'
    if not downloaded.exists():
        with fetch(raw+'review-packages/'+archive.name,stream=True) as response,downloaded.open('xb') as handle:
            for block in response.iter_content(2**20):handle.write(block)
    if sha(downloaded)!=receipt['sha256']:raise RuntimeError('Public ZIP differs')
    with zipfile.ZipFile(downloaded) as package:
        assert package.testzip() is None
        rows=list(csv.DictReader(io.StringIO(package.read('SHA256_MANIFEST.csv').decode('utf-8-sig'))))
        for row in rows:
            value=package.read(row['path'])
            if len(value)!=int(row['bytes']) or hashlib.sha256(value).hexdigest()!=row['sha256']:raise RuntimeError('Public internal SHA differs')
    after=api('GET')
    if after['private'] or after['default_branch']!=state['original_default_branch']:raise RuntimeError('Repository metadata drift')
    result=dict(status='PUBLIC_VERIFIED',commit=state['commit'],branch=BRANCH,
      report_url=f'https://github.com/{REPO}/blob/{state["commit"]}/{PREFIX}FINAL_REVIEW.md',
      expanded_url=f'https://github.com/{REPO}/tree/{state["commit"]}/{PREFIX}',
      zip_url=f'https://github.com/{REPO}/raw/{state["commit"]}/review-packages/{archive.name}',
      public_tree_files_verified=len(state['expected']),internal_sha256_verified=len(rows),zip_sha256=receipt['sha256'],
      public_zip_crc_pass=True,anonymous_report_and_zip_verified=True,credential_exported=False,
      default_branch_unchanged=True,visibility_unchanged=True,scientific_remote_runs=0,local_delivered_zip_copies_removed=False)
    write(out/'PUBLIC_VERIFICATION.json',result);print(json.dumps(result,indent=2))


if __name__=='__main__':main()
