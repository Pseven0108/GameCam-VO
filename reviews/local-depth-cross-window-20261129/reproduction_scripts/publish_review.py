"""Publish an isolated cross-window review branch and original Release archive."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE
PUB=HERE/"publication"
REPO=PUB/"repo"
REMOTE="Pseven0108/GameCam-VO"
SLUG="local-depth-cross-window-20261129"
BRANCH="codex/"+SLUG
TAG=SLUG
ARCHIVE=HERE/"deliveries/GAMECAM_LOCAL_DEPTH_CROSS_WINDOW_REVIEW.zip"
HELPER=ROOT.parent/"GameCam-VO-MODULE-REVIEWS-PUBLICATION-20261129/publish_reviews.py"
spec=importlib.util.spec_from_file_location("authorized_publication_helper",HELPER)
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)


def write(path,value):
    with Path(path).open("x",encoding="utf-8") as f:json.dump(value,f,ensure_ascii=False,indent=2)


def sha(path):return helper.digest(path)


def git(*args,cwd=None):
    p=subprocess.run(["git",*args],cwd=cwd or REPO,capture_output=True,text=True,encoding="utf-8",errors="replace",
        env=dict(os.environ,GCM_INTERACTIVE="Never",GIT_TERMINAL_PROMPT="0"))
    if p.returncode:raise RuntimeError("Git publication failed: "+p.stderr[:1600])
    return p.stdout.strip()


def prepare():
    if PUB.exists():raise FileExistsError("Preserve any existing publication checkout")
    v=json.loads((HERE/"deliveries/PACKAGE_VERIFICATION.json").read_text(encoding="utf-8"))
    assert sha(ARCHIVE)==v["sha256"] and v["planned"]==36
    PUB.mkdir()
    git("clone","--shared","--no-checkout",str(ROOT.parent/"GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129/resume_20261129_01/publication/repo"),str(REPO),cwd=PUB)
    git("checkout","-b",BRANCH,"f2c36297b0d4ebf26264014cc8f2221a486d5cb3")
    git("remote","set-url","origin",f"https://github.com/{REMOTE}.git")
    git("config","core.autocrlf","false");git("config","user.name","GameCam-VO Research")
    git("config","user.email","codex@users.noreply.github.com")
    out=REPO/"reviews"/SLUG;out.mkdir()
    expanded=[];large=[]
    with zipfile.ZipFile(ARCHIVE) as z:
        if z.testzip():raise RuntimeError("Sealed archive CRC failure")
        for entry in z.infolist():
            if entry.is_dir():continue
            path=Path(entry.filename)
            if path.is_absolute() or ".." in path.parts or ":" in entry.filename:raise RuntimeError("Unsafe ZIP member")
            if path.suffix.lower() in {".npz",".npy",".pickle"}:
                large.append(dict(path=entry.filename,bytes=entry.file_size));continue
            data=z.read(entry);target=out/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
            expanded.append(dict(path=entry.filename,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    asset=f"https://github.com/{REMOTE}/releases/download/{TAG}/{ARCHIVE.name}"
    (out/"PUBLICATION_NOTE.md").write_text(
        "# Publication scope\n\n[Full original review ZIP]("+asset+")\n\nSHA256: `"+v["sha256"]+"`\n\n"
        "Reports, source, logs, tables, configurations and figures are expanded here. All derived large arrays and allocator metadata are in the full ZIP. "
        "No raw input RGB/GT, model weights, cached network outputs, built extensions or credentials. "
        "Historical reviews/Releases remain unchanged; this is a new frozen-candidate cross-window validation.\n",encoding="utf-8")
    write(out/"EXPANDED_CONTENTS.json",dict(archive=asset,sha256=v["sha256"],expanded=expanded,arrays_in_full_zip=large))
    shutil.copyfile(ARCHIVE.with_name(ARCHIVE.name+".sha256"),out/(ARCHIVE.name+".sha256"))
    entry=f"\n\n## 2026-11-29：冻结深度先验候选三环境新窗口验证\n\n[固定阶段报告](reviews/{SLUG}/FINAL_REVIEW.md) · [完整原始评审ZIP]({asset})\n\n"
    entry+="Night/Rain/Snow三个Train新窗口，四方案×三种子，36/36完整完成；同一有界显存策略。两个候选均未通过形状＋尺度联合筛选，不晋升Baseline。全部逐种子配对结果保留，不称最终盲测。\n"
    for name in ["MODULE_TRANSPLANT_REVIEW_INDEX.md","README.md"]:
        with (REPO/name).open("a",encoding="utf-8") as f:f.write(entry)
    git("add","--force","--","reviews/"+SLUG)
    git("add","--","MODULE_TRANSPLANT_REVIEW_INDEX.md","README.md")
    git("commit","-m","Validate frozen depth-prior candidates on three new VIPER windows")
    commit=git("rev-parse","HEAD");git("tag",TAG,commit)
    write(PUB/"PREPARATION.json",dict(commit=commit,branch=BRANCH,tag=TAG,zip=v,expanded_files=len(expanded),arrays_in_zip=len(large),
        final_report=f"https://github.com/{REMOTE}/blob/{commit}/reviews/{SLUG}/FINAL_REVIEW.md",
        archive_url=asset))
    print(json.dumps(dict(prepared=True,commit=commit,expanded=len(expanded),large_arrays=len(large))),flush=True)


def push():
    r=json.loads((PUB/"PREPARATION.json").read_text(encoding="utf-8"))
    meta=helper.api(helper.credential(),"GET",f"/repos/{REMOTE}")
    if meta["private"]:raise RuntimeError("Unexpected visibility; do not change it")
    git("push","origin",f"HEAD:refs/heads/{BRANCH}")
    git("push","origin",f"refs/tags/{TAG}:refs/tags/{TAG}")
    refs=git("ls-remote","origin",f"refs/heads/{BRANCH}",f"refs/tags/{TAG}")
    assert len(refs.splitlines())==2 and all(x.split()[0]==r["commit"] for x in refs.splitlines())
    write(PUB/"PUSH_VERIFICATION.json",dict(commit=r["commit"],refs=refs,default_branch=meta["default_branch"],visibility_unchanged=True))
    print("PUSH_VERIFIED",r["commit"],flush=True)


def release():
    r=json.loads((PUB/"PREPARATION.json").read_text(encoding="utf-8"));token=helper.credential()
    rel=helper.api(token,"POST",f"/repos/{REMOTE}/releases",dict(tag_name=TAG,target_commitish=r["commit"],
        name="Depth-prior candidates: three new VIPER windows, uniform runtime",
        draft=True,prerelease=False,make_latest="false",body=f"[Final review]({r['final_report']})\n\n"
        "36/36 pre-registered conditions complete: three new Train windows x four frozen arms x seeds43/44/45. Neither candidate passed the joint shape/scale screen; no baseline promotion. All outcomes are retained. "
        "Night010, Rain031, Snow034; each64 frames at640x360/stride1/buffer96. Uniform bounded native allocator; no model or algorithm tuning. "
        "All produced trajectories, derived arrays, raw logs, source, tests and SHA manifest in the full original ZIP. New to these candidates, not a fully blind test. No remote experiment access. "
        f"ZIP SHA256: `{r['zip']['sha256']}`"))
    write(PUB/"RELEASE_STARTED.json",dict(id=rel["id"],tag=TAG))
    assets=[]
    for path in [ARCHIVE,ARCHIVE.with_name(ARCHIVE.name+".sha256")]:
        a=helper.upload(token,rel["upload_url"],path)
        assert a["size"]==path.stat().st_size and a.get("digest")=="sha256:"+sha(path)
        assets.append(dict(name=path.name,bytes=a["size"],sha256=sha(path),github_digest=a["digest"],url=a["browser_download_url"]))
    rel=helper.api(token,"PATCH",f"/repos/{REMOTE}/releases/{rel['id']}",dict(draft=False,make_latest="false"))
    write(PUB/"RELEASE_PUBLICATION.json",dict(release_url=rel["html_url"],commit=r["commit"],assets=assets))
    print("RELEASE_PUBLISHED",rel["html_url"],flush=True)


def verify():
    r=json.loads((PUB/"PREPARATION.json").read_text(encoding="utf-8"))
    raw=f"https://raw.githubusercontent.com/{REMOTE}/{r['commit']}/reviews/{SLUG}/FINAL_REVIEW.md"
    with urllib.request.urlopen(urllib.request.Request(raw,headers={"User-Agent":"GameCam-review-verification"}),timeout=50) as resp:
        data=resp.read();report_http=resp.status
    assert data==(HERE/"deliveries/expanded/FINAL_REVIEW.md").read_bytes() and report_http==200
    h=hashlib.sha256();size=0
    with urllib.request.urlopen(urllib.request.Request(r["archive_url"],headers={"User-Agent":"GameCam-review-verification"}),timeout=60) as resp:
        zip_http=resp.status
        for block in iter(lambda:resp.read(4*1024**2),b""):h.update(block);size+=len(block)
    assert zip_http==200 and size==r["zip"]["bytes"] and h.hexdigest()==r["zip"]["sha256"]
    meta=helper.api(helper.credential(),"GET",f"/repos/{REMOTE}")
    before=json.loads((PUB/"PUSH_VERIFICATION.json").read_text(encoding="utf-8"))
    assert not meta["private"] and meta["default_branch"]==before["default_branch"]
    write(PUB/"PUBLIC_VERIFICATION.json",dict(commit=r["commit"],report_matches=True,zip_matches=True,
        zip_sha256=h.hexdigest(),zip_bytes=size,report_http=report_http,zip_http=zip_http,
        final_report=r["final_report"],archive_url=r["archive_url"],visibility_unchanged=True,default_branch_unchanged=True))
    print(json.dumps(dict(public_verified=True,commit=r["commit"],zip_bytes=size)),flush=True)


def cleanup():
    r=json.loads((PUB/"PUBLIC_VERIFICATION.json").read_text(encoding="utf-8"))
    assert r["zip_matches"] and r["report_matches"] and sha(ARCHIVE)==r["zip_sha256"]
    path=ARCHIVE.resolve()
    assert path.parent==(HERE/"deliveries").resolve() and path.name=="GAMECAM_LOCAL_DEPTH_CROSS_WINDOW_REVIEW.zip"
    path.unlink()
    write(PUB/"LOCAL_ZIP_CLEANUP.json",dict(deleted=str(path),published_sha256=r["zip_sha256"],
        expanded_reports_retained=True,all_original_successes_and_failures_retained=True,reason="Standing user delivery preference after public hash verification"))
    print("ONLY_VERIFIED_DELIVERED_ZIP_REMOVED",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("mode",choices=["prepare","push","release","verify","cleanup"])
    globals()[ap.parse_args().mode]()
