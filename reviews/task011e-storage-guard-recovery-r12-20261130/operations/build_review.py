"""Package the engineering repair and measured continuation, not final science."""
from pathlib import Path
import csv,datetime,hashlib,json,re,shutil,time,zipfile
BASE=Path(__file__).resolve().parent
NAME='task011e-storage-guard-recovery-r12-20261130'
ZIP='GAMECAM_TASK011E_STORAGE_GUARD_RECOVERY_R12_REVIEW.zip'

def main():
 progress=json.loads((BASE/'CURRENT_REPAIR_STATUS.json').read_text(encoding='utf-8'))
 runtime=json.loads((BASE/'R12_REAL_RUNTIME_EVIDENCE.json').read_text(encoding='utf-8'))
 prep=json.loads((BASE/'R12_PREPARATION.json').read_text(encoding='utf-8'))
 offload=json.loads((BASE/'reports/VIEWER_OFFLOAD_COMPLETED.json').read_text(encoding='utf-8'))
 assert progress['status']=='RUNNING' and not progress['engineering_failures']
 assert time.time()-datetime.datetime.fromisoformat(progress['as_of']).timestamp()<240
 assert runtime['verified_unique_archives']>=1
 root=BASE/'review'/NAME;root.mkdir(parents=True,exist_ok=False)
 allowed={'.py','.json','.jsonl','.md','.log','.txt','.csv','.yaml','.yml','.patch'}
 def copy(p,rel):
  if p.suffix not in allowed or p.stat().st_size>16*1024**2:raise ValueError('Publication file outside review scope '+str(p))
  dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
 for folder in ('repo','reports','targets','progress'):
  for p in sorted((BASE/folder).rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts and 'tmp' not in p.relative_to(BASE/folder).parts:copy(p,folder+'/'+p.relative_to(BASE/folder).as_posix())
 for p in sorted((BASE/'receiver').glob('*.py')):copy(p,'receiver/'+p.name)
 for p in sorted((BASE/'evidence').rglob('*')):
  if p.is_file() and p.name!='CAPTURE.json':copy(p,'evidence/'+p.relative_to(BASE/'evidence').as_posix())
 for p in sorted(BASE.iterdir()):
  if p.is_file() and p.suffix in allowed:copy(p,'operations/'+p.name)
 for p in (BASE/'receiver/receiver_runs').rglob('*'):
  if p.is_file() and p.name in ('DRAINED.json','FAILURE.json','HEARTBEAT_LAST_ERROR.json','CONNECTION_EVENTS.jsonl'):copy(p,'receiver_evidence/'+p.relative_to(BASE/'receiver/receiver_runs').as_posix())
 for folder,names in (('TASK011E_TENSORBOARD_R12_READONLY_20261130',('follow_r12.py',)),
                       ('TASK011E_TENSORBOARD_KEYFRAME_ATE_R12_READONLY_20261130',('follow_ate.py','pose_ate.py','CONFIG.json'))):
  for name in names:copy(BASE.parent/folder/name,'display/'+folder+'/'+name)
 active='；'.join(f"第{r['order']}项 {r['job_key']}，{r['frames']}/64帧，GraphAgg call{r['last_GraphAgg_call']}" for r in progress['active'])
 report=f'''# TASK011E R12：压缩快照空间保护修复与独立续跑

实测：{progress['as_of']}（北京时间）。状态：**RUNNING_NOT_FINAL**。
本包记录工程恢复及启动后的实测证据，完整285项实验尚未结束。

## 当前状态

- 已成功 {progress['successful_runs']}/285 项；5项真实初始化失败保留在统计分母。
- R12复用前139项完整科学终态：134 COMPLETE、5 INITIALIZATION_FAILED，未重新计算。
- 当前：{active}。
- 独立Attempt：`{prep['attempt_id']}`；从冻结顺序第140项重跑本次工程失败，之后146项（含本项）保持原顺序串行。
- 已完成本地full-read、manifest SHA及远端ACK验证的R12独立归档：{runtime['verified_unique_archives']}份。
- 远端当前剩余 {progress['remote_free_GiB']:.3f} GiB；10GiB底线及512MiB原生输出预留保持。
- 当前Attempt没有工程失败；新失败仍停止并保留现场，不自动重试或跳过。

## R11停止的直接证据

第140项`Seed44 / val_038_00448-00511 / A0`处理到41/64帧，写入
`local_ba_000043.pt.gcz.partial`时首先抛出
`SNAPSHOT_COMPRESSED_STORAGE_BLOCKED: retain10GiB`。
PyTorch在关闭被中断的ZIP序列化器时随后报告`unexpected pos51818752 vs51818704`。
该traceback表明直接触发点是存储保护；没有证据可据此改称OOM、CUDA故障或BA公式错误。

R11归档接收器后来已完成595份文件归档并正常DRAINED退出，没有FAILURE记录。
最后心跳过期是排空退出后的状态，不是本次失败原因的证明；旧心跳中的worker_alive不能证明该进程现在仍在运行。
R11留下102,829,573字节partial，SHA、大小及mtime在R12准入和运行证据采集中保持一致。
失败终态、stderr、快照索引、GraphAgg日志和原始失败partial均保留，不将失败尝试伪装为成功。

## 修复范围与证据强度

旧`StreamWriter._emit()`对剩余空间进行两次无条件读取：第一次决定是否等待，第二次决定是否抛错。
如果第一次刚高于阈值、第二次因元数据或其他并发写入降到阈值以下，旧程序会没有调用等待就退出。
新增合成测试真实复现了这一分支，并复核R11该失败前没有对应的最后一次backpressure等待记录。
这是已确认的I/O判断漏洞和与现场相符的解释；旧日志没有保存失败瞬间两次空间读数，
因此不能证明是哪一个具体文件写入消耗了那几KiB空间，也不能把合成复现当作完整运行因果回放。

R12仅修改压缩写入准入：一次空间观测同时用于等待决策与准入；观测不足时使用原有有界归档等待，
等待目标额外留一个4MiB有界块，避免刚释放的余量立刻被小日志消耗。
等待后仍不足、心跳过期、归档停滞或实际空间低于10GiB，全部继续失败关闭。
原1800秒绝对等待、900秒停滞保护、90秒心跳合同及严格主机密钥验证不降低。
新增错误信息会记录required及observed_free，方便下一次直接区分空间短缺和判断时序。

快照压缩格式、字节内容、原30项BA输入、Tensor storage/alias、dtype、shape、stride、offset、RNG和完整恢复核验均不改变。
新旧写入器在同一CPU字节流、无空间压力下的输出已验证逐字节一致。

## 额外空间保障：仅转存一份旧可视化录像

按用户此前允许将服务器文件下载到本地保留的授权，转存一份已停止的Task004B Seed45/E6原生Rerun录像。
不是删除科学结果：{offload['bytes']:,}字节完整录像已持久保留在
`{offload['local_path']}`。

完整SHA-256：`{offload['sha256']}`。

传输前后核验设备、inode、大小、mtime、mode、链接数；远端二次全读SHA、本地持久全读SHA一致。
两次检查无活动FD或mmap，才释放精确一个远端副本；原位置留下归档位置和哈希侧车。
释放约{offload['bytes']/1024**3:.3f}GiB。
没有清理当前轨迹、失败partial、冻结源代码、缓存、模型权重、RGB、GT或任何科学结果。
此单文件转存不授权自动清理其他历史结果。

## 实际执行验证

| 验证 | 结果 |
|---|---|
| 新空间准入专项回归 | 8/8通过，包括历史分支复现、等待、安全底线、异常传播和字节等价 |
| 本地完整CPU回归 | 123项：104通过，19项Windows符号链接/进程平台限制跳过，0失败 |
| 远端Linux完整CPU回归 | 123/123通过，无跳过，无CUDA初始化 |
| 原接收器网络回归 | 12/12通过；接收器源码逐字节保持R11 |
| 原139项终态/全部artifact | 核验通过；134成功、5初始化失败不重算 |
| R11失败现场 | terminal SHA、partial SHA/大小/mtime保持 |
| R12真实运行与归档 | 上述时间点帧进度、GraphAgg PASS、缓存一致性及完整归档收据 |
| TensorBoard | R12工程进度、A0源关键帧子集ATE及五方法最终64帧曲线的HTTP标量接口通过 |

既有研究代码仅`stream_snapshot_io.py`修改I/O准入，`test_recovery_prefix.py`更新本Attempt前缀/授权数量；
新增`r12_orchestrator.py`只调整标签、139项复用前缀和146项剩余任务。
原BA数学、扩展、权重、A0/A1/A4/A5/A7参数、19窗口、Seed43/44/45、640×360、buffer500、stride1、评价脚本和执行顺序保持。
本地验证脚本首次因将大量139项证据嵌入Windows命令行触发WinError206，未到达远端、未启动模型；
随后将验证数据改走SSH stdin，正式完整Linux测试通过。转存脚本首次模板标记碰撞导致远端Python语法错误，
没有传输或删除文件；修正独立字面量标记后完整转存和核验通过。

## 展示、保护与限制

TensorBoard仍在本地CPU低频读取小日志或已存在的本地归档，未开启额外GPU模型。
工程进度数据源已切至R12，五方法既有评分保留。源关键帧子集ATE不是全64帧在线ATE，
最终64帧评分仍与运行中子集评分分开。
HTTP标量接口验证不代表已经人工核验浏览器画面；本次不声称实际浏览器渲染PASS。

本包不证明任何方法性能提升，也不表明第140项已经完成或已经超过旧41/64故障位置，除非最新终态明确记录。
剩余完整研究结果以正式终态和最终评审为准。本次不重启、不释放GPU、不关机，不进入新阶段。
完整大Tensor、录像、RGB、模型权重及凭据不进入公共Review ZIP；原始证据保留在服务器或已验证的本地canonical存储。
'''
 (root/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
 (root/'REVIEW_START_HERE.md').write_text('先读FINAL_REVIEW.md。本包是R12存储I/O工程恢复：RUNNING_NOT_FINAL。285项最终科学结果尚未完成。\n',encoding='utf-8')
 patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
  re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
  re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
 rows=[]
 for p in sorted(root.rglob('*')):
  if not p.is_file():continue
  data=p.read_bytes()
  if any(pattern.search(data) for pattern in patterns):raise ValueError('Secret scan blocked '+str(p))
  rows.append(dict(path=p.relative_to(root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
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
  members=len(rows)+1,internal_sha256=len(rows),crc_pass=True,scientific_experiment_status='RUNNING_NOT_FINAL',successful_runs=progress['successful_runs'],
  reused_complete=134,reused_initialization_failed=5,historical_successes_recomputed=0,Linux_CPU_tests=123)
 (BASE/'deliveries/PACKAGE_VERIFICATION.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
 (BASE/'deliveries'/(ZIP+'.sha256')).write_text(meta['sha256']+'  '+ZIP+'\n',encoding='utf-8')
 print(json.dumps(meta,indent=2))

if __name__=='__main__':main()
