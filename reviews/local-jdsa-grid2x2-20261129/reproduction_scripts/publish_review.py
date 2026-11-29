"""Publish new independent review branch/Release; preserve visibility/default branch."""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from common import ROOT,CROSS,sha,put

PUB=ROOT/'publication';REPO=PUB/'repo';REMOTE='Pseven0108/GameCam-VO'
SLUG='local-jdsa-grid2x2-20261129';BRANCH='codex/'+SLUG;TAG=SLUG
ARCHIVE=ROOT/'deliveries/GAMECAM_LOCAL_JDSA_GRID2X2_REVIEW.zip'
HELPER=ROOT.parent/'GameCam-VO-MODULE-REVIEWS-PUBLICATION-20261129/publish_reviews.py'
spec=importlib.util.spec_from_file_location('authorized_publication_helper',HELPER)
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)

def git(*args,cwd=None):
    r=subprocess.run(['git',*args],cwd=cwd or REPO,capture_output=True,text=True,encoding='utf-8',errors='replace',
                     env=dict(os.environ,GCM_INTERACTIVE='Never',GIT_TERMINAL_PROMPT='0'))
    if r.returncode:raise RuntimeError('Publication git operation failed: '+r.stderr[:1600])
    return r.stdout.strip()

def prepare():
    if PUB.exists():raise FileExistsError('Preserve previous publication checkout')
    v=json.loads((ROOT/'deliveries/PACKAGE_VERIFICATION.json').read_text())
    assert sha(ARCHIVE)==v['sha256'] and v['complete']==12 and v['scored']==48
    PUB.mkdir()
    git('clone','--shared','--no-checkout',str(CROSS/'publication/repo'),str(REPO),cwd=PUB)
    git('checkout','-b',BRANCH,'b14abb0d7e826911edc8abd3750a50f1a89200c5')
    git('remote','set-url','origin',f'https://github.com/{REMOTE}.git')
    git('config','core.autocrlf','false');git('config','user.name','GameCam-VO Research');git('config','user.email','codex@users.noreply.github.com')
    target=REPO/'reviews'/SLUG;target.mkdir()
    expanded=[];large=[]
    with zipfile.ZipFile(ARCHIVE) as z:
        if z.testzip():raise RuntimeError('Original ZIP CRC failure')
        for entry in z.infolist():
            if entry.is_dir():continue
            path=Path(entry.filename)
            if path.is_absolute() or '..' in path.parts or ':' in entry.filename:raise RuntimeError('Unsafe ZIP path')
            if path.suffix.lower() in {'.npz','.npy','.pickle'}:
                large.append(dict(path=entry.filename,bytes=entry.file_size));continue
            data=z.read(entry);p=target/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
            expanded.append(dict(path=entry.filename,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    asset=f'https://github.com/{REMOTE}/releases/download/{TAG}/{ARCHIVE.name}'
    (target/'PUBLICATION_NOTE.md').write_text('# Publication scope\n\n[Complete original ZIP]('+asset+')\n\nSHA256: `'+v['sha256']+'`\n\n'
        'All12 new trajectories and36 sealed-control evidence sets are in the ZIP. Source, reports, logs, tables, configurations and figures are expanded. '
        'Only the grid changes, 5x5 to2x2. These windows were previously observed; this is an exploratory follow-up, not a new blind test. '
        'No dataset, model weight, cached model prediction, binary extension or credential is published.\n',encoding='utf-8')
    put(target/'EXPANDED_CONTENTS.json',dict(archive=asset,sha256=v['sha256'],expanded=expanded,arrays_in_full_zip=large))
    shutil.copyfile(ARCHIVE.with_name(ARCHIVE.name+'.sha256'),target/(ARCHIVE.name+'.sha256'))
    decision=json.loads((ROOT/'candidate/reports/FINAL_DECISION.json').read_text(encoding='utf-8'))
    text=f'\n\n## 2026-11-29：A5＋固定Pose JDSA，2×2尺度网格验证\n\n[固定阶段报告](reviews/{SLUG}/FINAL_REVIEW.md) · [完整原始评审ZIP]({asset})\n\n'
    text+=f"仅将5×5网格改为2×2；四个既有64帧窗口×三个种子，12/12新增完成，复用36条原版/A5/5×5对照。{decision['decision']}\n"
    for name in ['MODULE_TRANSPLANT_REVIEW_INDEX.md','README.md']:
        with (REPO/name).open('a',encoding='utf-8') as f:f.write(text)
    git('add','--force','--','reviews/'+SLUG);git('add','--','MODULE_TRANSPLANT_REVIEW_INDEX.md','README.md')
    git('commit','-m','Test fixed-pose JDSA with four-control scale grid on observed VIPER windows')
    commit=git('rev-parse','HEAD');git('tag',TAG,commit)
    put(PUB/'PREPARATION.json',dict(commit=commit,branch=BRANCH,tag=TAG,zip=v,expanded_files=len(expanded),arrays_in_zip=len(large),
        final_report=f'https://github.com/{REMOTE}/blob/{commit}/reviews/{SLUG}/FINAL_REVIEW.md',archive_url=asset))
    print(json.dumps(dict(prepared=True,commit=commit,expanded=len(expanded),arrays=len(large))),flush=True)

def push():
    r=json.loads((PUB/'PREPARATION.json').read_text());meta=helper.api(helper.credential(),'GET',f'/repos/{REMOTE}')
    if meta['private']:raise RuntimeError('Unexpected repository visibility; do not change it')
    git('push','origin',f'HEAD:refs/heads/{BRANCH}');git('push','origin',f'refs/tags/{TAG}:refs/tags/{TAG}')
    refs=git('ls-remote','origin',f'refs/heads/{BRANCH}',f'refs/tags/{TAG}')
    assert len(refs.splitlines())==2 and all(x.split()[0]==r['commit'] for x in refs.splitlines())
    put(PUB/'PUSH_VERIFICATION.json',dict(commit=r['commit'],refs=refs,default_branch=meta['default_branch'],visibility_unchanged=True))
    print('PUSH_VERIFIED',r['commit'],flush=True)

def release():
    r=json.loads((PUB/'PREPARATION.json').read_text());token=helper.credential()
    decision=json.loads((ROOT/'candidate/reports/FINAL_DECISION.json').read_text(encoding='utf-8'))
    rel=helper.api(token,'POST',f'/repos/{REMOTE}/releases',dict(tag_name=TAG,target_commitish=r['commit'],
        name='A5 + fixed-pose JDSA: 2x2 grid complexity follow-up',draft=True,prerelease=False,make_latest='false',
        body=f"[Final review]({r['final_report']})\n\n12/12 new local trajectories,36 reused sealed controls,48 independently scored. "
        'The only scientific change is25 to4 bilinear scale controls. Same A5, JDSA equations/order, original BA, final BA, filler and prior caches. '
        'Four previously observed Train windows, seeds43/44/45; no blind-test or universal gain claim. '
        f"{decision['decision']} Full logs, configurations, source, trajectories, intermediate JDSA arrays, tests and SHA manifest are included. "
        f"ZIP SHA256: `{r['zip']['sha256']}`"))
    put(PUB/'RELEASE_STARTED.json',dict(id=rel['id'],tag=TAG))
    assets=[]
    for p in [ARCHIVE,ARCHIVE.with_name(ARCHIVE.name+'.sha256')]:
        a=helper.upload(token,rel['upload_url'],p)
        assert a['size']==p.stat().st_size and a.get('digest')=='sha256:'+sha(p)
        assets.append(dict(name=p.name,bytes=a['size'],sha256=sha(p),github_digest=a['digest'],url=a['browser_download_url']))
    rel=helper.api(token,'PATCH',f'/repos/{REMOTE}/releases/{rel["id"]}',dict(draft=False,make_latest='false'))
    put(PUB/'RELEASE_PUBLICATION.json',dict(release_url=rel['html_url'],commit=r['commit'],assets=assets))
    print('RELEASE_PUBLISHED',rel['html_url'],flush=True)

def verify():
    r=json.loads((PUB/'PREPARATION.json').read_text())
    raw=f'https://raw.githubusercontent.com/{REMOTE}/{r["commit"]}/reviews/{SLUG}/FINAL_REVIEW.md'
    with urllib.request.urlopen(urllib.request.Request(raw,headers={'User-Agent':'GameCam-review-verification'}),timeout=60) as resp:
        data=resp.read();report_http=resp.status
    assert report_http==200 and data==(ROOT/'deliveries/expanded/FINAL_REVIEW.md').read_bytes()
    h=hashlib.sha256();size=0
    with urllib.request.urlopen(urllib.request.Request(r['archive_url'],headers={'User-Agent':'GameCam-review-verification'}),timeout=60) as resp:
        zip_http=resp.status
        for block in iter(lambda:resp.read(4*1024**2),b''):h.update(block);size+=len(block)
    assert zip_http==200 and size==r['zip']['bytes'] and h.hexdigest()==r['zip']['sha256']
    meta=helper.api(helper.credential(),'GET',f'/repos/{REMOTE}');before=json.loads((PUB/'PUSH_VERIFICATION.json').read_text())
    assert not meta['private'] and meta['default_branch']==before['default_branch']
    put(PUB/'PUBLIC_VERIFICATION.json',dict(commit=r['commit'],report_matches=True,zip_matches=True,zip_sha256=h.hexdigest(),
        zip_bytes=size,report_http=report_http,zip_http=zip_http,final_report=r['final_report'],archive_url=r['archive_url'],
        visibility_unchanged=True,default_branch_unchanged=True))
    print(json.dumps(dict(public_verified=True,commit=r['commit'],zip_bytes=size)),flush=True)

def cleanup():
    r=json.loads((PUB/'PUBLIC_VERIFICATION.json').read_text())
    assert r['zip_matches'] and r['report_matches'] and sha(ARCHIVE)==r['zip_sha256']
    p=ARCHIVE.resolve();assert p.parent==(ROOT/'deliveries').resolve() and p.name=='GAMECAM_LOCAL_JDSA_GRID2X2_REVIEW.zip'
    p.unlink()
    put(PUB/'LOCAL_ZIP_CLEANUP.json',dict(deleted=str(p),published_sha256=r['zip_sha256'],expanded_reports_retained=True,
        all_original_outputs_retained=True,reason='User delivery preference; only delivered ZIP after public hash verification'))
    print('ONLY_VERIFIED_DELIVERED_ZIP_REMOVED',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['prepare','push','release','verify','cleanup'])
    globals()[parser.parse_args().mode]()
