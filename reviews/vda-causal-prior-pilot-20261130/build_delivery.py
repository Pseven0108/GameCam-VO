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

NAME='GAMECAM_VDA_CAUSAL_PRIOR_PILOT_REVIEW_20261130.zip'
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
        retained.append(dict(path=str(file),bytes=file.stat().st_size,sha256=sha(file),reason='Dense VDA model prediction retained locally;full identity/causal/resource receipt provided.'))
    for file in (ROOT/'cache').rglob('RECEIPT.json'):copy(file,expanded/file.relative_to(ROOT))
    old=ROOT.parent/'GameCam-VO-VDA-CAUSAL-PILOT-20261130'
    for file in sorted(old.rglob('*')):
        if not file.is_file() or '__pycache__' in file.parts:continue
        if file.suffix in {'.py','.json','.log','.yaml','.jsonl','.npz'} and 'toolchain' not in file.parts:
            copy(file,expanded/'historical_failed_attempt'/file.relative_to(old))
    write(expanded/'LOCAL_DENSE_EVIDENCE_MANIFEST.json',dict(files=retained,
       note='All listed originals remain local and are not in the review ZIP. Original RGB,GT camera files,checkpoints,raw FiT3D/Metric3D caches,environments and native binaries are excluded.'))
    for label in ['vda','native']:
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
    (expanded/'REPRODUCE.md').write_text('''# 复核说明

先读FINAL_REVIEW.md、PROTOCOL.json、REVISION_NOTE.json。完整原始ZIP保留本轮代码、三种评分口径、逐BA日志、全部在线位姿前缀、在线已输出轨迹、离线完整64帧轨迹、BASE前端参考地图和原失败记录。

VDA和其他原始稠密预测、各方法完整地图/U状态保留在本地，LOCAL_DENSE_EVIDENCE_MANIFEST.json给出路径、字节与哈希。VDA两组frontend与所有final地图另提供pose-only派生文件。原始RGB、GT相机文件、模型权重、环境和CUDA二进制不分发。

score_cpu.py的完整重算需要INPUT_LOCK指定资产及既有GT，GT只能由独立CPU评分读取。所有方法的共同时间戳集合与实际配对间隔已导出；在线主表必须取CAUSAL_EMITTED_COMMON_KF，不能用OFFLINE_FINAL64替代。

官方推理源码和实际适配器随source_reference提供。VDA_STREAM逐窗口重置并输入全部过去图像；VDA_SINGLE每帧重置，使用相同权重和FP16预处理。缓存辅助速度不是端到端实时速度。

不要删除原one-shot标记或覆盖已有结果。任何复现使用新目录、重定位只读资产并建立新锁；不操作远程正式实验。
''',encoding='utf-8')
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
