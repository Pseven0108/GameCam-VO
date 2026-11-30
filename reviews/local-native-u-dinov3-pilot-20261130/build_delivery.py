"""Seal complete derived evidence; exclude RGB, GT, base priors and weights."""
import csv
import hashlib
import importlib.metadata
import pathlib
import platform
import re
import shutil
import sys
import zipfile
from dinov3_utils import *

NAME='GAMECAM_LOCAL_NATIVE_U_DINOV3_PILOT_REVIEW_20261130.zip'
SOURCE_SUFFIX={'.py','.md','.yaml','.yml','.cu','.cpp','.h','.cuh','.sh','.toml','.ini','.cfg'}
TEXT_SUFFIX=SOURCE_SUFFIX|{'.json','.jsonl','.csv','.log','.txt'}
SECRET=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]


def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)


def main():
    assert read(ROOT/'results/scoring/COMPLETE.json')['scored']==36
    verify_lock(execution=True)
    assert (ROOT/'FINAL_REVIEW.md').exists()
    versions={}
    for name in ['torch','torchvision','numpy','scipy','opencv-python','matplotlib','requests']:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]=None
    write(ROOT/'results/WINDOWS_ENVIRONMENT.json',dict(python=sys.version,os=platform.platform(),packages=versions))
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=True)
    expanded=delivery/'expanded';expanded.mkdir(exist_ok=False)
    for p in ROOT.iterdir():
        if p.is_file() and p.suffix in {'.py','.json','.md'}:copy(p,expanded/p.name)
    for name in ['candidate','feature_cache','results','logs']:
        for p in sorted((ROOT/name).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:continue
            assert p.suffix.lower() not in {'.jpg','.jpeg','.pth','.pt','.safetensors','.so','.dll','.exe'}
            copy(p,expanded/p.relative_to(ROOT))
    for name,folder in [('DROID-W',path(SOURCE_WIN)),('DINOv3',ROOT/'upstream/dinov3')]:
        for p in sorted(folder.rglob('*')):
            if not p.is_file() or '.git' in p.parts or '__pycache__' in p.parts:continue
            if p.suffix.lower() in SOURCE_SUFFIX or p.name.lower().startswith(('license','copying')) or p.name in {'requirements.txt','CMakeLists.txt'}:
                copy(p,expanded/'source_reference'/name/p.relative_to(folder))
    for w in plan()['windows']:
        copy(path(w['data'])/'INPUT_MANIFEST.json',expanded/'source_reference/data_identity'/w['window']/'INPUT_MANIFEST.json')
        for kind in ['depth','features']:
            copy(path(w['cache'])/f'{kind}_RECEIPT_064.json',expanded/'source_reference/prior_cache_receipts'/w['window']/f'{kind}_RECEIPT_064.json')
    base=path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')
    for name in ['offline_eval.py','fullseq_common.py']:
        copy(base/name,expanded/'source_reference/frozen_metrics'/name)
    copy(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml'),expanded/'source_reference/frozen_r2.yaml')
    write(expanded/'source_reference/SOURCE_IDENTITIES.json',dict(dinov3=read(ROOT/'results/DINOV3_SOURCE.json'),
          DROID_W_exported_source_tree=str(path(SOURCE_WIN)),DROID_W_identity='Per-file INPUT_LOCK hashes; no inferred Git HEAD',
          native_extension=read(ROOT/'results/NATIVE_PREFLIGHT.json'),native_extension_rebuilt=False))
    (expanded/'REPRODUCE.md').write_text('''# 复核入口

本包是四个既有开发窗口、三种子、三组，共36条完整轨迹的已完成本地实验。先阅读FINAL_REVIEW.md、PROTOCOL.json和各锁文件；SHA256_MANIFEST.csv列出完整交付文件的身份。不能删除已开始标记、覆盖已有输出或把本包当作新实验授权。

candidate/outputs包含全部轨迹、关键帧U/深度/仿射状态和逐次BA日志；feature_cache保留全部256帧DINOv3派生特征，FP32、22×40×384，按原生路径恢复到384×45×80。第一帧smoke复用为缓存第一帧，缓存推理共256帧。三个研究组同批重跑，12组三个初始仿射参数相同。

原始RGB/GT、原始深度和FiT3D先验缓存、模型权重、环境二进制不分发；身份清单和缓存收据随包保存。原始Meta权重的公开再分发渠道和SHA在results/DINOV3_SOURCE.json；许可在source_reference/DINOv3/LICENSE.md。恢复资产或新复现应在新目录建立自己的协议与锁，不改写本批已封存输出，也不向远端服务器启动任务。

CPU指标在36条GPU轨迹全部完成后计算。results/scoring内含逐种子/逐环境CSV、RPE1/15/60、UBA诊断、门槛结果与冻结评分器交叉校验。翻译单位是VIPER游戏单位，不宣称米。本批不含像素级风险校准或反馈因果消融。

公开Git树展开报告、脚本、统计、日志和源代码参考。大型派生NPZ/NPY在完整Release ZIP中保留，EXPANDED_CONTENTS.json逐项列出Git树省略项及SHA，避免把Git文本视图误当作完整数值数据。CPU_PATH_RECOVERY.json记录首次评分导入路径问题的启动环境修复；锁定代码和GPU输出保持原样。
''',encoding='utf-8')
    rows=[]
    for p in sorted(expanded.rglob('*')):
        if not p.is_file():continue
        if p.suffix.lower() in TEXT_SUFFIX or not p.suffix:
            data=p.read_bytes()
            assert not any(pattern.search(data) for pattern in SECRET),'Credential pattern in '+str(p)
        rows.append(dict(path=p.relative_to(expanded).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    with (expanded/'SHA256_MANIFEST.csv').open('w',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for p in sorted(expanded.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in rows:
            assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    assert archive.stat().st_size<2*1024**3,'GitHub asset limit; preserve and report rather than changing the original package'
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),
                 crc_pass=True,manifest_files=len(rows),archive_entries=len(rows)+1,secret_pattern_matches=0,
                 raw_data_weights_env_binaries_excluded=True,remote_instance_connections=0)
    write(delivery/'PACKAGE_RECEIPT.json',receipt)
    (delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2),flush=True)


if __name__=='__main__':main()
