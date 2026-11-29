"""Build a bounded engineering review; large/raw research evidence stays archived."""
import csv
import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import time
import zipfile

BASE=Path(__file__).resolve().parent
NAME='task011e-archive-connection-recovery-r11-20261129'
ZIP='GAMECAM_TASK011E_ARCHIVE_CONNECTION_RECOVERY_R11_REVIEW.zip'

def main():
    progress=json.loads((BASE/'CURRENT_REPAIR_STATUS.json').read_text(encoding='utf-8'))
    runtime=json.loads((BASE/'R11_REAL_RUNTIME_EVIDENCE.json').read_text(encoding='utf-8'))
    admission=json.loads((BASE/'reports/R11_DEPLOYMENT_ADMISSION.json').read_text(encoding='utf-8'))
    prep=json.loads((BASE/'R11_PREPARATION.json').read_text(encoding='utf-8'))
    assert progress['status']=='RUNNING' and not progress['engineering_failures']
    assert time.time()-datetime.datetime.fromisoformat(progress['as_of']).timestamp()<240
    assert runtime['verified_unique_archives']>=1 and admission['status']=='PASS'
    root=BASE/'review'/NAME;root.mkdir(parents=True,exist_ok=False)
    allowed={'.py','.json','.jsonl','.md','.log','.txt','.csv','.yaml','.yml','.patch'}
    def copy(p,rel):
        if p.suffix not in allowed or p.stat().st_size>12*1024**2:raise ValueError('Unexpected publication artifact '+str(p))
        out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,out)
    for folder in ('repo','reports','targets','progress'):
        for p in sorted((BASE/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and 'tmp' not in p.relative_to(BASE/folder).parts:
                copy(p,folder+'/'+p.relative_to(BASE/folder).as_posix())
    for p in sorted((BASE/'receiver').glob('*.py')):copy(p,'receiver/'+p.name)
    # Keep relevant captured logs; exclude the unrestricted all-process inventory.
    for p in sorted((BASE/'evidence').rglob('*')):
        if p.is_file() and p.name!='CAPTURE.json':copy(p,'evidence/'+p.relative_to(BASE/'evidence').as_posix())
    for p in sorted(BASE.iterdir()):
        if p.is_file() and p.suffix in allowed:copy(p,'operations/'+p.name)
    for p in (BASE/'receiver/receiver_runs').rglob('*'):
        if p.is_file() and p.name in ('DRAINED.json','FAILURE.json','HEARTBEAT_LAST_ERROR.json','CONNECTION_EVENTS.jsonl'):
            copy(p,'receiver_evidence/'+p.relative_to(BASE/'receiver/receiver_runs').as_posix())
    for script in ('follow_r11.py',):
        copy(BASE.parent/'TASK011E_TENSORBOARD_R11_READONLY_20261129'/script,'display/'+script)
    active='；'.join(f"第{r['order']}项 {r['job_key']}，{r['frames']}/64帧，GraphAgg call{r['last_GraphAgg_call']}" for r in progress['active'])
    report=f'''# TASK011E R11：归档连接故障修复与独立续跑

实测时间：{progress['as_of']}（北京时间）。状态：**RUNNING_NOT_FINAL**。
本包是归档工程恢复评审，不是285项实验的最终科学评审。

## 当前实测进度

- 已成功 {progress['successful_runs']}/285 项；另有5项真实初始化失败，均保留在正式统计分母中。
- 已封存的前99项：94 COMPLETE、5 INITIALIZATION_FAILED，未重新计算。
- 当前：{active}。
- 新Attempt：`{prep['attempt_id']}`，从冻结顺序第100项开始，后续186项含当前项保持原顺序串行。
- 已具有完整读取、manifest身份及服务器ACK验证的独立归档：{runtime['verified_unique_archives']} 份。
- 远端可用 {progress['remote_free_GiB']:.3f} GiB；10GiB底线及512MiB快照写入预留均保持。
- 新Attempt当前工程错误0。此前5项初始化失败不会被当作成功，也不会被跳过统计。

## R10停止的直接证据

R10接收器在只读检查待传队列时遇到`SSH operation exit255: Connection closed`，异常未被恢复，
接收器退出并结束心跳。之后第100项A0在压缩快照写入过程中发现心跳过期，
以`Archive receiver stale/foreign; no unsafe write`停止。PyTorch关闭ZIP写入器时又报告
`unexpected pos49556928 vs49556880`，完整traceback保留了前述根本触发错误。
不能仅以这个最终包装异常认定磁盘损坏、CUDA错误或BA数学错误。

现场保存一份58,361,697字节partial；其SHA、mtime及大小前后核验不变。R10原工程失败终态SHA不变。
R10其他已完成轨迹和5项初始化失败均按原终态及全部artifact哈希验证。
三份已完整提交、尚未完成传输回收的快照通过本地完整读取和SHA验证后持久归档；partial不参与回收。

另定位到一个断线前启动、存活超过900秒的旧R10只读文件发送进程，仍打开第7号快照。
先核对精确PID、进程启动ticks、命令SHA、源Attempt路径、文件名及读取用途，再仅向此进程发送SIGTERM。
没有向模型、调度器、其他SSH会话或可视化发送信号；不直接删除其源文件。
读取句柄退出后，原严格归档协议才完成相应临时文件的ACK回收。相关身份收据保留。

## 最小修复

1. 新本地接收器对只读队列检查增加有上限的短暂网络重连。每次仍使用原可信主机密钥；
   认证、主机密钥和数据完整性错误不会按普通断线重试。持续失联仍会停止，研究任务不自动重试。
2. 只读远端传输helper增加900秒自终止期限，避免客户端消失后无期限占用已完成快照。
3. 遇到BUSY_PRESERVED只保留文件并等待，不虚增完成数，独立心跳不能伪造真实归档进展。
4. R11以独立目录、授权、实现锁和Attempt ID恢复第100项；原始30项BA实参、公式、扩展、
   权重、输入数据、缓存、方法参数、种子、19窗口、640×360、buffer500、stride1及原执行顺序均不改变。

现有研究执行文件只有`resume_support.py`增加严格注册的已封存初始化失败终态复用；
新helper只允许显式注册且initialized=false的INITIALIZATION_FAILED，ENGINEERING_FAILURE不可复用为成功。
现有测试`test_recovery_prefix.py`只更新本Attempt的186项授权/99项前缀元数据断言。
其余既有计算和快照代码逐字节保持R10版本。新R11调度器只更新Attempt标签、前缀和数量。
完整storage、alias、layout、scalar/RNG验证和原设备恢复合同均保持。

## 已实际执行的验证

| 验证 | 结果 |
|---|---|
| 本地CPU回归 | 115项：96通过，19项因Windows符号链接/进程平台差异跳过 |
| 远端Linux完整CPU回归 | 115/115通过，无跳过，无CUDA初始化 |
| 网络恢复针对性测试 | 12/12通过，包含本次Connection closed、身份错误不重试、数据损坏停止、截止时间 |
| 前99项真实历史artifact/终态核验 | 94成功＋5初始化失败全部通过，无重算 |
| R10失败partial及终态保护 | SHA、大小、mtime检查通过 |
| 新R11真实运行 | 见上述实测进度、日志及独立完整归档收据 |

首次远端CPU回归使用了默认系统/tmp，系统盘剩余不足10GiB，使序列化测试被空间保护拦截；
另一个测试仍硬编码旧206/79授权数量。首次失败报告和日志保留。
随后仅将合成测试临时目录指定到本Attempt数据盘、更新测试元数据，保留10GiB保护，完整115项通过。
这些都发生在正式R11模型启动前，不计算为GPU实验或成功研究结果。

## 展示与限制

TensorBoard继续使用本地CPU只读旁路：工程进度、A0源关键帧子集ATE、完成64帧后的五方法比较各自独立。
源关键帧ATE不是完整64帧实时ATE；既有最终评分和方法曲线保留。
只在HTTP及标量接口验证通过时报告数据可用，不据此声称浏览器实际渲染已经验证。

原研究仍未完成，本工程修复不能证明任何算法性能提升。
后续新工程失败仍立即停止，不自动跳过或重试。服务器保持开机，不重启、不释放GPU、不关机。
本包不含RGB、模型权重、完整大Tensor归档块或凭据；全部原始研究资产保留在原保护位置和本地canonical归档。
'''
    (root/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    (root/'REVIEW_START_HERE.md').write_text('先读FINAL_REVIEW.md。本包是R11归档工程恢复；RUNNING_NOT_FINAL。完整实验结果另行汇总。\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
    rows=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file():continue
        raw=p.read_bytes()
        if any(pattern.search(raw) for pattern in patterns):raise ValueError('Publication secret scan blocked '+p.name)
        rows.append(dict(path=p.relative_to(root).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    with (root/'SHA256_MANIFEST.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(rows)
    output=BASE/'deliveries'/ZIP
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(root).as_posix())
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        for row in rows:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    meta=dict(review_name=NAME,zip=ZIP,bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        members=len(rows)+1,internal_sha256=len(rows),crc_pass=True,scientific_experiment_status='RUNNING_NOT_FINAL',
        successful_runs=progress['successful_runs'],reused_complete=94,reused_initialization_failed=5,
        historical_successes_recomputed=0,Linux_CPU_tests=115)
    (BASE/'deliveries/PACKAGE_VERIFICATION.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    (BASE/'deliveries'/(ZIP+'.sha256')).write_text(meta['sha256']+'  '+ZIP+'\n',encoding='utf-8')
    print(json.dumps(meta,indent=2))

if __name__=='__main__':main()
