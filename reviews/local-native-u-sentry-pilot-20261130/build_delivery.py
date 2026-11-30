"""Complete review evidence, excluding raw datasets, checkpoints and binaries."""
import csv,hashlib,re,shutil,zipfile,sys,platform,importlib.metadata
from sentry_utils import *
NAME='GAMECAM_LOCAL_NATIVE_U_SENTRY_PILOT_REVIEW_20261130.zip'
SUFFIX={'.py','.md','.yaml','.yml','.cu','.cpp','.h','.cuh','.sh','.toml','.ini','.cfg'}
TEXT=SUFFIX|{'.json','.jsonl','.csv','.log','.txt'}
SECRET=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
def copy(a,b):b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,b)
def main():
    assert (ROOT/'FINAL_REVIEW.md').exists()
    assert (ROOT/'SCHEDULE_COMPLETE.json').exists() or (ROOT/'SCHEDULE_STOPPED.json').exists()
    verify_lock(execution=(ROOT/'EXECUTION_CODE_LOCK.json').exists())
    count=len(read(ROOT/'RUN_OUTCOMES.json')) if (ROOT/'RUN_OUTCOMES.json').exists() else 0
    if count:assert read(ROOT/'results/scoring/COMPLETE.json')['scored']==count
    versions={}
    for n in ['torch','torchvision','numpy','scipy','opencv-python','requests','hydra-core','omegaconf']:
        try:versions[n]=importlib.metadata.version(n)
        except importlib.metadata.PackageNotFoundError:versions[n]=None
    write(ROOT/'results/WINDOWS_ENVIRONMENT.json',dict(python=sys.version,os=platform.platform(),packages=versions))
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=True);expanded=delivery/'expanded';expanded.mkdir(exist_ok=False)
    for f in ROOT.iterdir():
        if f.is_file() and f.suffix in {'.py','.json','.md'}:copy(f,expanded/f.name)
    for name in ['candidate','predictions','results','logs']:
        for f in sorted((ROOT/name).rglob('*')):
            if not f.is_file() or '__pycache__' in f.parts:continue
            assert f.suffix.lower() not in {'.jpg','.jpeg','.png','.pt','.pth','.safetensors','.dll','.so','.exe'}
            copy(f,expanded/f.relative_to(ROOT))
    for name,folder in [('DROID-W',path('D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W')),('SENTRY',ROOT/'upstream/SENTRY')]:
        for f in sorted(folder.rglob('*')):
            if not f.is_file() or '.git' in f.parts or '__pycache__' in f.parts:continue
            if f.suffix.lower() in SUFFIX or f.name.lower().startswith(('license','copying','notice')) or f.name in {'requirements.txt','CMakeLists.txt'}:
                copy(f,expanded/'source_reference'/name/f.relative_to(folder))
    for w in plan()['windows']:
        copy(path(w['data'])/'INPUT_MANIFEST.json',expanded/'source_reference/data_identity'/w['window']/'INPUT_MANIFEST.json')
        for k in ['features','depth']:copy(path(w['cache'])/f'{k}_RECEIPT_064.json',expanded/'source_reference/prior_receipts'/w['window']/f'{k}_RECEIPT_064.json')
    metric=path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')
    for n in ['offline_eval.py','fullseq_common.py']:copy(metric/n,expanded/'source_reference/frozen_metrics'/n)
    (expanded/'REPRODUCE.md').write_text('''# 证据复核入口

先阅读FINAL_REVIEW.md和PROTOCOL.json。该包记录有限授权的本地可信历史试验，不授权重跑、扩展模块或启动远端任务。停止标记和所有已开始输出须保留。

INPUT_LOCK保护共享资产身份；INFERENCE_CODE_LOCK记录掩码生成代码；EXECUTION_CODE_LOCK记录科学轨迹执行代码与实际共享对象缓存。results含CPU/GPU准入、覆盖门槛与评分，candidate/outputs含所有已运行轨迹、原生状态、入口改权快照与逐次BA记录。predictions含同批共享对象分割、逐帧因果回溯诊断与明确可信标记。

原始RGB/GT、基础深度与FiT3D缓存、模型权重、环境二进制及凭据不分发。原始资产由输入清单和缓存收据确认，权重来源和SHA在results/SOURCE.json。恢复资产须在新目录另行建立协议，不覆盖已封存输出。

SHA256_MANIFEST.csv逐项列出完整ZIP的文件身份。公开Git树展开文本证据；大型派生NPZ/NPY保留在完整Release ZIP，EXPANDED_CONTENTS.json说明Git树省略项。不把文本目录当作全部数值数据。
''',encoding='utf-8')
    rows=[]
    for f in sorted(expanded.rglob('*')):
        if not f.is_file():continue
        if f.suffix.lower() in TEXT or not f.suffix:
            assert not any(p.search(f.read_bytes()) for p in SECRET),'Credential pattern '+str(f)
        rows.append(dict(path=f.relative_to(expanded).as_posix(),bytes=f.stat().st_size,sha256=sha(f)))
    with (expanded/'SHA256_MANIFEST.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader();w.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for f in sorted(expanded.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for r in rows:assert hashlib.sha256(z.read(r['path'])).hexdigest()==r['sha256']
    assert archive.stat().st_size<2*1024**3
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),crc_pass=True,
        manifest_files=len(rows),archive_entries=len(rows)+1,completed_trajectories=count,secret_pattern_matches=0,raw_data_weights_env_binaries_excluded=True,remote_instance_connections=0)
    write(delivery/'PACKAGE_RECEIPT.json',receipt);(delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2),flush=True)
if __name__=='__main__':main()
