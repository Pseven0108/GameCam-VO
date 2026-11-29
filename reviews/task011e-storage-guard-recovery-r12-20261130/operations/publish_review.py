"""Publish complete bounded engineering review without exporting credentials."""
from pathlib import Path
import importlib.util,json,shutil
BASE=Path(__file__).resolve().parent
SOURCE=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129/publish_recovery_review.py'
spec=importlib.util.spec_from_file_location('verified_publication_transport',SOURCE)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
mod.BASE=BASE;mod.NAME='task011e-storage-guard-recovery-r12-20261130'
mod.ZIP='GAMECAM_TASK011E_STORAGE_GUARD_RECOVERY_R12_REVIEW.zip'
mod.BRANCH='codex/task011e-storage-guard-recovery-r12-20261130'
mod.PUB=BASE/'publication/repo';mod.DELIVERY=BASE/'deliveries'

def prepare():
 pub=mod.PUB;name=mod.NAME;archive=mod.ZIP
 if pub.exists():raise FileExistsError('Preserve publication workspace')
 pub.mkdir(parents=True);shutil.copytree(BASE/'review'/name,pub/'reviews'/name)
 (pub/'review-packages').mkdir()
 for filename in (archive,archive+'.sha256','PACKAGE_VERIFICATION.json'):shutil.copyfile(mod.DELIVERY/filename,pub/'review-packages'/filename)
 (pub/'.gitattributes').write_text('* -text\n',encoding='utf-8')
 (pub/'README.md').write_text('# GameCam-VO TASK011E R12 storage guard recovery\n\n'
  'RUNNING_NOT_FINAL. Reuse139 sealed outcomes:134 COMPLETE and5 INITIALIZATION_FAILED.\n'
  'Resume order140 in an isolated Attempt after the R11 snapshot space guard stopped.\n'
  'Fix a reproduced two-observation admission gap, retaining10GiB floor,512MiB reserve and bounded archive waits.\n'
  'One inactive old viewer recording was moved to a complete SHA-verified local copy.\n'
  '123/123 Linux CPU tests and12/12 receiver tests passed. No BA/CUDA/weights/data/protocol changes; no shutdown.\n\n'
  f'- [完整工程评审](reviews/{name}/FINAL_REVIEW.md)\n- [全部展开证据](reviews/{name}/)\n'
  f'- [完整原始Review ZIP](review-packages/{archive})\n- [ZIP SHA256](review-packages/{archive}.sha256)\n',encoding='utf-8')
 (pub/'REVIEW_INDEX.md').write_text(f'# 工程评审索引\n\n[Task011E R12空间保护修复与续跑](reviews/{name}/FINAL_REVIEW.md)。\n\nRUNNING_NOT_FINAL：134成功＋5初始化失败已复用，第140项独立运行中。\n',encoding='utf-8')
 (pub/'PROJECT_STATUS.md').write_text('# 当前工程状态\n\nTASK011E_R12_RUNNING_NOT_FINAL。空间保护I/O修复通过123项Linux测试并真实续跑第140项；完整285项尚未完成。服务器保持开机。\n',encoding='utf-8')
 mod.git('init','--initial-branch',mod.BRANCH);mod.git('config','core.autocrlf','false');mod.git('config','user.name','GameCam-VO Research')
 mod.git('config','user.email','codex@users.noreply.github.com');mod.git('add','--all')
 mod.git('commit','-m','TASK011E R12: repair compressed-write space admission, preserve139 outcomes and resume order140')
 result=dict(status='COMMITTED_NOT_PUSHED',commit=mod.git('rev-parse','HEAD'),tree=mod.git('rev-parse','HEAD^{tree}'),
  branch=mod.BRANCH,credential_exported=False,visibility_changed=False,default_branch_changed=False,study_status='RUNNING_NOT_FINAL')
 mod.atomic(mod.DELIVERY/'PUBLICATION_RECEIPT.json',result);return result

if __name__=='__main__':mod.prepare=prepare;mod.main()
