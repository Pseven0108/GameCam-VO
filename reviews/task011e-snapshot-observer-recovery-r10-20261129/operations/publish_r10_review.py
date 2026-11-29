"""Publish the independent R10 review using the established scoped Git wrapper."""
import importlib.util,json,shutil
from pathlib import Path

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129'
spec=importlib.util.spec_from_file_location('sealed_r9_publication_transport',OLD/'publish_recovery_review.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
mod.BASE=BASE
mod.NAME='task011e-snapshot-observer-recovery-r10-20261129'
mod.ZIP='GAMECAM_TASK011E_SNAPSHOT_OBSERVER_RECOVERY_R10_REVIEW.zip'
mod.BRANCH='codex/task011e-snapshot-observer-recovery-r10-20261129'
mod.PUB=BASE/'publication/repo';mod.DELIVERY=BASE/'deliveries'

def prepare():
    pub=mod.PUB;name=mod.NAME;archive=mod.ZIP
    if pub.exists():raise FileExistsError('Never overwrite a review publication workspace')
    pub.mkdir(parents=True)
    shutil.copytree(BASE/'review'/name,pub/'reviews'/name)
    (pub/'review-packages').mkdir()
    for file in (archive,archive+'.sha256','PACKAGE_VERIFICATION.json'):
        shutil.copyfile(mod.DELIVERY/file,pub/'review-packages'/file)
    (pub/'.gitattributes').write_text('* -text\n',encoding='utf-8')
    text=('# GameCam-VO TASK011E R10 engineering recovery\n\n'
        'RUNNING_NOT_FINAL. Preserve and reuse all79 completed jobs. Resume frozen order80.\n'
        'R9 stopped on an observer-only A5 full-storage digest mismatch at48/64frames.\n'
        'R10 assembles archive-only shadow fields in immutable CPU buffers; the30 native BA inputs remain unchanged.\n'
        '107/107 Linux CPU tests,12/12 bounded GPU field-copy pairs and a real-state-derived compressed roundtrip passed.\n'
        'The underlying cause of the R9 auxiliary GPU scratch change is not established.\n'
        'No full285-run result or scientific improvement is claimed. Server stays on.\n\n'
        f'- [完整评审](reviews/{name}/FINAL_REVIEW.md)\n'
        f'- [展开证据](reviews/{name}/)\n'
        f'- [完整评审ZIP](review-packages/{archive})\n'
        f'- [ZIP SHA256](review-packages/{archive}.sha256)\n')
    (pub/'README.md').write_text(text,encoding='utf-8')
    (pub/'REVIEW_INDEX.md').write_text(f'# 工程评审索引\n\n[Task011E R10快照观测器恢复](reviews/{name}/FINAL_REVIEW.md)。\n\nRUNNING_NOT_FINAL；原79项未重算。\n',encoding='utf-8')
    (pub/'PROJECT_STATUS.md').write_text('# 当前工程状态\n\nTASK011E_R10_RUNNING_NOT_FINAL。独立观测器修复已通过准入并启动串行续跑。非285项最终结果。保持服务器开机。\n',encoding='utf-8')
    mod.git('init','--initial-branch',mod.BRANCH)
    mod.git('config','core.autocrlf','false')
    mod.git('config','user.name','GameCam-VO Research')
    mod.git('config','user.email','codex@users.noreply.github.com')
    mod.git('add','--all')
    mod.git('commit','-m','TASK011E R10: isolate archive-only observer buffers, preserve79 results and resume order80')
    receipt=dict(status='COMMITTED_NOT_PUSHED',commit=mod.git('rev-parse','HEAD'),tree=mod.git('rev-parse','HEAD^{tree}'),
        branch=mod.BRANCH,credential_exported=False,visibility_changed=False,default_branch_changed=False,
        study_status='RUNNING_NOT_FINAL')
    mod.atomic(mod.DELIVERY/'PUBLICATION_RECEIPT.json',receipt)
    return receipt

if __name__=='__main__':
    mod.prepare=prepare
    mod.main()
