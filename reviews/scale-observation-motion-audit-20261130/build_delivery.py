"""Credential-free CPU-audit review, with scalar replay data and provenance."""
import csv
import hashlib
import json
import pathlib
import re
import shutil
import zipfile
from common import ROOT,HISTORY,read,write,sha

NAME='GAMECAM_SCALE_OBSERVATION_MOTION_AUDIT_20261130.zip'
PATTERNS=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
          re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
          re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]


def copy(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,target)


def main():
    assert read(ROOT/'results/COMPLETE.json')['status']=='COMPLETE'
    assert read(ROOT/'results/SCALAR_REPLAY_CHECKS.json')['status']=='PASS'
    for row in read(ROOT/'INPUT_LOCK.json')['files']:
        if sha(row['path'])!=row['sha256']:
            raise RuntimeError('Original input modified')
    for row in read(ROOT/'EXECUTION_CODE_LOCK.json')['files']:
        if sha(ROOT/row['path'])!=row['sha256']:
            raise RuntimeError('Primary audit source modified')
    write(ROOT/'REVIEW_CODE_INVENTORY.json',dict(files=[dict(path=p.name,sha256=sha(p)) for p in sorted(ROOT.glob('*.py'))]))
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=True)
    expanded=delivery/'expanded';expanded.mkdir(exist_ok=False)
    for source in sorted(ROOT.iterdir()):
        if source.is_file() and source.suffix in {'.py','.md','.json'}:
            copy(source,expanded/source.name)
    for source in sorted((ROOT/'results').iterdir()):
        if source.is_file() and source.suffix in {'.csv','.json'}:
            copy(source,expanded/'results'/source.name)
    history=read(HISTORY/'PROTOCOL.json')
    for label,path in [('scale_math',history['reuse']['scale_math']),('scale_state',HISTORY/'scale_state.py'),
                       ('evaluation',history['reuse']['evaluation']),('observer',HISTORY/'online_controller.py'),
                       ('old_diagnostic',HISTORY/'diagnose_observation_cpu.py')]:
        source=pathlib.Path(path);copy(source,expanded/'source_reference'/label/source.name)
    for name in ['ALL_METRICS.csv','CAUSAL_PRIMARY_METRICS.csv','ZERO_CONTROL_COMMON_METRICS.csv','OBSERVATION_DIAGNOSTICS.json']:
        copy(HISTORY/'results'/name,expanded/'source_reference/original_results'/name)
    write(expanded/'source_reference/PREVIOUS_REVIEW.json',read(HISTORY/'publication_release/PUBLIC_VERIFICATION.json'))
    (expanded/'REPRODUCE.md').write_text('''# 复核入口

这是CPU审查，不是新的SLAM运行。先读FINAL_REVIEW.md、PROTOCOL.json和NEXT_BA_REPLAY_CONTRACT.md。

results/CASES.csv和POLICY_ACTIONS.csv只含派生运动充分统计A=v.v、B=v.g、C=g.g、建议尺度及标量评分；可直接复算E(s)=A*s*s-2*B*s+C。replay_checks.py不需要原始图像、GT相机文件、模型权重或GPU，即可核对1726个动作。GT依赖的上界和初始校准策略均有DIAGNOSTIC标签。

完整原始前缀重建需要INPUT_LOCK.json所列的既有本地只读资产，数据和缓存不随包分发。source_reference包含实际复用的观测、状态和指标源代码。复现应使用新目录，不覆盖封存结果。

NEXT_RETAINED_OUTPUT仅检验过去观测对原版下一次输出残差的标量指导能力；s*v不等同于真实UBA更新。本审查未执行原生同初态反事实BA，也未选定可部署门控或步长。
''',encoding='utf-8')
    files=sorted(p for p in expanded.rglob('*') if p.is_file())
    rows=[]
    for path in files:
        if path.suffix not in {'.py','.md','.json','.csv'}:
            raise RuntimeError('Unexpected asset in review')
        data=path.read_bytes()
        if any(pattern.search(data) for pattern in PATTERNS):
            raise RuntimeError('Credential pattern in review')
        rows.append(dict(path=path.relative_to(expanded).as_posix(),bytes=len(data),sha256=sha(path)))
    with (expanded/'SHA256_MANIFEST.csv').open('w',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as package:
        for path in sorted(expanded.rglob('*')):
            if path.is_file():package.write(path,path.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None
        for row in rows:
            assert hashlib.sha256(package.read(row['path'])).hexdigest()==row['sha256']
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),
        manifest_files=len(rows),archive_entries=len(rows)+1,crc_pass=True,secret_pattern_matches=0,
        raw_datasets_GT_camera_files_weights_and_binaries_excluded=True,scientific_GPU_runs=0)
    write(delivery/'PACKAGE_RECEIPT.json',receipt)
    (delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()

