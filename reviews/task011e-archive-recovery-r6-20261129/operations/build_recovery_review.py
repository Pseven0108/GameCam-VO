"""Seal an engineering repair review without claiming final research results."""
import csv
import datetime
import hashlib
import json
import pathlib
import re
import shutil
import time
import zipfile

from transport import BASE, atomic, sha

NAME = 'task011e-archive-recovery-r6-20261129'
ZIP = 'GAMECAM_TASK011E_ARCHIVE_RECOVERY_R6_REVIEW.zip'


def main():
    progress = json.loads((BASE / 'LATEST_PROGRESS.json').read_text())
    runtime = json.loads((BASE / 'R6_REAL_RUNTIME_EVIDENCE.json').read_text())
    prep = json.loads((BASE / 'PREPARATION.json').read_text())
    integrity = json.loads((BASE / 'RETAINED_ARCHIVE_INTEGRITY.json').read_text())
    assert not progress.get('BATCH_STOPPED.json')
    assert time.time() - progress['when_unix'] < 120
    assert len(runtime['snapshot_rows']) >= 3 and len(runtime['archive_receipts']) >= 3
    assert progress['complete'] >= 50
    root = BASE / 'review' / NAME
    root.mkdir(parents=True, exist_ok=False)
    delivery = BASE / 'deliveries'
    delivery.mkdir(exist_ok=True)

    def copy(src, relative):
        out = root / relative
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)

    for p in BASE.glob('*.py'):
        copy(p, 'operations/' + p.name)
    for folder in ['repo', 'original_r5_source', 'targets', 'CPU_TEST_BOUNDARY_FIX_BEFORE', 'server_evidence']:
        for p in (BASE / folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                copy(p, folder + '/' + p.relative_to(BASE / folder).as_posix())
    for p in BASE.glob('*.json'):
        copy(p, 'evidence/' + p.name)
    for p in BASE.glob('*.log'):
        if p.stat().st_size <= 2 * 1024 ** 2:
            copy(p, 'evidence/' + p.name)
    usages = []
    for folder in (BASE / 'receiver_runs').iterdir():
        for p in folder.glob('*.json'):
            if p.name.endswith(('.receipt.json', '.usage.json')) or p.name in {
                'SERVICE.json', 'HEARTBEAT.json', 'PROGRESS.json', 'ACTIVE_TRANSFER.json', 'FAILURE.json'}:
                copy(p, 'receiver_evidence/' + folder.name + '/' + p.name)
            if p.name.endswith('.usage.json'):
                usages.append(json.loads(p.read_text()))
    for folder in ['TASK011E_TENSORBOARD_R6_READONLY_20261129',
                   'TASK011E_TENSORBOARD_KEYFRAME_ATE_R6_READONLY_20261129',
                   'TASK011E_TENSORBOARD_MULTI_METHOD_20261128']:
        for name in ['follow_logs.py', 'follow_ate.py', 'pose_ate.py', 'follow_comparison.py',
                     'CONFIG.json', 'STATE.json', 'BRIDGE_STATE.json', 'SERVICE_R6.json', 'MIRROR_RECEIPT.json']:
            p = BASE.parent / folder / name
            if p.is_file():
                copy(p, 'tensorboard/' + folder + '/' + name)
    peak = max(r['peak_rss_bytes'] for r in usages) / 1024 ** 2
    stamp = datetime.datetime.fromtimestamp(progress['when_unix'], datetime.timezone(
        datetime.timedelta(hours=8))).isoformat()
    slow = json.loads((BASE / 'R5_SLOW_TRANSFER_EVIDENCE.json').read_text())['rows']
    slowest = max(r['worker_wall_seconds'] for r in slow)
    frame = re.findall(r'(\d+)/64', progress.get('stderr_tail', ''))
    frame = int(frame[-1]) if frame else None
    report = f'''# TASK011E R6：归档等待修复与独立续跑

日期：2026-11-29，Asia/Shanghai。
**工程修复已经部署并进入真实GPU续跑。状态：RUNNING_NOT_FINAL。285项实验尚未完成。**

## 一、已确认的停止原因

R5在第51项 `s43_val_013_00091-00154_A0` 保存第43份快照（call42）时停止。
直接异常是 `Archive backpressure timeout`：旧策略把空间等待上限固定为120秒。
本地接收器当时仍在工作。call37和call38最终均成功保存；对应worker从启动到收据写入约221.70秒、267.62秒，
最长实测约{slowest:.2f}秒。这些时长包括传输、本地校验及收据处理，并非纯网络耗时。
快照产生速度在这段时间超过接收速度，等待空间释放的写入器先达到120秒上限。
因此不能将后续PyTorch `unexpected pos` 收尾异常直接认定为BA/CUDA数值错误。
网络或I/O变慢的更底层来源未确证，本包不将其归因为另一个项目上传或内存泄漏。

证据：`evidence/R5_FAILURE_DIAGNOSTIC.json`、`R5_SLOW_TRANSFER_EVIDENCE.json`。

## 二、修复内容与失败关闭

仅改变归档等待、进度证明和Attempt管理。R6写入器：

- 验证接收器属于当前Attempt，心跳不得超过90秒。
- 每10秒传送结构化进度：完成文件数、活动文件/worker身份、实际下载字节和worker CPU时间。
- 仅心跳时间变化不能重置停滞计时。
- 无真实进度900秒或总等待1800秒仍停止，不无限等待。
- 每次实际写入仍执行原10GiB底线与512MiB原生输出预留保护。
- 以30秒节奏记录等待、恢复和停止收据。

大文件仍使用既有无损流式格式、独立CPU worker和不可变块归档；
完成完整读取、原始/压缩哈希验证、持久ACK和远端非活动文件核验后，才回收本Attempt的可归档临时输出。
没有删除历史失败现场，也没有修改原始30项BA输入、Tensor存储/alias或RNG合同。

## 三、结果与协议保护

R6 Attempt：`{prep['attempt_id']}`。
第1–50项成功结果按原来源只读引用，逐项核验，不重新推理。第51项在全新目录开始。
剩余235项依原顺序串行；不会跳过失败任务或自动重试模型。

保留19个窗口、Seed43/44/45、A0/A1/A4/A5/A7、64帧、640×360、stride1、buffer500。
11份科学/原生调用与序列化实现文件与R5逐字节一致；权重、原始源码及已安装CUDA扩展身份通过启动检查。
授权范围没有扩大到Fixed-State Replay、新算法或新数据集。

完整性复查：{integrity['canonical_archives']}个保留Canonical文件清单、
{integrity['unique_objects']}个唯一不可变块，合计{integrity['unique_bytes']}个唯一字节，SHA全部匹配。
原有全流读取证书保留；本次重新检查全部不可变块，不以重复反序列化大Tensor冒充必要验证。
R5的59份保护文件（含失败Terminal和49,011,198字节partial）前后哈希一致。

## 四、实际执行的CPU验证

| 范围 | 项数 | 结果 |
|---|---:|---|
| 无损流式快照、结构及损坏拒绝 | 25 | PASS |
| 归档与Collector合同 | 10 | PASS |
| 启动与子进程监督 | 11 | PASS |
| 原封存R4续跑合同 | 7 | PASS |
| 精确50项复用边界 | 10 | PASS |
| 慢传输/停滞/心跳等待策略 | 9 | PASS |
| 接收器故障隔离 | 4 | PASS |
| 真实子进程下载字节观测 | 5 | PASS |
| **合计** | **81** | **PASS** |

“268秒健康传输可通过”等等待测试使用可控时钟的CPU合成场景，不能称为268秒真实网络压力测试。
真实子进程下载观测测试实际写入4KiB、16KiB并验证可观测进度。
第一次回归发现旧测试仍把第36项当作未登记任务；修正为第51项，保留第一次失败日志后完整重跑。
仅测试及对应哈希链变化；没有放宽模型或归档准入。
已完成接收worker的峰值RSS截至取样最高约{peak:.1f}MiB。

## 五、真实GPU运行证据及边界

取样时间：{stamp}。
成功结果{progress['complete']}/285，正在运行第51项，Tracker进度约{frame}/64帧。
R6已产生{len(runtime['snapshot_rows'])}份完整保存并恢复验证的真实快照，
其中{len(runtime['archive_receipts'])}份已完成本地归档且被远端确认。
取样时无 `BATCH_STOPPED.json`，GPU进程存在，数据盘可用约{progress['disk_free_bytes']/1024**3:.3f}GiB。
未发生新的模型重试；没有新缓存推理。

**本包只证明修复逻辑通过合同测试、真实保存/恢复/归档链路已工作。**
当前真实运行尚未证明发生超过120秒的健康归档等待，也尚未证明第51项已经完成。
不将早期链路成功等同于后续235项一定成功，不将本工程评审当作最终算法效果结论。

## 六、TensorBoard与继续执行

本机地址：`http://127.0.0.1:16006/#custom_scalars`。
原Viewer保留。只切换独立CPU读取进程，没有重启研究模型来增加日志。

- `engineering_monitor_R6`：进度、显存、磁盘、快照与归档曲线。
- `online_ATE_A0_BA_sources_R6`：从已经本地归档的快照选择性读取关键帧位姿，
  仅代表A0优化前源关键帧子集，独立拟合，不是完整在线轨迹ATE。
- `MULTI_METHOD_FINAL_COMPARISON_R5`：为保留现有曲线而沿用的显示名称；
  已切换R6结果源，50份既有评分SHA未变，新完成任务继续加入。
  五方法对照只使用Final BA和Filler后的完整64帧轨迹；每条轨迹一次全局Sim3尺度用于所有区段。
  不把最终轨迹与优化前关键帧子集当作同阶段成绩比较。

HTTP页面和标量API实际返回200，R6进度/ATE标签及新标量可读取；
没有通过浏览器画面观察渲染，因此不提供虚构截图PASS。

Batch、接收器、独立心跳、进度监视与TensorBoard均使用独立后台进程。
本次命令结束不会主动终止这些进程。接收器依赖本机运行及SSH网络，不保证本机休眠、断网时继续归档。
按用户最新要求，服务器保持开机，不关机、不重启、不切换无卡。
后续发生工程失败仍保存现场并停止，不自动重试。

本评审不包含原始RGB、权重、Tensor快照、不可变数据块或凭据；这些研究资产保持原位。
完整285项评价及最终科学审查另行完成。
'''
    (root / 'FINAL_REVIEW.md').write_text(report, encoding='utf-8')
    (root / 'REVIEW_START_HERE.md').write_text(
        '先读FINAL_REVIEW.md。本包是R6归档等待工程修复及真实续跑证据，状态RUNNING_NOT_FINAL。'
        '81项CPU验证通过；50项历史结果保留。原始数据/权重/快照不在评审ZIP中。\n', encoding='utf-8')
    patterns = [re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
                re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
                re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+', re.I)]
    rows = []
    for p in sorted(root.rglob('*')):
        if not p.is_file():
            continue
        if p.suffix.lower() in {'.pth', '.pt', '.npz', '.gcz', '.jpg', '.jpeg', '.bin', '.so', '.exe'}:
            raise ValueError('Raw asset excluded from publication: ' + p.name)
        raw = p.read_bytes()
        if any(q.search(raw) for q in patterns):
            raise ValueError('Credential pattern: ' + str(p))
        rows.append(dict(path=p.relative_to(root).as_posix(), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    with (root / 'SHA256_MANIFEST.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['path', 'bytes', 'sha256'])
        writer.writeheader()
        writer.writerows(rows)
    archive = delivery / ZIP
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in rows:
            assert hashlib.sha256(z.read(row['path'])).hexdigest() == row['sha256']
    value = dict(review_name=NAME, zip=ZIP, bytes=archive.stat().st_size, sha256=sha(archive),
                 members=len(rows) + 1, internal_sha256=len(rows), crc_pass=True,
                 scientific_experiment_status='RUNNING_NOT_FINAL', CPU_tests=81)
    atomic(delivery / 'PACKAGE_VERIFICATION.json', value)
    (delivery / (ZIP + '.sha256')).write_text(value['sha256'] + '  ' + ZIP + '\n')
    print(json.dumps(value, indent=2))


if __name__ == '__main__':
    main()
