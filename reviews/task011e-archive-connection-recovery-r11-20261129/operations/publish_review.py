"""Publish the full R11 engineering ZIP and expanded evidence, without credentials export."""
import importlib.util
import json
from pathlib import Path
import shutil

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129'
spec=importlib.util.spec_from_file_location('verified_publication_transport',OLD/'publish_recovery_review.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
mod.BASE=BASE
mod.NAME='task011e-archive-connection-recovery-r11-20261129'
mod.ZIP='GAMECAM_TASK011E_ARCHIVE_CONNECTION_RECOVERY_R11_REVIEW.zip'
mod.BRANCH='codex/task011e-archive-connection-recovery-r11-20261129'
mod.PUB=BASE/'publication/repo';mod.DELIVERY=BASE/'deliveries'

def prepare():
    pub=mod.PUB;name=mod.NAME;archive=mod.ZIP
    if pub.exists():raise FileExistsError('Preserve publication workspace')
    pub.mkdir(parents=True)
    shutil.copytree(BASE/'review'/name,pub/'reviews'/name)
    (pub/'review-packages').mkdir()
    for filename in (archive,archive+'.sha256','PACKAGE_VERIFICATION.json'):
        shutil.copyfile(mod.DELIVERY/filename,pub/'review-packages'/filename)
    (pub/'.gitattributes').write_text('* -text\n',encoding='utf-8')
    text=('# GameCam-VO TASK011E R11 archive connection recovery\n\n'
          'RUNNING_NOT_FINAL. Reuse all99 sealed scientific outcomes:94 COMPLETE,5 INITIALIZATION_FAILED.\n'
          'Resume frozen order100 in an independent Attempt after R10 stopped on an archive receiver SSH disconnect.\n'
          'Bounded inspection reconnects retain strict host pinning and integrity guards.\n'
          'Old transfer-reader identity was verified before stopping only that stale read-only helper.\n'
          '115/115 Linux CPU tests and12/12 targeted reconnect tests passed; original BA, CUDA, weights, inputs and protocol unchanged.\n'
          'No completed or algorithm-failed job was recomputed. No shutdown.\n\n'
          f'- [完整工程评审](reviews/{name}/FINAL_REVIEW.md)\n'
          f'- [全部展开证据](reviews/{name}/)\n'
          f'- [完整原始Review ZIP](review-packages/{archive})\n'
          f'- [ZIP SHA256](review-packages/{archive}.sha256)\n')
    (pub/'README.md').write_text(text,encoding='utf-8')
    (pub/'REVIEW_INDEX.md').write_text(f'# 工程评审索引\n\n[Task011E R11归档断线恢复](reviews/{name}/FINAL_REVIEW.md)。\n\nRUNNING_NOT_FINAL；94项成功＋5项真实初始化失败保留。\n',encoding='utf-8')
    (pub/'PROJECT_STATUS.md').write_text('# 当前工程状态\n\nTASK011E_R11_RUNNING_NOT_FINAL。归档断线修复已通过CPU准入并实际续跑第100项；完整285项未完成。服务器保持开机。\n',encoding='utf-8')
    mod.git('init','--initial-branch',mod.BRANCH)
    mod.git('config','core.autocrlf','false');mod.git('config','user.name','GameCam-VO Research')
    mod.git('config','user.email','codex@users.noreply.github.com');mod.git('add','--all')
    mod.git('commit','-m','TASK011E R11: repair archive reconnect, preserve99 outcomes and resume order100')
    receipt=dict(status='COMMITTED_NOT_PUSHED',commit=mod.git('rev-parse','HEAD'),tree=mod.git('rev-parse','HEAD^{tree}'),
        branch=mod.BRANCH,credential_exported=False,visibility_changed=False,default_branch_changed=False,study_status='RUNNING_NOT_FINAL')
    mod.atomic(mod.DELIVERY/'PUBLICATION_RECEIPT.json',receipt);return receipt

if __name__=='__main__':
    mod.prepare=prepare;mod.main()
