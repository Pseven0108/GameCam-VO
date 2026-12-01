"""Publish this bounded completed review using existing scoped credentials."""
import importlib.util,json,re,shutil
from pathlib import Path
from input_adapter import HERE

BASE=HERE
NAME='clean-latest-realworld-e1-20261201'
ZIP='GAMECAM_CLEAN_LATEST_REALWORLD_E1_REVIEW.zip'
BRANCH='codex/clean-latest-realworld-e1-20261201'
REPO='Pseven0108/GameCam-VO'
PUB=BASE/'publication/repo'
DELIVERY=BASE/'deliveries'
path=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129/publish_recovery_review.py'
s=importlib.util.spec_from_file_location('scoped_review_publisher',path);mod=importlib.util.module_from_spec(s);s.loader.exec_module(mod)
for k in ('BASE','NAME','ZIP','BRANCH','REPO','PUB','DELIVERY'):setattr(mod,k,globals()[k])

def prepare():
 if json.loads((BASE/'analysis/ANALYSIS_COMPLETE.json').read_text())['status']!='ALL_ANALYSIS_COMPLETE':raise RuntimeError('Completed analysis required')
 if json.loads((DELIVERY/'PACKAGE_VERIFICATION.json').read_text())['status']!='LOCAL_PACKAGE_PASS':raise RuntimeError('Verified package required')
 if PUB.exists():raise RuntimeError('Preserve publication worktree')
 PUB.mkdir(parents=True)
 shutil.copytree(BASE/'review'/NAME,PUB/'reviews'/NAME)
 (PUB/'review-packages').mkdir()
 for name in (ZIP,ZIP+'.sha256','PACKAGE_VERIFICATION.json'):shutil.copyfile(DELIVERY/name,PUB/'review-packages'/name)
 (PUB/'.gitattributes').write_text('* -text\n')
 (PUB/'README.md').write_text('# GameCam-VO: clean-latest and four-sequence E1 review\n\nCPU replay of four VIPER D0/D1 development windows; four new serial frontend-only E1 D0/W1/U1 real-world runs. Native and geometry results are reused. External UniDepth scale is diagnostic only and never fed into BA.\n\n'+f'- [完整评审](reviews/{NAME}/FINAL_REVIEW.md)\n- [全部展开文件](reviews/{NAME}/)\n- [完整评审ZIP](review-packages/{ZIP})\n- [SHA-256](review-packages/{ZIP}.sha256)\n\nNative causal output is unavailable because historical online states were not captured. Large raw data, GT, weights, environment binaries and credentials are excluded. This auxiliary real-world scope does not replace the VIPER mainline. Server remains online.\n',encoding='utf-8')
 (PUB/'REVIEW_INDEX.md').write_text(f'# Review index\n\n[Clean-latest CPU replay and four-sequence E1 diagnostic](reviews/{NAME}/FINAL_REVIEW.md).\n',encoding='utf-8')
 (PUB/'PROJECT_STATUS.md').write_text('# Review status\n\nCLEAN_LATEST_REALWORLD_E1_COMPLETE. Four approved new E1 runs, all scored. No further sequences, seeds, BA integration or shutdown follows. VIPER remains the main research dataset.\n')
 patterns=[rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}',rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',rb'(?i)[?&](?:access_token|X-Amz-Signature|X-Goog-Signature|token)=[A-Za-z0-9_%-]{16,}']
 n=0
 for p in PUB.rglob('*'):
  if p.is_file() and p.suffix not in ('.zip','.png','.jpg','.npz'):
   if any(re.search(q,p.read_bytes()) for q in patterns):raise RuntimeError('Public secret scan failed '+p.name)
   n+=1
 mod.git('init','--initial-branch',BRANCH);mod.git('config','core.autocrlf','false');mod.git('config','user.name','GameCam-VO Research');mod.git('config','user.email','codex@users.noreply.github.com')
 mod.git('add','--all');mod.git('commit','-m','Publish clean-latest causal replay and four-sequence frontend E1 diagnostic')
 receipt=dict(status='COMMITTED_NOT_PUSHED',commit=mod.git('rev-parse','HEAD'),tree=mod.git('rev-parse','HEAD^{tree}'),branch=BRANCH,secret_scan_files=n,secret_matches=0,credential_exported=False,visibility_changed=False,default_branch_changed=False,new_runs=4)
 mod.atomic(DELIVERY/'PUBLICATION_RECEIPT.json',receipt);return receipt

mod.prepare=prepare
if __name__=='__main__':
 rp=DELIVERY/'PUBLICATION_RECEIPT.json';r=json.loads(rp.read_text()) if rp.exists() else prepare()
 settings=mod.api('GET')
 if settings['id']!=1450634998 or settings['private']:raise RuntimeError('Expected original public repository')
 r.setdefault('original_default_branch',settings['default_branch']);mod.atomic(rp,r)
 if r['status']=='COMMITTED_NOT_PUSHED':
  pushed=mod.push(r);mod.atomic(DELIVERY/'SERVER_PUSH_RECEIPT.json',pushed);r['status']='PUSHED';mod.atomic(rp,r)
 print(json.dumps(r,indent=2))
