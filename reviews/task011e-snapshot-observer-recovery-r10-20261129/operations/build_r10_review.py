"""Seal a factual R10 engineering recovery review while the study continues."""
import csv,datetime,hashlib,json,re,shutil,time,zipfile
from pathlib import Path

BASE=Path(__file__).resolve().parent
NAME='task011e-snapshot-observer-recovery-r10-20261129'
ZIP='GAMECAM_TASK011E_SNAPSHOT_OBSERVER_RECOVERY_R10_REVIEW.zip'

if __name__=='__main__':
    progress=json.loads((BASE/'CURRENT_REPAIR_STATUS.json').read_text(encoding='utf-8'))
    runtime=json.loads((BASE/'R10_REAL_RUNTIME_EVIDENCE.json').read_text(encoding='utf-8'))
    admission=json.loads((BASE/'reports/R10_DEPLOYMENT_ADMISSION.json').read_text(encoding='utf-8'))
    prep=json.loads((BASE/'R10_PREPARATION.json').read_text(encoding='utf-8'))
    diagnosis=json.loads((BASE/'evidence/R9_FAILED_A5_CONTENT_DIAGNOSIS.json').read_text(encoding='utf-8'))['a5_diagnosis']
    assert time.time()-datetime.datetime.fromisoformat(progress['as_of']).timestamp()<240
    assert progress['status']=='RUNNING' and not progress['engineering_failures'] and not progress['algorithm_failures']
    assert progress['remote_free_GiB']>=10 and runtime['verified_archive_receipts']>=1
    assert admission['real_state']['status']=='PASS'
    root=BASE/'review'/NAME;root.mkdir(parents=True,exist_ok=False)
    allowed={'.py','.json','.jsonl','.txt','.log','.md','.csv','.yaml','.yml','.patch'}
    def copy(path,relative):
        out=root/relative;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,out)
    for folder in ('repo','reports','evidence','targets','progress'):
        for p in sorted((BASE/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                if p.suffix not in allowed:raise ValueError('Unexpected artifact '+p.name)
                copy(p,folder+'/'+p.relative_to(BASE/folder).as_posix())
    for p in sorted(BASE.iterdir()):
        if p.is_file() and p.suffix in allowed:copy(p,'operations/'+p.name)
    shared=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'
    copy(shared/'transport.py','supporting_sources/transport.py')
    copy(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129/publish_recovery_review.py',
         'supporting_sources/publish_recovery_review_R9_original.py')
    active='；'.join(f"第{r['order']}项 {r['job_key']}，{r['frames']}/64帧" for r in progress['active'])
    report=f'''# TASK011E R10：快照观测器完整性故障修复与独立续跑

时间：{progress['as_of']}，北京时间。状态：**RUNNING_NOT_FINAL**。
本包是工程恢复评审，不是285项实验的最终科学结果。

## 实测进度

- 成功完成 {progress['successful_runs']}/285 项；原79项按封存来源复用，未重算。
- 当前：{active}。
- 本Attempt已验证 {runtime['verified_archive_receipts']} 份本地归档收据，且具有完整读取验证记录。
- 当前工程失败0、算法失败0；远端空闲 {progress['remote_free_GiB']:.3f} GiB。
- 新Attempt：`{prep['attempt_id']}`，只从冻结顺序第80项恢复，剩余206项保持串行原顺序。

## R9失败的直接证据

R9在48/64帧的第41号快照恢复校验时停止，已完成41份0–40号归档。
压缩块、完整原始序列化SHA均通过。原始30项BA输入、Tensor布局、alias关系、RNG和标量树一致。
唯一完整storage哈希差异位于观测器额外保存的`root.a5`，不是已定位的BA参数或数值错误。

使用同一封存缓存、同一原生3::8采样、原生FP32转换和已保存的有效掩码/mono正值条件独立复算后，
实际参与的源槽位相同；未使用槽位中发现 {diagnosis['mismatch_elements']} 个非零差异，最大绝对差
{diagnosis['max_absolute_difference']:.9g}。这些值虽然很小，完整逐位校验仍必须拒绝。
记录中的预保存hash、实际保存hash、缓存复算hash三者不同；不将其简单认定为磁盘损坏。

底层触发原因仍未建立。256MiB固定模式加7.2MB零值guard的24次模型外读写检查全部通过，
但这个有限探针不能证明整张GPU无故障，也不能证明此前差异一定来自硬件或驱动。
R9失败partial、41份归档、日志及全部历史结果均保留。

## 最小修复与科学边界

只改变A0观测器额外字段的装配方式：选中源位置仍使用原GPU计算出的A5/A7/有效掩码，
一次性复制到CPU后，使用独立完整500槽CPU缓冲区装配并将其余槽位置零。
这些额外字段仅供存档和未来另行授权的重放，本轮不输入A0原生BA。

全部30项原始BA实参原样转发；不修改它们的值、dtype、shape、stride、storage_offset、alias或设备。
压缩编码、整块storage哈希、布局/alias/RNG检查、原设备首快照恢复检查均保留，没有放宽容差或跳过校验。
未来重放若需GPU，须显式以目标device恢复辅助字段；本轮不执行Fixed-State Replay。

源码范围审计：35份既有Python文件逐字节不变，仅`collect_snapshots.py`进行观测器接入；
新增`observer_fields.py`和11项测试，R10调度器只更改Attempt标签。
冻结DROID-W源码、原BA数学、CUDA扩展、权重、A0/A1/A4/A5/A7参数、
Seed43/44/45、19窗口、640×360、buffer500、stride1与10GiB底线不变。

## 已执行验证

| 验证 | 真实结果及范围 |
|---|---|
| 本地完整CPU测试 | 107项，88通过，19项因Windows符号链接权限跳过 |
| Linux完整CPU测试 | 107/107通过，无跳过 |
| 新旧辅助缓冲区同源GPU/CPU配对 | 12/12完整500槽三字段逐位一致 |
| 真实R9失败状态派生fixture完整保存恢复 | 约2.8176GB原始序列化，约110.1MB压缩，整块storage/layout/alias/scalar检查通过 |
| 原始30项BA输入保护 | 派生fixture前后及保存恢复后完整manifest一致 |
| 旧失败文件拒绝与保护 | 旧文件仍被原严格校验拒绝，原文件SHA未变 |

派生fixture只用于验证观测器和存储链路，不属于成功实验，不替换R9历史快照。
首次真实fixture诊断遗漏了生产流程的FP32转换，被dtype安全检查拦下；诊断失败记录保留，
修正诊断转换后完成验证，生产候选未为此放宽dtype要求。已通过的107项和12组检查没有重复执行。
首次接收器命令选用了缺少psutil的系统Python，在启动前退出；之后使用既有研究环境启动，
没有安装依赖或启动额外模型。所有启动失败均发生在正式模型启动之前。

## 运行与交付限制

TensorBoard沿用独立本地CPU只读监视，进度、A0源关键帧子集ATE和最终64帧多方法曲线分开展示。
关键帧子集ATE不是完整64帧最终结果；没有浏览器渲染实测时不声称画面PASS。
归档沿用无损流式压缩、原始/压缩哈希、不可变本地块与完整读取证书。
只回收当前Attempt中已验证并持久ACK的临时传输文件；不删除历史实验或失败现场。
新工程失败仍立即停止，不跳过任务，不在同一Attempt自动重试。

本包不含RGB、权重、大型Tensor文件、完整原始归档块或凭据。
当前修复通过不等于完整64帧或285项已经完成，也不证明模型性能改善。
服务器保持开机，不关机、不重启、不释放GPU。
'''
    (root/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    (root/'REVIEW_START_HERE.md').write_text('先读FINAL_REVIEW.md。本包为R10工程恢复，RUNNING_NOT_FINAL；非285项最终科学评审。\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
    rows=[]
    for p in sorted(root.rglob('*')):
        if p.is_file():
            raw=p.read_bytes()
            if p.suffix not in allowed or any(x.search(raw) for x in patterns):raise ValueError('Publication blocked '+p.name)
            rows.append(dict(path=p.relative_to(root).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    with (root/'SHA256_MANIFEST.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader();w.writerows(rows)
    path=BASE/'deliveries'/ZIP
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(root).as_posix())
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for row in rows:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    meta=dict(review_name=NAME,zip=ZIP,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        members=len(rows)+1,internal_sha256=len(rows),crc_pass=True,scientific_experiment_status='RUNNING_NOT_FINAL',
        successful_runs=progress['successful_runs'],historical_successes_recomputed=0,Linux_CPU_tests=107)
    (BASE/'deliveries/PACKAGE_VERIFICATION.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    (BASE/'deliveries'/(ZIP+'.sha256')).write_text(meta['sha256']+'  '+ZIP+'\n',encoding='utf-8')
    print(json.dumps(meta,indent=2))
