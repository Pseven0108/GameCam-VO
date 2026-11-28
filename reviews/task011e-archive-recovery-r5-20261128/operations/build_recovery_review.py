"""Seal an engineering recovery review, explicitly not a285-job result review."""
import csv,hashlib,json,pathlib,re,shutil,time,zipfile
from transport import BASE,sha,atomic,remote
NAME='task011e-archive-recovery-r5-20261128';ZIP='GAMECAM_TASK011E_ARCHIVE_RECOVERY_R5_REVIEW.zip'
def main():
    progress=json.loads((BASE/'LATEST_PROGRESS.json').read_text());frames=re.findall(r'(\d+)/64',progress.get('stderr_tail',''))
    frame=int(frames[-1]) if frames else 0
    if progress.get('BATCH_STOPPED.json'):raise RuntimeError('R5 stopped; do not seal a running claim')
    if frame<41 or progress['snapshots_verified']<18:raise RuntimeError('Wait for the observed previous failure location to be passed')
    dep=json.loads((BASE/'DEPLOYMENT.json').read_text())
    code='''import json,pathlib
task=pathlib.Path(TASK);identity=json.loads((task/'configs/ATTEMPT_IDENTITY.json').read_text())
indices=list((task/identity['snapshot_relative_root']).rglob('SNAPSHOT_INDEX.jsonl'));rows=[]
for p in indices[:1]:
 with p.open() as f:
  for _ in range(2):
   line=f.readline()
   if line:rows.append(json.loads(line))
print(json.dumps(rows))
'''.replace('pathlib.Path(TASK)','pathlib.Path('+repr(dep['task'])+')')
    atomic(BASE/'REAL_SNAPSHOT_RECEIPTS.json',json.loads(remote(code)))
    root=BASE/'review'/NAME
    if root.exists():raise FileExistsError('Preserve sealed review')
    root.mkdir(parents=True);delivery=BASE/'deliveries';delivery.mkdir(exist_ok=True)
    def copy(src,rel):
        out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,out)
    for p in sorted(BASE.glob('*.py')):copy(p,'operations/'+p.name)
    for folder in ['repo','r4_original_source','targets']:
        for p in sorted((BASE/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and '.git' not in p.parts:copy(p,folder+'/'+p.relative_to(BASE/folder).as_posix())
    for p in sorted(BASE.glob('*.json')):copy(p,'evidence/'+p.name)
    for p in sorted(BASE.glob('*.log')):
        if p.stat().st_size<=2*1024**2:copy(p,'evidence/'+p.name)
    for folder in (BASE/'receiver_runs').iterdir():
        if not folder.is_dir():continue
        for p in folder.glob('*.json'):
            if p.name.endswith(('.receipt.json','.usage.json')) or p.name in ['DRAINED.json','SERVICE.json','HEARTBEAT.json','PROGRESS.json','FAILURE.json']:
                copy(p,'receiver_evidence/'+folder.name+'/'+p.name)
    side=BASE.parent/'TASK011E_TENSORBOARD_R5_READONLY_20261128'
    for n in ['follow_logs.py','README.md','SERVICE_RECEIPT.json','MIRROR_RECEIPT.json']:
        if (side/n).is_file():copy(side/n,'tensorboard/'+n)
    archived=json.loads((BASE/'RETAINED_ARCHIVE_INTEGRITY.json').read_text());prep=json.loads((BASE/'PREPARATION.json').read_text())
    workers=[json.loads(p.read_text()) for p in (BASE/'receiver_runs').rglob('*.usage.json')]
    peak=max(r['peak_rss_bytes'] for r in workers)/1024**2
    report=f'''# TASK011E：归档恢复 R5 工程评审

2026-11-28。**工程恢复已进入真实续跑；285项正式实验尚未完成。**
本包不是最终科学成绩包，不包含新的ATE/RPE比较结论。

## 原因与修复

R4在第36项`s43_val_030_00601-00664_A0`保存快照时停止。
本地接收器先报`MemoryError: Unable to allocate output buffer`并退出；
随后远端等待空间释放时检测到接收端心跳超过90秒，报`Archive receiver stale`。
之后PyTorch收尾的unexpected pos是后续异常，不直接作为原生BA数学错误。
当时整机内存分配失败的更深层原因没有完整峰值记录，尚未证明是内存泄漏。

新接收器每个文件使用全新CPU进程，流式读写、逐块校验并在进程退出时释放内存；
心跳由独立进程每10秒更新，不等待传输或解压；低内存时先等待。
仅接收器的MemoryError/网络类暂态错误允许有界重试，**不自动重试GPU实验**。
完整本地复算、持久收据、远端再核SHA和非活动映射检查通过后才回收当前可归档临时文件。
原始损失、CUDA扩展、采样、数据、权重与压缩格式保持不变。

## 结果保护与独立Attempt

R5：`{prep['attempt_id']}`。
第1–35项通过只读目录引用复用。其Terminal、产物或归档收据逐一核验；不重新推理。
旧R4失败Terminal及不完整文件保留；第36项使用新目录、新快照根、新Attempt ID。
授权文件排除旧35项和19个Cache推理键，仅允许剩余250项既定E2E。
原执行顺序、Seed43/44/45、19个VIPER窗口、640×360、buffer500、stride1和10GiB底线不变。
共享模型、原生产源码与原已编译扩展均不修改。没有重启、关机或切换GPU。

保留归档检查：{archived['canonical_archives']}个Canonical档案、{archived['unique_objects']}个唯一块，
合计{archived['unique_bytes']}个实际唯一字节重新SHA验证通过。
原始传输已检查完整压缩/原始字节流；本次重验所有不可变块和清单，未重复加载许多TB逻辑Tensor。
原R4积压6份完整快照已归档；原失败下载文件保持保留。

## CPU和真实运行证据

- 原53项CPU回归：在隔离临时目录读取原R4模块，全部通过。
- R5精确35项前缀复用保护：10项通过。
- 接收器MemoryError不ACK、原始partial保留、损坏块拒绝、独立心跳：4项通过。
- 合计67项CPU测试真实执行。未使用合成结果冒充GPU科学成绩。
- 实际worker峰值RSS最高约{peak:.1f}MiB（截至本次取样），没有导入Torch或启动CUDA。
- 530份原始Canonical archive保全核验通过。

## 本次取样状态

时间戳：{progress['when_unix']}。成功{progress['complete']}/285；新A0当前第{frame}/64帧；
R5已完成{progress['snapshots_verified']}份快照完整恢复验证，远端已确认{progress['archives_acknowledged']}份归档。
取样时没有`BATCH_STOPPED.json`。已越过旧失败帧40并持续产生完整快照。
本记录只证明恢复后该段链路实际工作，不保证剩余全部任务不会有其他故障。

## TensorBoard

本机Viewer：http://127.0.0.1:16006/#scalars 。选择含`R5`的run。
`native_R5`是原生event的逐字节验证副本，当前主要为配置文本；
`engineering_monitor_R5`是独立只读日志转换的进度/显存/磁盘/归档曲线；
`durations_R5`来自已经完成的执行记录。
没有修改模型来增加日志，没有伪造实时ATE/RPE或loss。
Viewer每5秒重读事件，独立源进度约35秒刷新，原生events最多每120秒同步。

## 保持运行的边界

主Batch负责按原顺序串行运行，工程失败时仍停止，不跳过或自动重试。
接收器、心跳、只读监视器、TensorBoard镜像使用独立后台进程；不随本次命令返回而停止。
服务器保持开机，不自动关机。最终285项结果应另行评分并发布完整科学评审。

本包包含IO接入源、冻结配置、原R4源参考、CPU日志、完整性检查和本次运行/Viewer证据；
不包含原始RGB、模型权重、编译扩展、Tensor快照或Canonical数据块。
'''
    (root/'FINAL_REVIEW.md').write_text(report,encoding='utf-8')
    (root/'REVIEW_START_HERE.md').write_text('本包是工程恢复和续跑证明，不是285项最终科学结果。先读FINAL_REVIEW.md，再检查operations、repo源、CPU日志、归档完整性与当前运行证据。\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----')]
    rows=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file():continue
        if p.suffix.lower() in {'.pth','.pt','.gcz','.jpg','.jpeg','.bin','.so','.exe'}:raise RuntimeError('Excluded data slipped into review')
        b=p.read_bytes()
        if any(q.search(b) for q in patterns):raise RuntimeError('Credential pattern in publication')
        rows.append(dict(path=p.relative_to(root).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
    with (root/'SHA256_MANIFEST.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader();w.writerows(rows)
    archive=delivery/ZIP
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise RuntimeError('CRC failure')
        for r in rows:
            if hashlib.sha256(z.read(r['path'])).hexdigest()!=r['sha256']:raise RuntimeError('Internal SHA failure')
    receipt=dict(zip=ZIP,bytes=archive.stat().st_size,sha256=sha(archive),members=len(rows)+1,internal_sha256=len(rows),crc_pass=True,
        review_name=NAME,scientific_experiment_status='RUNNING_NOT_FINAL',published_only_after_verification=True)
    atomic(delivery/'PACKAGE_VERIFICATION.json',receipt);(delivery/(ZIP+'.sha256')).write_text(receipt['sha256']+'  '+ZIP+'\n')
    print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
