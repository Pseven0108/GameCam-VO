"""Seal readable sources,scalar results and complete trajectory evidence."""
import csv
import hashlib
import json
import pathlib
import re
import shutil
import zipfile
import numpy as np
from common import ROOT,plan,read,write,sha,verify_lock,save_table

NAME='GAMECAM_MOGE2_PRIOR_PILOT_REVIEW_20261130.zip'
SECRETS=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
 re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
 re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]


def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)


def main():
    assert read(ROOT/'results/SCORING_COMPLETE.json')['status']=='COMPLETE'
    assert read(ROOT/'results/PRIOR_AUDIT_COMPLETE.json')['status']=='PASS'
    verify_lock()
    for row in read(ROOT/'EXECUTION_CODE_LOCK.json')['files']:
        if sha(ROOT/row['path'])!=row['sha256']:raise RuntimeError('Execution source drift')
    p=plan();delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=True)
    expanded=delivery/'expanded';expanded.mkdir(exist_ok=False)
    for file in sorted(ROOT.iterdir()):
        if file.is_file() and file.suffix in {'.py','.json','.md'}:copy(file,expanded/file.name)
    for folder in ['results','logs']:
        for file in sorted((ROOT/folder).rglob('*')):
            if file.is_file() and file.suffix in {'.csv','.json','.log','.jsonl','.md'}:copy(file,expanded/file.relative_to(ROOT))
    retained=[]
    for run in sorted((ROOT/'outputs').iterdir()):
        if not run.is_dir():continue
        for file in sorted(run.rglob('*')):
            if not file.is_file() or file.suffix not in {'.json','.jsonl','.npz','.yaml'}:continue
            relative=file.relative_to(ROOT)
            dense=file.name=='keyframe_state.npz' or (file.name=='frontend_state.npz' and '__BASE_' not in run.name)
            if dense:
                retained.append(dict(path=str(file),bytes=file.stat().st_size,sha256=sha(file),reason='Original dense map/U state retained locally;pose-only derivative provided.'))
                with np.load(file,allow_pickle=False) as data:
                    target=expanded/relative.with_name(file.stem+'_poses_only.npz');target.parent.mkdir(parents=True,exist_ok=True)
                    np.savez_compressed(target,timestamps=data['timestamps'],poses_w2c=data['poses_w2c'])
            else:copy(file,expanded/relative)
    for file in (ROOT/'cache').rglob('*.npz'):
        retained.append(dict(path=str(file),bytes=file.stat().st_size,sha256=sha(file),reason='Dense MoGe/control prediction retained locally;full identity/causal/resource receipt provided.'))
    for file in (ROOT/'cache').rglob('*RECEIPT.json'):copy(file,expanded/file.relative_to(ROOT))
    write(expanded/'LOCAL_DENSE_EVIDENCE_MANIFEST.json',dict(files=retained,
       note='All listed originals remain local and are not in the review ZIP. Original RGB,GT camera files,checkpoints,raw FiT3D/Metric3D caches,environments and native binaries are excluded.'))
    for label in ['moge','utils3d','native','native_day']:
        folder=pathlib.Path(p['sources'][label])
        for file in sorted(folder.rglob('*')):
            if not file.is_file() or '.git' in file.parts or '__pycache__' in file.parts:continue
            if file.suffix in {'.py','.md','.cu','.cpp','.h','.cuh','.yaml','.yml','.toml'} or file.name.lower().startswith(('license','copying')):
                copy(file,expanded/'source_reference'/label/file.relative_to(folder))
    for label in ['evaluation','pose_math','runner_reference','inference_reference','native_config']:
        file=pathlib.Path(p['sources'][label]);copy(file,expanded/'source_reference'/label/file.name)
    for w in p['windows']:
        copy(pathlib.Path(w['data'])/'INPUT_MANIFEST.json',expanded/'source_reference/data_identity'/w['window']/'INPUT_MANIFEST.json')
        copy(w['runtime'],expanded/'source_reference/runtime'/w['environment']/'runtime_local.py')
    (expanded/'REPRODUCE.md').write_text('# 复核说明\n\n先读 FINAL_REVIEW.md 和 PROTOCOL.json。BASE 是完整原生 Metric3D；BASE_COMMON 与 MOGE_COMMON 使用逐像素完全相同的共同有效区域。MoGe 的 mask 只是有效几何掩码。\n\n原始未掩码深度、官方掩码深度、掩码和派生输入，以及完整地图/U 状态保留本地，身份见 LOCAL_DENSE_EVIDENCE_MANIFEST.json。原始 ZIP 包含所有轨迹、在线前缀、BASE 前端地图、其他地图的位姿派生文件、代码、逐 BA 日志、评分与审计。Git 树展开文本；二进制证据包含在 ZIP。\n\n原始 RGB、GT 相机文件、模型权重、环境与 CUDA 二进制不分发。原件不覆写。复算需要 INPUT_LOCK 中的只读资产与单独 CPU GT 评分。复现必须新目录和新锁，不能删除 one-shot 标记重跑。\n\nCAUSAL_EMITTED_COMMON_KF 是在线主指标；OFFLINE_FINAL64 包含 Final BA/Filler，必须单独解释。深度预测与跟踪分开运行，缓存辅助耗时不是端到端实时速度。仅本地单种子开发实验。\n',encoding='utf-8')
    rows=[]
    for file in sorted(expanded.rglob('*')):
        if not file.is_file():continue
        if file.suffix.lower() in {'.jpg','.png','.jpeg','.pth','.pt','.safetensors','.so','.exe','.dll'}:raise RuntimeError('Excluded asset in review')
        data=file.read_bytes()
        if file.suffix!='.npz' and any(pattern.search(data) for pattern in SECRETS):raise RuntimeError('Credential pattern block')
        rows.append(dict(path=file.relative_to(expanded).as_posix(),bytes=len(data),sha256=sha(file)))
    save_table(expanded/'SHA256_MANIFEST.csv',rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as package:
        for file in sorted(expanded.rglob('*')):
            if file.is_file():package.write(file,file.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as package:
        if package.testzip() is not None:raise RuntimeError('CRC failure')
        for row in rows:
            if hashlib.sha256(package.read(row['path'])).hexdigest()!=row['sha256']:raise RuntimeError('Archive SHA mismatch')
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),manifest_files=len(rows),
       archive_entries=len(rows)+1,crc_pass=True,local_dense_files_retained=len(retained),secret_matches=0,
       raw_data_weights_env_binaries_excluded=True,scientific_remote_runs=0)
    write(delivery/'PACKAGE_RECEIPT.json',receipt);(delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
