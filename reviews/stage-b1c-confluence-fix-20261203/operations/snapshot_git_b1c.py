"""Create a scoped Git diff without modifying the GameCam-VO working tree."""
import json
from pathlib import Path
import shutil
import subprocess

from control import HERE, write
from io_utils import sha


def main():
    base = HERE.parent/'STAGE_B1B_PRIOR_SCALE_CONFLUENCE_20261203'
    post = HERE/'post_seal'
    post.mkdir(exist_ok=True)
    repo = post/'algorithm_git'
    repo.mkdir(exist_ok=False)
    for args in [('init','--initial-branch=codex/b1c-algorithm'),('config','core.autocrlf','false'),
                 ('config','user.name','GameCam-VO Research'),('config','user.email','codex@users.noreply.github.com')]:
        subprocess.run(['git',*args],cwd=repo,check=True,capture_output=True)

    def git(*args):
        return subprocess.check_output(['git',*args],cwd=repo)

    names = ('b1_depth_adapter.py','online_prior.py','protocol.py','launch.py','validate_run.py',
             'check_b1_cpu.py','probe_contract.py','run_probe.py','run_matrix.py','prepare_b1.py',
             'ba_adapter.py','check_ba_cpu.py','score_b1c.py','report_b1c.py','admit_matrix_b1c.py')
    baseline = {}
    for name in names:
        original = base/name
        if name in ('score_b1c.py','report_b1c.py'):
            original = base/name.replace('b1c','b1b')
        if original.is_file():
            shutil.copyfile(original,repo/name)
            baseline[name]=dict(sha256=sha(original),source=str(original))
    git('add','--all')
    git('commit','-m','Record frozen Stage B1b adapters')
    parent = git('rev-parse','HEAD').decode().strip()
    for name in names:
        shutil.copyfile(HERE/name,repo/name)
    git('add','--all')
    git('commit','-m','Apply Stage B1c Norm98SafeCap and Top25 Final BA schedules')
    current = git('rev-parse','HEAD').decode().strip()
    diff = post/'ALGORITHM.diff'
    diff.write_bytes(git('diff','--no-ext-diff','--binary',parent,current))
    import ast
    functions=['clean_static','restore_similarity']
    def core(path):
        return {node.name:ast.dump(node,include_attributes=False)
                for node in ast.parse(path.read_bytes()).body
                if isinstance(node,ast.FunctionDef) and node.name in functions}
    assert core(HERE/'ba_adapter.py')==core(base/'ba_adapter.py')
    write(post/'ALGORITHM_COMMITS.json',dict(parent=parent,change=current,
        selected_files=names,baseline=baseline,final_files={name:sha(HERE/name) for name in names},
        diff_sha256=sha(diff),repo_scope='isolated algorithm snapshot with host and credentials excluded',
        CleanStatic_and_similarity_functions_unchanged=True))
    print('B1C_ALGORITHM_GIT_DIFF',parent,current)


if __name__=='__main__':
    main()
