"""Capture the B1d-to-Consensus adapter change outside the project Git worktree."""
import shutil
import subprocess

from control import HERE,write
from io_utils import sha
from workflow_protocol import PHASE

def main():
    base=HERE.parent/'STAGE_B1D_FINAL_CONFLUENCE_20261203'
    post=HERE/'post_seal'
    repo=post/'algorithm_git'
    repo.mkdir(parents=True,exist_ok=False)
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=repo).decode('utf-8')
    git('init','--initial-branch=codex/consensus-adapter')
    git('config','core.autocrlf','false')
    git('config','user.name','GameCam-VO Research')
    git('config','user.email','codex@users.noreply.github.com')
    path='ba_adapter.py'
    shutil.copyfile(base/path,repo/path);git('add',path);git('commit','-m','Record frozen B1d Final BA adapter')
    before=git('rev-parse','HEAD').strip()
    shutil.copyfile(HERE/path,repo/path);git('add',path);git('commit','-m','Apply consensus gauge and Pass 1 GentleCap')
    after=git('rev-parse','HEAD').strip()
    diff=post/'ALGORITHM.diff'
    diff.write_text(git('diff','--no-ext-diff',before,after),encoding='utf-8',newline='\n')
    write(post/'ALGORITHM_COMMITS.json',dict(phase=PHASE,parent=before,change=after,source=path,
        before_sha256=sha(base/path),after_sha256=sha(HERE/path),diff_sha256=sha(diff)))

if __name__=='__main__':
    main()
