"""Seal local evidence; package only this run, without raw RGB or model weights."""
from pathlib import Path
import csv
import difflib
import hashlib
import json
import re
import shutil
import zipfile
ROOT=Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
BASE=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/candidate'

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for x in iter(lambda:f.read(8*1024**2),b''):h.update(x)
    return h.hexdigest()
def write(p,value):p.open('x',encoding='utf-8').write(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def main():
    r=json.loads((TASK/'evaluation/RESULTS.json').read_text());scores=r['new_result']
    before=json.loads((TASK/'reports/PROTECTION_BEFORE.json').read_text())['files'];checks=[]
    for e in before:
        p=Path(e['path']);ok=p.exists() and p.stat().st_size==e['bytes'] and sha(p)==e['sha256']
        checks.append(dict(path=e['path'],bytes=e['bytes'],sha256=e['sha256'],passed=ok))
    if not all(e['passed'] for e in checks):raise RuntimeError('Historical asset changed')
    write(TASK/'reports/PROTECTION_AFTER.json',dict(total=len(checks),passed=len(checks),all_unchanged=True,files=checks))
    references=TASK/'reference_controls';references.mkdir()
    for name in ['ALL_ARM_METRICS.csv','PAIRED_COMPARISONS.csv','KEYFRAME_IDS.json']:
        shutil.copyfile(BASE/'evaluation_v2'/name,references/name)
    for name in ['FINAL_REVIEW.md','JDSA_IMPLEMENTATION_SPEC.md','GEOMETRY_NUMERICAL_TEST.json','SOURCE_REVISIONS.json']:
        shutil.copyfile(BASE/'reports'/name,references/name)
    for arm,attempt in r['controls_reused'].items():
        dest=references/arm;dest.mkdir()
        for name in ['trajectory.npz','COMPLETE.json','ATTEMPT.json','native_config.yaml','BA_CALLS.jsonl']:
            shutil.copyfile(BASE/'outputs'/attempt/name,dest/name)
    chunks=[]
    for sub,name in [('src','jdsa_math.py'),('src','jdsa_controller.py'),('src','module_controller.py'),('scripts','run_arm.py'),('scripts','runtime_local.py'),('scripts','run_wsl.py')]:
        old=(BASE/sub/name).read_text().splitlines(keepends=True);new=(TASK/sub/name).read_text().splitlines(keepends=True)
        chunks.extend(difflib.unified_diff(old,new,fromfile='sealed/'+sub+'/'+name,tofile='candidate/'+sub+'/'+name))
    (TASK/'reports/CANDIDATE_SOURCE_DIFF.patch').open('x').write(''.join(chunks))
    tests=json.loads((TASK/'reports/CPU_TEST_RESULTS.json').read_text())
    names={'BASE':'原版 DROID-W','A5':'A5','SPLAT_JDSA':'原版＋联合尺度/偏移','A5_SPLAT_JDSA':'A5＋联合尺度/偏移',
           'HI_GRID_JDSA':'原版＋网格尺度','A5_HI_GRID_JDSA':'A5＋网格尺度','A5_HI_GRID_SHIFT_JDSA':'A5＋网格尺度＋整帧偏移（本次新增）'}
    with (TASK/'evaluation/ALL_COMPARISON_METRICS.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    table='| 候选 | Sim3 ATE↓ | SE3 ATE↓ | 原始路径/GT（理想1） |\n| --- | ---: | ---: | ---: |\n'
    for row in rows:table+=f"| {names[row['arm']]} | {float(row['ate_sim3_rmse']):.6f} | {float(row['ate_se3_rmse']):.6f} | {float(row['raw_path_ratio']):.6f} |\n"
    report=f'''# A5＋网格尺度＋整帧偏移：本地开发评审

完成日期：2026-11-29，Asia/Shanghai。

**工程执行通过；本轮结果不支持替代 A5＋网格尺度。** 加入偏移后，Sim3 ATE降低25.06%，但SE3 ATE增加223.32%，原始路径总长度为GT的86.10%，出现明显收缩。没有用这个结果继续调参、重跑或扩大数据范围。

## 实际执行与共同协议

本次只新增一次完整Tracker运行：`A5_HI_GRID_SHIFT_JDSA_001`，退出码0，64/64帧导出。六组历史对照的原始成绩直接复用，未重新推理、未覆盖或修改。数据为VIPER Train Day004 RGB1658–1721，Camera ID=RGB ID−1；640×360、stride=1、seed43、buffer96、单进程本地RTX5060，深度/FiT3D来自同一封存缓存。

冻结 DROID-W commit：`c3414af6047d06bafc1a6645d09f23247f3b2cdc`；gamma_depth=0.01。初始化、原生U/UBA、Final BA（7＋12轮）和Trajectory Filler保持原有执行方式。该共同本地协议不同于服务器buffer500、多进程正式实验，不能合并统计。

## 本轮成绩

{table}

评价单位是VIPER游戏坐标单位，不宣称物理米。Sim3对完整64帧只拟合一次全局尺度；RPE使用这同一个全局对齐，不逐段拟合尺度。GT只由离线评分程序读取，不参与联合求解、接受/拒绝或参数选择。

与A5＋网格相比，新版RPE1平移RMSE为{scores['rpe1_translation_rmse']:.6f}，RPE15为{scores['rpe15_translation_rmse']:.6f}；旋转RPE15为{scores['rpe15_rotation_rmse_deg']:.6f}度。完整对照见`evaluation/ALL_COMPARISON_METRICS.csv`。RPE已使用全局Sim3尺度，不能据此声称原始尺度也改善。

## 新增实现及边界

保持现有固定Pose辅助JDSA求解器，只把原5×5网格的25列设计矩阵增加1列有效像素常数项。每个来源关键帧26个参数，初值`[ones(25),0]`，没有重复的额外全局尺度。参数以原输入时间戳关联，每个新RGB至多一次辅助更新。A5权重同时作用于辅助先验因子及后续原生局部BA。

这是逆深度校正：`p_corrected=(bilinear_grid @ scales)*p_raw + shift`；shift不是以米计的深度偏移。原始`video.mono_disps`保留，校正副本只用于指定Frontend Main-loop Local BA。当前地图视差接受联合更新，后续原生BA优化Pose/Depth/U。辅助求解在CPU float64运行，写回原float32字段；不替换、不重编译原CUDA扩展。

辅助数学保持：`beta=.01*a*m`；`C=Cg+beta+(1-m*a)*eta`；`w=bg-beta*(d-Bs)`；对尺度/偏移块先加`ep=.1,lm=.0001`阻尼，再消元视差。原生BA公式和阻尼未改变。未知阶段、非有限值、非正定求解会停止；motion-only、初始化、最终BA和Filler不会启用新增控制。

## 真正记录的运行证据

- CPU：{tests['tests']}项通过，CUDA未初始化；包含独立完整74×74联合系统对照、无效像素同时屏蔽偏移、零权重退回eta、跨调用时间戳关联和负先验拒绝等。
- {r['auxiliary_calls']}次辅助调用，{r['source_updates']}次来源帧提案，接受{r['accepted']}、拒绝{r['rejected']}。拒绝提案保持原状态；接受提案使用原生1e-5视差下限并记录计数。
- 26参数约化系统最大条件数{r['max_condition']:.6f}；这不是完整Pose–Depth BA的条件数。
- 已保存偏移范围[{r['shift_min']:.9f}, {r['shift_max']:.9f}]，完整网格/偏移提案及接受状态见40份NPZ。
- 最终52个关键帧，与A5＋网格、原版＋尺度偏移等对照的最终关键帧集合Jaccard=1.0。不能据此断言全部中间状态或优化历史相同。
- Tracker至Final BA/Filler及证据写入耗时{scores['runtime_seconds']:.3f}秒；峰值allocated {scores['peak_allocated_GiB']:.3f} GiB、reserved {scores['peak_reserved_GiB']:.3f} GiB。不含预缓存深度/特征推理及模型加载，不是完整在线系统速度。
- {len(checks)}/{len(checks)}个保护文件大小与SHA256一致；原安装扩展SHA256仍为`de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc`。未连接服务器，未接触TASK011E运行进程或输入。

## 研究判断

直接证据：本窗口增加偏移后，轨迹在允许整体缩放时更接近GT形状，但未经尺度校正的总路径明显变短，SE3误差更大；新版没有超过原版＋联合尺度/偏移的Sim3成绩，也没有保持A5＋网格的尺度表现。

研究假设：额外的逆深度偏移自由度可能与网格尺度、地图视差、后续Pose更新互相补偿，从而改善形状却压缩路程。正逆深度偏移在其他量固定时对应更近的深度，但本实验包含联合状态反馈，不能把这个单独数学关系当作完整因果归因。需要同状态重放或独立重复才能验证。

本轮没有像素深度GT，因此不判断校正后的Metric3D深度是否更准确，也不把A5权重解释成校准概率。只有一个Train开发窗口、一个种子、复用的历史控制；原生CUDA浮点波动仍存在，不能给出显著性、跨场景泛化或正式Baseline升级结论。

**决策：保留新版为可复核的独立研究候选，暂不推广；A5＋网格仍是该局部筛选中更均衡的候选，原版＋尺度/偏移保留为形状精度强对照。** 未经下一阶段授权，不调整正则强度、约束、种子、窗口或算法。

![对照图](evaluation/COMPARISON.png)

最终状态：`LOCAL_GRID_SHIFT_PILOT_COMPLETE_NOT_PROMOTED`。
'''
    (TASK/'FINAL_REVIEW.md').open('x',encoding='utf-8').write(report)
    (TASK/'reports/IMPLEMENTATION.md').open('x',encoding='utf-8').write(
        '# 实现与复现\n\n实际唯一数学变化：25列网格基矩阵追加1列有效像素常数，初始化shift=0。'
        '原求解器solve函数正文保持不变；模块阶段条件及A5本身保持不变。详见CANDIDATE_SOURCE_DIFF.patch。\n\n'
        'CPU测试：`D:/aaa/envs/gamecam-vo/python.exe -B candidate/scripts/run_cpu_tests.py`。'
        'GPU唯一运行由launch_once.py调用独立run_wsl.py（本轮已执行，不应再次调用覆盖）。'
        '运行依赖已有只读导出源码、缓存、WSL droid-w环境及两个已有扩展；清单位于RUN_INPUT_FREEZE.json。'
        '完整包不含原始JPEG、权重、环境或.so二进制。\n')
    write(TASK/'reports/DECISION.json',dict(status='LOCAL_GRID_SHIFT_PILOT_COMPLETE_NOT_PROMOTED',
        engineering_pass=True,replace_current_candidate=False,new_runs=1,remote_connections=0,
        cpu_tests=tests['tests'],protected_files=len(checks),limitations=['one Train window','one seed','historical controls reused','not an author-system reproduction','not a formal server experiment']))
    # No credentials, raw data or binary dependencies are admitted into the review.
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
              re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----')]
    files=[p for p in TASK.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += [ROOT/'README.md',ROOT/'bootstrap_candidate.py']
    for p in files:
        if p.suffix.lower() in {'.pth','.pt','.so','.dll','.exe','.jpg','.jpeg'}:raise RuntimeError('Forbidden package asset: '+p.name)
        if p.suffix.lower() in {'.md','.py','.json','.jsonl','.csv','.yaml','.txt','.log','.patch'}:
            if any(pattern.search(p.read_bytes()) for pattern in patterns):raise RuntimeError('Credential pattern: '+p.name)
    manifest=TASK/'SHA256_MANIFEST.csv'
    with manifest.open('x',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['path','bytes','sha256'])
        for p in sorted(files):w.writerow([str(p.relative_to(ROOT)).replace('\\','/'),p.stat().st_size,sha(p)])
    deliveries=ROOT/'deliveries';deliveries.mkdir(exist_ok=True)
    archive=deliveries/'GAMECAM_LOCAL_A5_GRID_SHIFT_PILOT_REVIEW.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files+[manifest]:z.write(p,str(p.relative_to(ROOT)).replace('\\','/'))
    with zipfile.ZipFile(archive) as z:
        bad=z.testzip()
        if bad:raise RuntimeError('ZIP CRC '+bad)
        for row in csv.DictReader(z.read('candidate/SHA256_MANIFEST.csv').decode().splitlines()):
            blob=z.read(row['path'])
            if len(blob)!=int(row['bytes']) or hashlib.sha256(blob).hexdigest()!=row['sha256']:raise RuntimeError('Internal manifest mismatch')
        members=len(z.namelist())
    digest=sha(archive)
    (deliveries/(archive.name+'.sha256')).write_text(digest+'  '+archive.name+'\n')
    write(deliveries/'PACKAGE_VERIFICATION.json',dict(path=str(archive),bytes=archive.stat().st_size,sha256=digest,
        crc_pass=True,internal_sha_pass=len(files),members=members,secret_scan_pass=True))
    print(json.dumps(dict(protected_files=len(checks),package_bytes=archive.stat().st_size,sha256=digest,internal_sha_pass=len(files),members=members)))

if __name__=='__main__':main()
