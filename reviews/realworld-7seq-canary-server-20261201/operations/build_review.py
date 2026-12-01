"""Package the final canary evidence without raw datasets, weights or tokens."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import tarfile
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from evaluate_canary import EXPECTED,write_csv,write_json

BASE=Path(__file__).resolve().parent
NAME='realworld-7seq-canary-server-20261201'
REVIEW=BASE/'review'/NAME
DELIVERY=BASE/'deliveries'
ZIP='GAMECAM_REALWORLD_7SEQ_3090_CANARY_REVIEW.zip'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()


def copy(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)


def fmt(value):
    return 'N/A' if value is None else f'{float(value):.5f}'


def main():
    complete=json.loads((BASE/'SERIAL_COMPLETE.json').read_text())
    if complete['status']!='ALL_14_COMPLETE_AND_INDEPENDENTLY_SCORED' or len(complete['completed'])!=14:raise RuntimeError('All 14 attempts must finish and score before final packaging')
    if REVIEW.exists():raise RuntimeError('Preserve existing review build')
    REVIEW.mkdir(parents=True);DELIVERY.mkdir(exist_ok=True)
    tasks=complete['completed'];rows=[];raw_index=[]
    for task in tasks:
        attempt=task['attempt_id'];source=BASE/'received'/attempt
        summary=json.loads((BASE/'evaluation'/attempt/'summary.json').read_text());rows.append(summary)
        receipt=json.loads((source/'LOCAL_RECEIPT.json').read_text())
        for entry in receipt['files']:
            raw_index.append({'attempt_id':attempt,**entry,'preserved_local_path':str(source/entry['relative_path'])})
        for p in (BASE/'evaluation'/attempt).iterdir():
            if p.suffix in ('.json','.csv'):copy(p,REVIEW/'evaluation'/attempt/p.name)
        for p in source.rglob('*'):
            # video.npz contains RGB; GT text is a dataset asset. Preserve locally.
            if not p.is_file() or p.suffix=='.npz' or p.name in ('gt_poses.txt',):continue
            if p.suffix.lower() not in ('.json','.yaml','.txt','.log','.jsonl','.png','.csv'):continue
            copy(p,REVIEW/'runs'/attempt/p.relative_to(source))
        copy(source/'LOCAL_RECEIPT.json',REVIEW/'runs'/attempt/'LOCAL_RECEIPT.json')
    write_csv(REVIEW/'ALL_14_RUNS.csv',rows)
    write_csv(REVIEW/'RAW_EVIDENCE_SHA256_INDEX.csv',raw_index)
    for name in ('SERVER_PREFLIGHT_ASSETS.json','FINAL_ASSET_INTEGRITY.json','SERIAL_PLAN.json','SERIAL_COMPLETE.json','MIGRATION_PREPARATION.json','CONTINUATION_EVENTS.jsonl','STORAGE_RECOVERY_REVIEW.json','STORAGE_CPU_RECOVERY_TEST.json','STORAGE_METADATA_CPU_TEST.json','REVIEWED_ATTEMPT_OVERRIDES.json','READONLY_CPU_RESOURCE_AUDIT.json','STORAGE_CPU_TEST_REPORT.txt'):
        copy(BASE/name,REVIEW/'evidence'/name)
    copy(BASE/'evaluation/CPU_SELFCHECK.json',REVIEW/'evidence/CPU_SELFCHECK.json')
    from audit_official_scores import main as audit_official_scores
    audit_official_scores()
    copy(BASE/'evaluation/OFFICIAL_SCORE_CROSSCHECK.json',REVIEW/'evidence/OFFICIAL_SCORE_CROSSCHECK.json')
    copy(BASE/'evaluation/OFFICIAL_SCORE_CROSSCHECK.csv',REVIEW/'evidence/OFFICIAL_SCORE_CROSSCHECK.csv')
    copy(BASE/'STORAGE_CPU_TEST_REPORT_LZMA.txt',REVIEW/'evidence/STORAGE_CPU_TEST_REPORT_LZMA.txt')
    copy(BASE/'STORAGE_LZMA_COMPATIBILITY.json',REVIEW/'evidence/STORAGE_LZMA_COMPATIBILITY.json')
    from audit_pose_conventions import main as audit_pose_conventions
    audit_pose_conventions()
    copy(BASE/'evaluation/POSE_CONVENTION_DIAGNOSTICS.json',REVIEW/'evidence/POSE_CONVENTION_DIAGNOSTICS.json')
    copy(BASE/'DOWNTOWN_ORIENTATION_READONLY_DIAGNOSTIC.json',REVIEW/'evidence/DOWNTOWN_ORIENTATION_READONLY_DIAGNOSTIC.json')
    project=BASE.parent.parent
    local=project/'experiments/REALWORLD_7SEQ_CANARY_20261201_R1/reports'
    for name in ('DATA_ADMISSION.csv','DATA_ADMISSION.json','EXECUTION_GATE_REPORT.md','EXECUTION_GATE_STATUS.json'):
        copy(local/name,REVIEW/'local_admission'/name)
    for p in BASE.glob('*.cleanup.json'):copy(p,REVIEW/'evidence/cleanup'/p.name)
    for p in BASE.glob('*.stage.json'):copy(p,REVIEW/'evidence/staging'/p.name)
    for p in BASE.glob('start_*.json'):copy(p,REVIEW/'evidence/launches'/p.name)
    for name in ('artifacts.py','control.py','continue_serial.py','evaluate_canary.py','audit_pose_conventions.py','audit_official_scores.py','write_research_findings.py','build_review.py','test_storage_io.py','verify_storage_recovery.py','verify_metadata_append.py','verify_lzma_storage.py'):
        copy(BASE/name,REVIEW/'operations'/name)
    for name in ('__init__.py','evaluation.py','geometry.py','sync.py'):
        copy(project/'gamecam_vo'/name,REVIEW/'gamecam_vo'/name)
    copy(BASE/'LOCAL_DATA_TRANSFER_MANIFEST.json',REVIEW/'operations/LOCAL_DATA_TRANSFER_MANIFEST.json')
    for p in (BASE/'runtime').glob('*.py'):copy(p,REVIEW/'runtime'/p.name)
    with tarfile.open(BASE/'runtime_transfer.tar.gz','r:gz') as archive:
        for member in archive:
            if not member.isfile() or not member.name.startswith('source/'):continue
            target=REVIEW/'upstream_snapshot'/member.name[len('source/'):]
            if not target.resolve().is_relative_to((REVIEW/'upstream_snapshot').resolve()):raise RuntimeError('Invalid source archive path')
            target.parent.mkdir(parents=True,exist_ok=True)
            with archive.extractfile(member) as source,target.open('xb') as dest:shutil.copyfileobj(source,dest)
    failure=BASE/'received/native_downtown1_b560_server_a01'
    if failure.is_dir():
        for p in failure.rglob('*'):
            if p.is_file():copy(p,REVIEW/'engineering_startup_failure'/p.relative_to(failure))
    failure=BASE/'received/native_downtown1_b560_server_a02'
    if failure.is_dir():
        for p in failure.rglob('*'):
            if p.is_file():copy(p,REVIEW/'engineering_storage_failure'/p.relative_to(failure))

    sequences=list(EXPECTED)
    paired=[]
    for seq in sequences:
        n=next(r for r in rows if r['sequence']==seq and r['group']=='native')
        g=next(r for r in rows if r['sequence']==seq and r['group']=='geometry')
        row={'sequence':seq,'native_attempt':n['attempt_id'],'geometry_attempt':g['attempt_id']}
        for key in ('se3_ate_rmse_m','sim3_ate_rmse_m','alignment_scale','raw_path_ratio','keyframes','runtime_s','gpu_peak_used_mib','output_pose_coverage','raw_rpe1_associated_gt_translation_rmse_m','raw_rpe15_associated_gt_translation_rmse_m','raw_rpe1_associated_gt_rotation_rmse_deg','raw_rpe15_associated_gt_rotation_rmse_deg'):
            row['native_'+key]=n[key];row['geometry_'+key]=g[key]
            if n[key] is not None and g[key] is not None:row['native_minus_geometry_'+key]=n[key]-g[key]
        paired.append(row)
    write_csv(REVIEW/'PAIRED_COMPARISON.csv',paired)
    from write_research_findings import write_findings
    write_findings(REVIEW,rows,paired)
    tm=np.array([[1.0157,0.1828,-0.2389],[0.0009,-0.8431,-0.6413],[-0.3009,0.6147,-0.8085]])
    write_json(REVIEW/'OFFICIAL_BONN_TRANSFORM_AUDIT.json',{
        'source':'upstream_snapshot/src/utils/datasets.py:correct_gt_pose_bonn/loadtum',
        'tm_3x3':tm.tolist(),'singular_values':np.linalg.svd(tm,compute_uv=False).tolist(),
        'determinant':float(np.linalg.det(tm)),
        'orthogonality_max_abs_error':float(np.max(np.abs(tm.T@tm-np.eye(3)))),
        'official_transform_retained_for_both_arms':True,
        'interpretation':'Tm contains an approximately 1.0593 similarity scale; Bonn scores use the official transformed GT convention, not an unconditional raw-mocap-meter equivalence.',
        'pose_ground_truth_used_in_optimization':False})

    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':170})
    fig,axes=plt.subplots(2,3,figsize=(15,8.5),layout='constrained')
    metrics=[('se3_ate_rmse_m','SE3 ATE (m)',False),('sim3_ate_rmse_m','Sim3 ATE (m)',False),('alignment_scale','Global fitted Sim3 scale',True),('raw_path_ratio','Raw path ratio on matched GT support',True),('raw_rpe1_associated_gt_translation_rmse_m','Native-scale RPE, matched lag 1 (m)',False),('raw_rpe15_associated_gt_translation_rmse_m','Native-scale RPE, matched lag 15 (m)',False)]
    x=np.arange(len(sequences))
    for ax,(key,title,log) in zip(axes.flat,metrics):
        for group,offset,color in (('native',-.2,'#0072B2'),('geometry',.2,'#D55E00')):
            values=[next(r[key] for r in rows if r['sequence']==s and r['group']==group) for s in sequences]
            ax.bar(x+offset,[np.nan if v is None else v for v in values],.38,label=group,color=color)
        if log:ax.set_yscale('log');ax.axhline(1,color='gray',lw=.8,ls='--')
        ax.set_title(title);ax.set_xticks(x,sequences,rotation=35,ha='right');ax.grid(axis='y',alpha=.2)
    axes[0,0].legend();fig.suptitle('Real-world seven-sequence canary: one seed, identical inputs / buffer')
    fig.savefig(REVIEW/'METRIC_COMPARISON.png');plt.close(fig)

    fig,axes=plt.subplots(7,2,figsize=(11,23),layout='constrained')
    for index,seq in enumerate(sequences):
        reference=None
        for group,color in (('native','#0072B2'),('geometry','#D55E00')):
            r=next(r for r in rows if r['sequence']==seq and r['group']==group);folder=BASE/'evaluation'/r['attempt_id']
            with np.load(folder/'scoring_poses.npz',allow_pickle=False) as arrays:
                gt=arrays['gt'][:,:3,3];pred=arrays['predicted_raw'][:,:3,3]
            details=json.loads((folder/'alignment_details.json').read_text())
            if reference is None:
                reference=gt
                for ax in axes[index]:ax.plot(gt[:,0],gt[:,1],color='.25',lw=1,label='GT')
            elif not np.array_equal(reference,gt):raise RuntimeError('Two arms use different GT support')
            for ax,kind in zip(axes[index],('SE3','Sim3')):
                if kind not in details['alignments']:continue
                a=details['alignments'][kind];xyz=a['scale']*(np.array(a['rotation'])@pred.T).T+np.array(a['translation'])
                ax.plot(xyz[:,0],xyz[:,1],color=color,lw=1,label=group)
        for ax,kind in zip(axes[index],('SE3','Sim3')):
            ax.set_title(seq+' / one global '+kind+' / XY projection');ax.set_aspect('equal',adjustable='datalim');ax.set_xlabel('x (m)');ax.set_ylabel('y (m)');ax.grid(alpha=.2)
        axes[index,0].legend(fontsize=8)
    fig.savefig(REVIEW/'TRAJECTORY_COMPARISON_XY.png');plt.close(fig)

    table='| Sequence | Native SE3 / Sim3 ATE | Geometry SE3 / Sim3 ATE | Native / geometry fitted scale |\n|---|---:|---:|---:|\n'
    for p in paired:
        table+=f"| {p['sequence']} | {fmt(p['native_se3_ate_rmse_m'])} / {fmt(p['native_sim3_ate_rmse_m'])} | {fmt(p['geometry_se3_ate_rmse_m'])} / {fmt(p['geometry_sim3_ate_rmse_m'])} | {fmt(p['native_alignment_scale'])} / {fmt(p['geometry_alignment_scale'])} |\n"
    native_shape_wins=sum(p.get('native_minus_geometry_sim3_ate_rmse_m',float('inf'))<0 for p in paired)
    native_se3_wins=sum(p.get('native_minus_geometry_se3_ate_rmse_m',float('inf'))<0 for p in paired)
    report=f'''# 真实世界 7 序列金丝雀：RTX 3090 双组对照

状态：ALL_14_COMPLETE_AND_INDEPENDENTLY_SCORED。日期：2026-12-01（Asia/Shanghai）。

7 条原生 DROID-W 与 7 条纯几何对照均已完成 Final BA、Filler 和完整轨迹导出。
除这 14 次成功运行外，另保留 1 次在最终保存前退出的 GPU 工程尝试，以及 1 次未进入 GPU 的解释器启动失败。没有将失败尝试伪装成完整结果。
原生组在 {native_shape_wins}/7 条序列上 Sim3 ATE 更低，在 {native_se3_wins}/7 条序列上 SE3 ATE 更低。
这是 seed=43 的小规模金丝雀，不能据此宣称跨域普遍改善或复现整篇论文。

{table}

## 执行合同

- 仅七条已授权本地数据，未下载新数据。原始归档、生产源码和权重不变。
- RTX 3090，buffer=560，seed=43，stride=1，严格串行。
- downtown 输入 480×360；TUM/Bonn 输入 512×384，均沿用序列原始相机配置和裁剪。
- mapping、GUI、droidvis、U 大图可视化关闭；保留原始 Final BA 与 Filler。
- 复用本地已核验 commit 43c1425b7ea02633f87d70ed0d5fdf420b89a59e 源码；在独立任务目录执行。
- 复用现有 PyTorch 2.1.0+cu118 环境和冻结 CUDA 扩展，未重新编译。此前本地 WSL 的 PyTorch/CUDA 不同，不能将两个硬件环境解释为数值等价证明。
- 原生 BA 的 droid.cpp/droid_kernels.cu 与已核验源码相符；本地新版 ATen 的 correlation/altcorr 兼容包装与旧服务器源码存在差异。本轮运行的是现有冻结服务器二进制，未将本地 CUDA 源码重新编译，也不声称该旧二进制由本轮所有源码逐一重建。两组使用同一份二进制及依赖。
- 采用已有单 tracking worker 兼容入口；相同协议用于两组。未启动 GUI、多进程可视化或在线 GT 反馈。
- 首个工程 Attempt 因虚拟环境 Python 符号链接被解析为基础解释器，在导入 NumPy 前退出、未占用 GPU；修复启动路径后以独立 Attempt 运行，失败现场保留。另有本地续跑控制器的 Windows stdout 编码修复，不改变远端模型进程。
- 第二个 Attempt 已完成 1427 帧 Tracking 与 Final BA，但任务包装器错误地按未压缩体积预留磁盘，保存 video.npz 前停止，Filler 未执行，未留下可恢复的位姿文件。该工程失败和显存记录单独保留，不计作科学成功。核验后仅修复独立 I/O 包装器，在新 a03 重跑；BA、buffer、seed 和模型配置未变。
- 修复后的输出先在 CPU RAM 生成标准无损压缩 NPZ，按实际压缩字节数验收，再检查每块写入和全数组 SHA 回读。原生室内关键帧评价追加 scale 元数据时只新增一个 ZIP member，已有 image/depth/pose 数组字节保持不变；这项元数据写入不影响跟踪或 BA。
- 后续室内数据会同时占用输入 staging 空间；因此任务 I/O 包装器另备标准 ZIP-LZMA NPZ 容量后备，仅当默认 Deflate 无法维持安全余量时才尝试。该后备经 10 项本地 CPU 测试及服务器现有 Python/NumPy 的读取、CRC、逐数组哈希和混合压缩 scale 追加验证。每次保存实际使用的 codec 与体积写入 storage 收据，所有算法输入与输出数组值不变。候选 I/O 文件仅在两个模型运行之间部署，没有改写活动模型进程。
- 原生组为 D=1/W=1/U=1。几何组通过独立运行包装器跳过 Metric3D/FiT3D 并关闭全部局部、全局及 Filler BA 的 enable_udba/enable_update_uncer。
- 几何组保留 uncertainty_params.activate=True 作为原生 Tensor/binding 分配管线，实际 U 更新与 UBA 均关闭。不能把它称为独立安装的原始 DROID-SLAM。

## 评价口径

- SE3 与 Sim3 分开；每条轨迹只拟合一个全局 Sim3。原始全帧轨迹在官方对齐前保存。
- RPE 使用原始未缩放估计位姿；报告 matched-GT sample lag 1/15，并额外报告固定输入 RGB lag 1/15 及有效配对数量。
- downtown GT 稀疏，分别只有 689/1427 和 682/1438 个 RGB 位姿可与 GT 直接配对。固定 RGB lag1 很少，不能将其当成充分稳定的统计量；关联样本 lag1 也不等于一个 RGB 帧间隔。
- downtown 官方评价程序读取发布的 xyzw 并只计算平移 ATE，没有建立旋转 RPE 所需的相机与 GT 传感器局部坐标一致性。原始 RPE 按发布姿态约定完整保留；若其值很大，不可直接归因为相机旋转跟踪失败。补充 POSE_CONVENTION_DIAGNOSTICS.json 报告对局部坐标共轭不变的相对转角幅度差，以及位置对齐后隐含局部基变换的变化。后者仅为坐标约定疑点诊断，没有反向拟合或应用外参；该转角幅度指标也不是完整旋转 RPE 的替代品。相同局部坐标疑点还会影响平移 RPE 的向量方向解释，SE3/Sim3 的位置 ATE 不依赖四元数分量。
- TUM/Bonn 使用官方 RGB/Depth/GT 关联与 60Hz 选择；Bonn 保留官方 T_ROS/Tm 相机变换与首帧归一化。独立重建与真实保存的 GT 逐项核对。
- Bonn 官方 Tm 的三个奇异值约为 1.05935、1.05929、1.05924，含近似相似尺度，首帧求逆会将该因素带入平移坐标约定。Bonn 表中 m 按官方变换后 GT 的约定报告，不与未经处理的原始 mocap 米制分数无条件等同。未擅自修正 Tm 或重定义两组 GT；详见 OFFICIAL_BONN_TRANSFORM_AUDIT.json。
- raw_path_ratio 只在同一 GT 配对时间支持上计算。纯几何的原生单目尺度自由度保留，原生尺度 RPE/SE3 并不消除这种自由度。
- raw_path_ratio 同时受逐帧位姿抖动与 GT 采样噪声影响，不能单独作为全局尺度准确性证明。它与拟合尺度不一致时，保留两项并结合轨迹形状和误差阅读，没有额外平滑或调参。
- 显存为 1Hz nvidia-smi 采样最大值，可能漏掉短暂尖峰；不能冒称逐 kernel 精确峰值。
- 首条原生运行的只读资源记录显示容器 CPU 配额为 20 核、进程可见 256 核并有 534 个线程。它可能影响端到端耗时，尚未通过 profiling 建立精确归因；本轮未据此调整 CPU 线程或数值配置。报告的耗时包括原生图像读取、跟踪、Final BA、无损输出校验和 Filler，不是单独的 GPU kernel 推理时间。
- 同时关掉 D/W/U 的比较不能单独证明 Metric3D 的因果作用；尺度拉偏的机制归因还需独立单因素实验，本轮没有启动。
- sitting_static 的真实运动极小，路径长度和全局拟合尺度可能受 GT 噪声影响；应结合绝对位移和 ATE 阅读，不能将该序列的路径比例单独解释为尺度准确性。

## 结果与保存

完整逐组指标见 ALL_14_RUNS.csv，逐序列配对见 PAIRED_COMPARISON.csv；真实室外、动态室内和近静态场景的逐条研究解释见 RESEARCH_FINDINGS.md。
官方 TUM/Bonn 的原生评价日志与独立 SE3/Sim3 结果分别保留。
完整原始 video.npz、包含 RGB 的大文件及原始 GT 留在本地证据目录；公开包提供逐文件 SHA-256、尺寸及接收验证收据。
只在回传验证成功、进程退出且无打开/映射引用后回收本轮远端临时 NPZ 与 staging 副本，历史结果和原始数据均未删除。
数据盘硬性保留 10 GiB，接收完整性、NPZ 无损压缩 round-trip 和 GT 重建核验均有独立证据。

本轮完成后停止，没有扩大数据集、修改算法或自动关闭这次实例。
'''
    (REVIEW/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    (REVIEW/'EVALUATION_PROTOCOL.md').write_text('本轮评价合同和局限见 FINAL_REVIEW.md 与 operations/evaluate_canary.py。\n两组共享同一输入关联、相机配置、buffer、seed 和评价函数；GT 只用于独立离线评价。\n',encoding='utf-8')
    (REVIEW/'DATA_AND_SOURCE_EXCLUSIONS.md').write_text('公开包不包含模型权重、原始 RGB、原始 GT、环境二进制、SSH/GitHub 凭据。完整原始证据在 RAW_EVIDENCE_SHA256_INDEX.csv 标明，仅保留在用户本地。\n',encoding='utf-8')
    # Scan all text payloads before constructing the ZIP. No unrestricted
    # process inventory or credential configuration is copied into this tree.
    import re
    patterns=[rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}',rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',rb'(?i)[?&](?:access_token|X-Amz-Signature|X-Goog-Signature|token)=[A-Za-z0-9_%-]{16,}']
    for p in REVIEW.rglob('*'):
        if p.is_file() and p.suffix!='.png' and any(re.search(q,p.read_bytes()) for q in patterns):raise RuntimeError('Public secret scan blocked '+p.name)
    manifest=[{'path':p.relative_to(REVIEW).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(REVIEW.rglob('*')) if p.is_file()]
    with (REVIEW/'SHA256_MANIFEST.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(manifest)
    package=DELIVERY/ZIP
    with zipfile.ZipFile(package,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for p in sorted(REVIEW.rglob('*')):
            if p.is_file():archive.write(p,p.relative_to(REVIEW).as_posix())
    with zipfile.ZipFile(package) as archive:
        if archive.testzip() is not None:raise RuntimeError('ZIP CRC failure')
        for row in manifest:
            data=archive.read(row['path'])
            if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:raise RuntimeError('ZIP internal SHA failure')
    meta={'status':'LOCAL_PACKAGE_PASS','bytes':package.stat().st_size,'sha256':sha(package),'internal_sha256':len(manifest),'crc_pass':True,'raw_data_excluded':True,'runs':14}
    write_json(DELIVERY/'PACKAGE_VERIFICATION.json',meta)
    (DELIVERY/(ZIP+'.sha256')).write_text(meta['sha256']+'  '+ZIP+'\n',encoding='utf-8')
    print(json.dumps(meta,indent=2))


if __name__=='__main__':main()
