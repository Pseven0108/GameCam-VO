"""Package the complete bounded review; preserve large raw evidence locally."""
import csv,hashlib,json,re,shutil,zipfile
from pathlib import Path
from input_adapter import HERE,OLD,NATIVE,sha
from evaluate_canary import write_json,write_csv

NAME='clean-latest-realworld-e1-20261201'
ZIP='GAMECAM_CLEAN_LATEST_REALWORLD_E1_REVIEW.zip'
REVIEW=HERE/'review'/NAME

def copy(src,dst):dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)

def main():
 complete=json.loads((HERE/'analysis/ANALYSIS_COMPLETE.json').read_text())
 if complete['status']!='ALL_ANALYSIS_COMPLETE':raise RuntimeError('No completed analysis')
 if json.loads((HERE/'FINAL_ASSET_INTEGRITY.json').read_text())['status']!='PROTECTED_IDENTITIES_PASS':raise RuntimeError('Frozen asset gate')
 if REVIEW.exists():raise RuntimeError('Review build exists; preserve it')
 REVIEW.mkdir(parents=True)
 for p in (HERE/'analysis').iterdir():
  if p.is_file():copy(p,REVIEW/p.name)
 for folder in ('part1','part2_scale','part2_scores','tests'):
  for p in (HERE/folder).rglob('*'):
   if p.is_file() and '__pycache__' not in p.parts:copy(p,REVIEW/folder/p.relative_to(HERE/folder))
 for p in HERE.glob('*.py'):copy(p,REVIEW/'operations'/p.name)
 for p in (HERE/'runtime').glob('*.py'):copy(p,REVIEW/'runtime'/p.name)
 for name in ('E1_SERIAL_COMPLETE.json','SCALE_DIAGNOSTICS_COMPLETE.json','INPUT_ADAPTER_VERIFICATION.json','PART2_SCALE_PREREGISTRATION.json','MIGRATION_PREPARATION.json','SERVER_READONLY_PREFLIGHT.json','RUNTIME_LINKS.json','update_runtime_runtime.json','RUNTIME_LAUNCH_IDENTITY_AUDIT.json','CONFIG_EQUIVALENCE_AUDIT.json','SOURCE_SCORE_V2_PROTECTION.json','FINAL_ASSET_INTEGRITY.json','SERIAL_EVENTS.jsonl','UNIDEPTH_INFERENCE.log'):
  copy(HERE/name,REVIEW/'evidence'/name)
 for pattern in ('start_*.json','*.cleanup.json','*.stage.json'):
  for p in HERE.glob(pattern):copy(p,REVIEW/'evidence'/p.name)
 for p in (HERE/'unidepth').glob('INFERENCE_SESSION_*.json'):copy(p,REVIEW/'unidepth'/p.name)
 raw=[]
 for seq in NATIVE:
  attempt=f'e1_{seq}_b560_s43_a01';received=HERE/'received'/attempt
  receipt=json.loads((received/'LOCAL_RECEIPT.json').read_text())
  for row in receipt['files']:raw.append(dict(attempt=attempt,**row,preserved_local_path=str(received/row['relative_path'])))
  for p in received.rglob('*'):
   if not p.is_file():continue
   if p.suffix=='.npz':
    # These are compact trajectories without image/depth/GT payloads.
    if p.name!='causal_emissions.npz':continue
   if p.name=='gt_poses.txt':continue
   if p.suffix not in ('.npz','.json','.jsonl','.log','.txt','.csv','.yaml','.png'):continue
   copy(p,REVIEW/'runs'/attempt/p.relative_to(received))
  for p in (HERE/'evaluation'/attempt).iterdir():
   if p.suffix in ('.csv','.json'):copy(p,REVIEW/'evaluation'/attempt/p.name)
  for prefix in ('native','geometry'):
   d=(OLD/'evaluation'/NATIVE[seq]) if prefix=='native' else next(d for d in (OLD/'evaluation').glob('geometry_'+seq+'_*') if (d/'summary.json').exists())
   for p in d.iterdir():
    if p.suffix in ('.json','.csv'):copy(p,REVIEW/'historical_comparison'/d.name/p.name)
 for seq in NATIVE:
  for p in (HERE/'unidepth'/seq).glob('*.npz'):raw.append(dict(attempt='INDEPENDENT_UNIDEPTH_'+seq,relative_path=p.name,bytes=p.stat().st_size,sha256=sha(p),preserved_local_path=str(p)))
 write_csv(REVIEW/'RAW_EVIDENCE_SHA256_INDEX.csv',raw)
 source=OLD/'review/realworld-7seq-canary-server-20261201/upstream_snapshot'
 for name in ('src/frontend.py','src/tracker.py','src/slam.py','src/depth_video.py','src/factor_graph.py','src/backend.py','src/motion_filter.py','src/trajectory_filler.py','src/utils/datasets.py','src/lib/droid.cpp','src/lib/droid_kernels.cu','LICENSE','README.md'):
  copy(source/name,REVIEW/'frozen_upstream'/name)
 for p in (source/'configs').rglob('*.yaml'):copy(p,REVIEW/'frozen_upstream/configs'/p.relative_to(source/'configs'))
 for name in ('evaluation.py','geometry.py','sync.py','__init__.py'):copy(HERE.parent.parent/'gamecam_vo'/name,REVIEW/'gamecam_vo'/name)
 copy(Path(r'D:\aaa\GameCam-VO-FIXED-SHAPE-SCALE-20261129\scale_math.py'),REVIEW/'frozen_scale_math.py')
 copy(Path(r'D:\aaa\GameCam-VO-CAUSAL-FIXED-SCALE-20261130\PROTOCOL.json'),REVIEW/'FROZEN_SCALE_PROTOCOL.json')
 frozen=Path(r'D:\aaa\GameCam-VO-CAUSAL-D0-PROBE-20261201-RECOVERY-003\analysis_cpu')
 for name in ('replay_scale_outputs.py','score_scale_outputs.py'):copy(frozen/name,REVIEW/'part1/frozen_original'/name)
 (REVIEW/'REPRODUCIBILITY.md').write_text('本包提供完整任务代码、冻结相关上游源码、配置、日志、逐事件尺度观测、紧凑轨迹、独立评分、图表与SHA证据。\n完整RGB/GT、权重、原始关键帧深度与大张量保留本地，见RAW_EVIDENCE_SHA256_INDEX.csv，不公开上传。\n先在原任务目录运行verify_cpu.py；真实结果使用run_serial.py（仅获批四次，不自动重跑），run_scale_diagnostics.py等待缓存并先封存后评分。report_results.py要求全部终态通过。\n运行与重现依赖被冻结的原生Linux CUDA扩展，本轮没有重编译或证明跨构建数值等价。\n',encoding='utf-8')
 (REVIEW/'NATIVE_CAUSAL_UNAVAILABLE.md').write_text('历史Native未捕获前端逐事件状态及首次输出时间，因此本阶段Native在线因果尺度为N/A。最终地图只用于OFFLINE_GLOBAL_SCALE。\n',encoding='utf-8')
 patterns=[rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}',rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',rb'(?i)[?&](?:access_token|X-Amz-Signature|X-Goog-Signature|token)=[A-Za-z0-9_%-]{16,}']
 for p in REVIEW.rglob('*'):
  if p.is_file() and p.suffix not in ('.png','.jpg','.npz') and any(re.search(q,p.read_bytes()) for q in patterns):raise RuntimeError('Public secret scan blocked '+p.name)
 manifest=[dict(path=p.relative_to(REVIEW).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(REVIEW.rglob('*')) if p.is_file()]
 with (REVIEW/'SHA256_MANIFEST.csv').open('w',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(manifest)
 delivery=HERE/'deliveries';delivery.mkdir(exist_ok=True);target=delivery/ZIP
 with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
  for p in sorted(REVIEW.rglob('*')):
   if p.is_file():archive.write(p,p.relative_to(REVIEW).as_posix())
 with zipfile.ZipFile(target) as archive:
  if archive.testzip() is not None:raise RuntimeError('Review CRC failure')
  for row in manifest:
   data=archive.read(row['path'])
   if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:raise RuntimeError('Review internal SHA failure')
 meta=dict(status='LOCAL_PACKAGE_PASS',bytes=target.stat().st_size,sha256=sha(target),internal_sha256=len(manifest),crc_pass=True,new_runs=4,shutdown=False)
 write_json(delivery/'PACKAGE_VERIFICATION.json',meta)
 (delivery/(ZIP+'.sha256')).write_text(meta['sha256']+'  '+ZIP+'\n')
 print(json.dumps(meta,indent=2))

if __name__=='__main__':main()
