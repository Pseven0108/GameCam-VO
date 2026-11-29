"""Seal the R9 engineering review, excluding datasets and tensor contents."""
from pathlib import Path
import csv
import datetime
import hashlib
import json
import re
import shutil
import time
import zipfile

BASE=Path(__file__).resolve().parent
NAME='task011e-graphagg-allocation-recovery-r9-20261129'
ZIP='GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip'


def main():
    progress=json.loads((BASE/'CURRENT_REPAIR_STATUS.json').read_text())
    runtime=json.loads((BASE/'R9_REAL_RUNTIME_EVIDENCE.json').read_text())
    prep=json.loads((BASE/'R9_PREPARATION.json').read_text())
    timestamp=datetime.datetime.fromisoformat(progress['as_of']).timestamp()
    assert time.time()-timestamp<180,'Refresh progress before sealing'
    assert time.time()-runtime['as_of_unix']<180,'Refresh runtime evidence before sealing'
    assert progress['status']=='RUNNING' and not progress['engineering_failures'] and not progress['algorithm_failures']
    assert progress['remote_free_GiB']>=10
    call60=runtime['original_failure_call60']
    assert call60 and call60['status']=='PASS','Require direct evidence across original failing GraphAgg call'
    assert runtime['verified_archive_receipts']>=28
    root=BASE/'review'/NAME
    root.mkdir(parents=True,exist_ok=False)
    deliveries=BASE/'deliveries';deliveries.mkdir(exist_ok=True)

    def copy(p,rel):
        out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,out)

    allowed={'.py','.json','.jsonl','.txt','.log','.md','.patch','.csv','.yaml','.yml'}
    for folder in ('repo','reports','evidence','targets'):
        for p in sorted((BASE/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                if p.suffix not in allowed:raise ValueError('Unexpected evidence type: '+p.name)
                copy(p,folder+'/'+p.relative_to(BASE/folder).as_posix())
    for p in sorted(BASE.iterdir()):
        if p.is_file() and p.suffix in allowed:
            copy(p,'operations/'+p.name)
    shared=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'
    copy(shared/'transport.py','supporting_sources/transport.py')
    states=sorted((BASE/'progress').glob('STATUS_*.json'))
    for p in states:copy(p,'progress/'+p.name)
    active='；'.join(f"第{r['order']}项 {r['job_key']}，{r['frames']}/64帧，GraphAgg call {r['last_GraphAgg_call']}" for r in progress['active'])
    report=f'''# TASK011E R9：GraphAgg 内存尺寸异常恢复与续跑

时间：{progress['as_of']}，北京时间。状态：**RUNNING_NOT_FINAL**。
本包是一次工程恢复评审，不是285项实验的最终科学结果。

## 当前真实状态

- 已成功完成 {progress['successful_runs']}/285 项；原79项全部保留、按来源复用，未重新计算。
- 当前运行：{active}。
- 原故障 GraphAgg call60 在R9中返回PASS；本次采样已完成 {runtime['completed_GraphAgg_calls']} 次GraphAgg调用。
- {runtime['verified_archive_receipts']} 份归档收据已核验对应manifest哈希并具有完整读取验证记录。
- 远端磁盘空闲 {progress['remote_free_GiB']:.3f} GiB，10 GiB安全底线保持不变。
- 新工程失败0，新算法失败0。完整64帧轨迹是否完成，以本包终态收据和进度快照为准，不能从局部修复通过推断。

## 观察到的失败及最小修复

R8第80项在45/64帧停止。GraphAgg的真实稠密索引为0–14，原生自动尺寸路径却申请9562.65 GiB。
其正确FP16输出形状应为[1,15,128,45,80]，仅13,824,000 bytes。
底层触发原因未建立：独立新GPU进程没有重现该错误，不能认定驱动、硬件或上游库存在已证实缺陷。

R9只在独立适配器中核验原始紧凑索引，并将显式dim_size传给同一已安装scatter_mean。
原src/index、原生累加、计数和除法均保留，输出shape/dtype/device和index哈希再次校验。
非法索引仍立即停止，没有裁剪、替换或伪造输出。默认纯观察入口仍保持原样。

## 实际验证及其限度

| 验证 | 结果 |
|---|---|
| 独立GPU诊断：两组真实索引/shape、合成特征，12次/组 | 24/24原始与显式尺寸逐位一致，并与CPU数学参考一致 |
| 已部署wrapper与原安装算子，真实索引、合成FP16特征 | 12/12配对逐位一致 |
| 本地CPU回归 | 96项中77通过、19因Windows符号链接fixture权限跳过 |
| 远端Linux完整CPU回归 | 96/96通过、无跳过 |
| 实时R8/R9共同调用的索引及shape上下文 | {runtime['same_index_shape_contexts']}/{runtime['common_index_shape_contexts']}一致 |

合成特征算子验证不能证明真实完整网络或轨迹逐位相等。索引和shape一致也不代表特征值一致。
首帧Metric3D缓存对照记录为PASS，原CPU/CUDA RNG保持；其证据范围不扩大到完整SLAM确定性。
第一次Linux测试使用系统/tmp时触发空间保护，完整失败日志已保留；设置独立数据盘测试临时目录后全套通过。
原10 GiB空间保护没有放宽。

## 冻结资产与Attempt边界

Attempt：`{prep['attempt_id']}`。只从第80项恢复，剩余206项保持原顺序串行。
独立代码范围审计显示32份既有Python文件逐字节不变，仅graphagg_observer.py、native_driver.py进行工程接入，
调度器仅更改R9 Attempt名称；新增11项explicit-size测试。详见reports/EXACT_R8_TO_R9_CODE_SCOPE.json。
原始BA数学、CUDA扩展、DROID-W冻结源码、权重、A0/A1/A4/A5/A7参数、Seed43/44/45、19窗口、
640×360、buffer500、stride1、冻结评价协议均保持不变。
R8失败现场和历史成功结果保留，不删除历史、不覆盖失败Attempt。
遇新工程失败继续按原合同停止，不跳过、不在同一Attempt自动重试。

## 归档与TensorBoard

归档沿用无损流式压缩、完整读取与原始/压缩哈希核验、不可变本地块和持久ACK。
仅归档已经验证且由本Attempt创建的临时输出按既有授权回收；10 GiB底线未改变。
TensorBoard地址为 http://127.0.0.1:16006/ 。独立CPU监视器已衔接R9：
工程进度、A0优化前关键帧子集ATE、五方法最终完整轨迹比较，三者分别展示。
关键帧子集ATE不作为64帧最终成绩，五方法比较只使用完成的Final BA/Filler输出。
HTTP和标量API实际返回成功；没有浏览器画面验证，因此不声称已观察到真实渲染。

本包不含原始RGB、模型权重、Tensor快照内容、不可变大数据块或凭据。
完整快照仍保留于受保护实验归档。服务器保持开机，不关机、不重启、不释放GPU。
后续仍由既有串行调度和独立归档接收进程继续，不将本次局部修复报告当作285项已经完成。
'''
    (root/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    (root/'REVIEW_START_HERE.md').write_text('先读FINAL_REVIEW.md。R9工程恢复，RUNNING_NOT_FINAL；原79项未重算，原故障call60已通过。完整285项尚未完成。\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
    rows=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file():continue
        if p.suffix not in allowed:raise ValueError('Excluded binary asset')
        data=p.read_bytes()
        if any(pattern.search(data) for pattern in patterns):raise ValueError('Secret pattern found; publication blocked')
        rows.append(dict(path=p.relative_to(root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    with (root/'SHA256_MANIFEST.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader();w.writerows(rows)
    archive=deliveries/ZIP
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in rows:
            assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    meta=dict(review_name=NAME,zip=ZIP,bytes=archive.stat().st_size,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
              members=len(rows)+1,internal_sha256=len(rows),crc_pass=True,scientific_experiment_status='RUNNING_NOT_FINAL',
              successful_runs=progress['successful_runs'],historical_successes_recomputed=0,Linux_CPU_tests=96)
    (deliveries/'PACKAGE_VERIFICATION.json').write_text(json.dumps(meta,indent=2)+'\n')
    (deliveries/(ZIP+'.sha256')).write_text(meta['sha256']+'  '+ZIP+'\n')
    print(json.dumps(meta,indent=2))


if __name__=='__main__':main()
