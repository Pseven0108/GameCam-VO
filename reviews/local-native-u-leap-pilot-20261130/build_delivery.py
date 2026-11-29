"""Seal a local, credential-free review; never launch a research workload."""
import csv
import hashlib
import importlib.metadata
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
import zipfile
from pilot_utils import ROOT, DATA, CACHE, LEAP, PI3_OLD, sha, verify_lock, write

NAME='GAMECAM_LOCAL_NATIVE_U_LEAP_PILOT_REVIEW_20261130.zip'
TEXT={'.py','.md','.txt','.json','.jsonl','.csv','.log','.yaml','.yml','.cu','.cpp','.h','.cuh','.sh','.toml'}
SOURCE={'.py','.md','.yaml','.yml','.cu','.cpp','.h','.cuh','.sh','.toml','.ini','.cfg'}
SECRET=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]

def copy_file(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)

def git_identity(folder):
    def run(*args):
        p=subprocess.run(['git','-C',str(folder),*args],capture_output=True,text=True,encoding='utf-8',errors='replace')
        return p.stdout.strip() if p.returncode==0 else None
    url=run('remote','get-url','origin')
    if url and url.startswith(('https://','http://')):
        parsed=urllib.parse.urlsplit(url)
        url=urllib.parse.urlunsplit((parsed.scheme,parsed.hostname or '',parsed.path,'',''))
    return dict(path=str(folder),revision=run('rev-parse','--verify','HEAD'),
                tracked_changes=run('status','--short','--untracked-files=no'),remote=url)

def scan(path,data):
    if path.suffix.lower() in TEXT or not path.suffix:
        if any(p.search(data) for p in SECRET):raise RuntimeError('Credential-pattern match in '+str(path))
    if path.suffix=='.zip':
        import io
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            assert z.testzip() is None
            for item in z.infolist():
                if not item.is_dir():scan(pathlib.Path(item.filename),z.read(item))

def main():
    assert json.loads((ROOT/'results/scoring/COMPLETE.json').read_text())['status']=='PASS'
    lock=verify_lock()
    code=json.loads((ROOT/'EXECUTION_CODE_LOCK.json').read_text())
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in code['files'])
    write(ROOT/'results/FINAL_INPUT_INTEGRITY.json',dict(status='PASS',protected_files=len(lock['files']),
        execution_files=len(code['files']),protocol_sha256=sha(ROOT/'PROTOCOL.json'),
        input_lock_sha256=sha(ROOT/'INPUT_LOCK.json'),all_protected_inputs_unchanged=True,
        tracking_conditions_started=4,tracking_conditions_completed=4,remote_instance_connections=0))
    packages=['torch','numpy','scipy','opencv-python','omegaconf','Pillow','safetensors']
    versions={}
    for name in packages:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]=None
    write(ROOT/'results/WINDOWS_ENVIRONMENT.json',dict(python=sys.version,os=platform.platform(),packages=versions,
        CPU_scoring_CUDA_VISIBLE_DEVICES=os.environ.get('CUDA_VISIBLE_DEVICES')))
    deliveries=ROOT/'deliveries';deliveries.mkdir(exist_ok=True)
    expanded=deliveries/'expanded';expanded.mkdir(exist_ok=False)
    for src in sorted(ROOT.iterdir()):
        if src.is_file() and src.suffix in {'.py','.json','.md'}:copy_file(src,expanded/src.name)
    for part in ['candidate','predictions','results','logs']:
        for src in sorted((ROOT/part).rglob('*')):
            if src.is_file() and '__pycache__' not in src.parts:
                assert src.suffix.lower() not in {'.jpg','.jpeg','.png','.pth','.pt','.safetensors','.so','.dll','.exe'}
                copy_file(src,expanded/src.relative_to(ROOT))
    identities=[]
    sources=[('DROID-W',pathlib.Path('D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W')),
             ('LEAP-VO',LEAP),('Pi3MOS-SLAM',pathlib.Path('D:/aaa/external_models/Pi3MOS-SLAM_TASK008_FRESH'))]
    for name,folder in sources:
        identities.append(dict(name=name,**git_identity(folder)))
        for src in sorted(folder.rglob('*')):
            if not src.is_file() or '.git' in src.parts or '__pycache__' in src.parts:continue
            if src.suffix.lower() in SOURCE or src.name.lower().startswith(('license','copying')) or src.name in {'requirements.txt','CMakeLists.txt'}:
                # Do not copy third-party media, weights, raw datasets or envs.
                copy_file(src,expanded/'source_reference'/name/src.relative_to(folder))
    copy_file(DATA/'INPUT_MANIFEST.json',expanded/'source_reference/data_identity/INPUT_MANIFEST.json')
    for kind in ['depth','features']:
        copy_file(CACHE/f'{kind}_RECEIPT_064.json',expanded/'source_reference/prior_cache_receipts'/f'{kind}_RECEIPT_064.json')
    frozen=pathlib.Path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')
    for name in ['offline_eval.py','fullseq_common.py']:
        copy_file(frozen/name,expanded/'source_reference/frozen_metrics'/name)
    copy_file(pathlib.Path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml'),
              expanded/'source_reference/frozen_r2.yaml')
    for r in json.loads((ROOT/'predictions/pi3/COMPLETE.json').read_text())['rows']:
        if r['reused']:
            src=pathlib.Path(r['path'])
            assert sha(src)==r['sha256']
            copy_file(src,expanded/'predictions/pi3_reused'/src.name)
    write(expanded/'source_reference/SOURCE_IDENTITIES.json',dict(sources=identities,
        extension=json.loads((ROOT/'results/NATIVE_PREFLIGHT.json').read_text()),
        note='DROID-W has no usable Git HEAD in this exported tree; protected source-file hashes, not an inferred revision, identify it. The installed extension is reused without rebuilding.'))
    (expanded/'REPRODUCE.md').write_text('''# 复核入口

这是一次已完成的本地开发实验，全部原始输出和工程预检失败均已保留。不要直接覆盖已有输出或删除 SCHEDULE_START.json 来续跑。

CPU 复核先阅读 PROTOCOL.json、INPUT_LOCK.json、EXECUTION_CODE_LOCK.json，再核验 SHA256_MANIFEST.csv。scores.csv 是本轮四组完整轨迹的主表，单位为 VIPER 游戏单位。source_reference/frozen_metrics 中提供冻结评估器源代码。

模型/跟踪使用的原始 RGB、GT、深度/特征缓存、预训练权重和环境二进制不分发；身份和缓存收据随包提供。任何新的复现应在新目录恢复这些只读资产后，按自己的执行授权另建计划，不能复用本包的已开始调度标记或向原服务器发起任务。

LEAP 的原始派生预测在 predictions/leap。Pi3 前32张复用图在 predictions/pi3_reused，后32张在 predictions/pi3；保留的收据仍记录实际运行时的原始绝对路径。重新定位资产需要更新新运行目录的路径和锁，不能冒充原始运行。

candidate/outputs 每组的 trajectory.npz 是64帧相机到世界变换；frontend_state/keyframe_state 是关键帧状态，U 在原生优化中会反馈变化。BA_CALLS.jsonl 记录精确干预阶段。gate_samples 是预先固定调用时刻的输入快照，非按GT挑选。

CPU 24项合同检查和 GPU 9项合成公式检查不等于三种子轨迹验证。单窗口、单种子与离线未来上下文限制见 FINAL_REVIEW.md。
''',encoding='utf-8')
    files=[p for p in sorted(expanded.rglob('*')) if p.is_file()]
    rows=[]
    for path in files:
        scan(path,path.read_bytes())
        rows.append(dict(path=path.relative_to(expanded).as_posix(),bytes=path.stat().st_size,sha256=sha(path)))
    with (expanded/'SHA256_MANIFEST.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader();w.writerows(rows)
    archive=deliveries/NAME
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for path in sorted(expanded.rglob('*')):
            if path.is_file():z.write(path,path.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in rows:
            assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),
        crc_pass=True,manifest_files=len(rows),archive_entries=len(rows)+1,secret_pattern_matches=0,
        raw_data_weights_env_binaries_excluded=True,remote_instance_connections=0)
    write(deliveries/'PACKAGE_RECEIPT.json',receipt)
    (deliveries/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2))

if __name__=='__main__':main()
