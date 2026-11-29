"""Publish the new sealed review only, in a separate checkout and branch."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,shutil,subprocess,urllib.request,zipfile
ROOT=Path(__file__).resolve().parent;PUB=ROOT/'publication';REPO=PUB/'repo'
SLUG='local-depth-candidate-repeats-20261129';BRANCH='codex/'+SLUG;TAG=SLUG
REMOTE='Pseven0108/GameCam-VO'
ARCHIVE=ROOT/'deliveries/GAMECAM_LOCAL_DEPTH_CANDIDATE_REPEATS_REVIEW.zip'
PREVIOUS=ROOT.parent/'GameCam-VO-A5-GRID-SHIFT-20261129/publication/repo'
HELPER=ROOT.parent/'GameCam-VO-MODULE-REVIEWS-PUBLICATION-20261129/publish_reviews.py'
spec=importlib.util.spec_from_file_location('sealed_publication_helper',HELPER)
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)

def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):return helper.digest(p)
def git(*args,cwd=None):
    r=subprocess.run(['git',*args],cwd=cwd or REPO,capture_output=True,text=True,encoding='utf-8',errors='replace',
        env=dict(os.environ,GCM_INTERACTIVE='Never',GIT_TERMINAL_PROMPT='0'))
    if r.returncode:raise RuntimeError('Git publication failed: '+r.stderr[:1800])
    return r.stdout.strip()

def prepare():
    if REPO.exists():raise FileExistsError('Never overwrite a publication checkout')
    v=json.loads((ROOT/'deliveries/PACKAGE_VERIFICATION.json').read_text())
    if sha(ARCHIVE)!=v['sha256']:raise RuntimeError('Sealed ZIP drift')
    PUB.mkdir();git('clone','--shared','--no-checkout',str(PREVIOUS),str(REPO),cwd=PUB)
    git('checkout','-b',BRANCH,'0bd3fdd8e7092b0366508487a38a54b2f352e134')
    git('remote','set-url','origin',f'https://github.com/{REMOTE}.git')
    git('config','core.autocrlf','false');git('config','user.name','GameCam-VO Research');git('config','user.email','codex@users.noreply.github.com')
    out=REPO/'reviews'/SLUG;out.mkdir()
    expanded=[];skipped=[]
    with zipfile.ZipFile(ARCHIVE) as z:
        if z.testzip():raise RuntimeError('Bad sealed ZIP CRC')
        for entry in z.infolist():
            if entry.is_dir():continue
            p=Path(entry.filename)
            if p.is_absolute() or '..' in p.parts or ':' in entry.filename:raise RuntimeError('Unsafe ZIP path')
            if p.suffix.lower() in {'.npz','.npy'}:
                skipped.append(dict(path=entry.filename,bytes=entry.file_size));continue
            data=z.read(entry);target=out/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
            expanded.append(dict(path=entry.filename,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    asset=f'https://github.com/{REMOTE}/releases/download/{TAG}/{ARCHIVE.name}'
    (out/'PUBLICATION_NOTE.md').write_text('# Publication note\n\n[Full original review ZIP]('+asset+')\n\nSHA256: `'+v['sha256']+'`\n\n'
        'Expanded reports/source/logs/tables/figures are present here. Large derived NPZ/NPY arrays are in the complete original ZIP and listed below. '
        'Input RGB, original GT, weights, extensions, environment binaries and credentials are excluded.\n',encoding='utf-8')
    write(out/'EXPANDED_CONTENTS.json',dict(archive_url=asset,archive_sha256=v['sha256'],expanded=expanded,arrays_in_full_zip=skipped))
    shutil.copyfile(ROOT/'deliveries'/(ARCHIVE.name+'.sha256'),out/(ARCHIVE.name+'.sha256'))
    results=json.loads((ROOT/'candidate/evaluation/RESULTS.json').read_text())
    entry=f'\n\n## 2026-11-29：两个候选的12次配对重复验证\n\n[完整报告](reviews/{SLUG}/FINAL_REVIEW.md) · [完整原始ZIP]({asset})\n\n'
    entry+='计划四组×Seed43/44/45。实际4次完整成功、1次CUDA错误停止、7次未启动，0次重试。三种子重复性尚未建立；历史成绩不填补缺失。一项Train开发窗口，不接触服务器实验。\n'
    for name in ['MODULE_TRANSPLANT_REVIEW_INDEX.md','README.md']:
        with (REPO/name).open('a',encoding='utf-8') as f:f.write(entry)
    git('add','--','reviews/'+SLUG,'MODULE_TRANSPLANT_REVIEW_INDEX.md','README.md')
    git('commit','-m','Archive paired-repeat partial results and fifth-attempt CUDA failure')
    commit=git('rev-parse','HEAD');git('tag',TAG,commit)
    write(PUB/'PREPARATION.json',dict(commit=commit,branch=BRANCH,tag=TAG,zip=v,expanded_files=len(expanded),arrays_in_full_zip=len(skipped),
        final_report=f'https://github.com/{REMOTE}/blob/{commit}/reviews/{SLUG}/FINAL_REVIEW.md',
        index=f'https://github.com/{REMOTE}/blob/{commit}/MODULE_TRANSPLANT_REVIEW_INDEX.md',archive_url=asset))
    print(json.dumps(dict(prepared=True,commit=commit,expanded_files=len(expanded),arrays=len(skipped))),flush=True)

def push():
    r=json.loads((PUB/'PREPARATION.json').read_text());token=helper.credential();meta=helper.api(token,'GET',f'/repos/{REMOTE}')
    if meta['private']:raise RuntimeError('Unexpected private visibility; do not change')
    git('push','origin',f'HEAD:refs/heads/{BRANCH}');git('push','origin',f'refs/tags/{TAG}:refs/tags/{TAG}')
    refs=git('ls-remote','origin',f'refs/heads/{BRANCH}',f'refs/tags/{TAG}')
    if any(line.split()[0]!=r['commit'] for line in refs.splitlines()):raise RuntimeError('Remote commit mismatch')
    write(PUB/'PUSH_VERIFICATION.json',dict(commit=r['commit'],refs=refs,default_branch=meta['default_branch'],visibility_unchanged=True))
    print('PUSH_VERIFIED',r['commit'],flush=True)

def release():
    r=json.loads((PUB/'PREPARATION.json').read_text());token=helper.credential()
    rel=helper.api(token,'POST',f'/repos/{REMOTE}/releases',dict(tag_name=TAG,target_commitish=r['commit'],name='Depth-prior repeats: 4 complete, CUDA stop, full failure evidence',
        draft=True,prerelease=False,make_latest='false',body=f"[Full report]({r['final_report']})\n\n"
        'Planned four arms x three seed blocks; actual4 complete seed43 runs,1 failed seed44 attempt,7 not started. Zero retries; repeatability not established. One64-frame VIPER Train Day004 development window. '
        'All new trajectories, raw logs, intermediate arrays, test records and original SHA manifest in the full ZIP. '
        'No production change, server connection or automatic next-stage experiment. '
        f"ZIP SHA256: `{r['zip']['sha256']}`"))
    write(PUB/'RELEASE_STARTED.json',dict(id=rel['id'],tag=TAG));assets=[]
    for p in [ARCHIVE,ROOT/'deliveries'/(ARCHIVE.name+'.sha256')]:
        a=helper.upload(token,rel['upload_url'],p)
        if a['size']!=p.stat().st_size or a.get('digest')!='sha256:'+sha(p):raise RuntimeError('Release digest mismatch')
        assets.append(dict(name=p.name,bytes=a['size'],sha256=sha(p),github_digest=a['digest'],url=a['browser_download_url']))
        write(PUB/'ASSET_VERIFICATION.json',assets)
    rel=helper.api(token,'PATCH',f'/repos/{REMOTE}/releases/{rel["id"]}',dict(draft=False,make_latest='false'))
    write(PUB/'RELEASE_PUBLICATION.json',dict(release_url=rel['html_url'],commit=r['commit'],assets=assets))
    print('RELEASE_PUBLISHED',rel['html_url'],flush=True)

def verify():
    r=json.loads((PUB/'PREPARATION.json').read_text())
    raw=f'https://raw.githubusercontent.com/{REMOTE}/{r["commit"]}/reviews/{SLUG}/FINAL_REVIEW.md'
    with urllib.request.urlopen(urllib.request.Request(raw,headers={'User-Agent':'GameCam-review-verification'}),timeout=45) as response:content=response.read();status=response.status
    if status!=200 or content!=(ROOT/'deliveries/expanded/FINAL_REVIEW.md').read_bytes():raise RuntimeError('Public report mismatch')
    h=hashlib.sha256();size=0
    with urllib.request.urlopen(urllib.request.Request(r['archive_url'],headers={'User-Agent':'GameCam-review-verification'}),timeout=60) as response:
        zip_status=response.status
        for block in iter(lambda:response.read(4*1024**2),b''):h.update(block);size+=len(block)
    if zip_status!=200 or h.hexdigest()!=r['zip']['sha256'] or size!=r['zip']['bytes']:raise RuntimeError('Public ZIP mismatch')
    meta=helper.api(helper.credential(),'GET',f'/repos/{REMOTE}')
    before=json.loads((PUB/'PUSH_VERIFICATION.json').read_text())
    if meta['private'] or meta['default_branch']!=before['default_branch']:raise RuntimeError('Repository state changed')
    write(PUB/'PUBLIC_VERIFICATION.json',dict(commit=r['commit'],report_matches=True,zip_matches=True,zip_sha256=h.hexdigest(),zip_bytes=size,report_http=status,zip_http=zip_status,
        final_report=r['final_report'],archive_url=r['archive_url'],visibility_unchanged=True,default_branch_unchanged=True))
    print(json.dumps(dict(public_verified=True,commit=r['commit'],zip_bytes=size)),flush=True)

def cleanup():
    r=json.loads((PUB/'PUBLIC_VERIFICATION.json').read_text())
    if not r['zip_matches'] or not r['report_matches'] or sha(ARCHIVE)!=r['zip_sha256']:raise RuntimeError('Missing published verification')
    p=ARCHIVE.resolve()
    if p.parent!=(ROOT/'deliveries').resolve() or p.name!='GAMECAM_LOCAL_DEPTH_CANDIDATE_REPEATS_REVIEW.zip':raise RuntimeError('Unexpected cleanup path')
    p.unlink()
    write(PUB/'LOCAL_ZIP_CLEANUP.json',dict(deleted=str(p),published_sha256=r['zip_sha256'],expanded_reports_retained=True,raw_evidence_retained=True,reason='Standing user preference after verified publication'))
    print('ONLY_VERIFIED_DELIVERED_ZIP_REMOVED',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','push','release','verify','cleanup']);globals()[p.parse_args().mode]()
