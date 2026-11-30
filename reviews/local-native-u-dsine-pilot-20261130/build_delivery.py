"""Seal all derived evidence; exclude raw RGB/GT, pretrained weights and envs."""
import csv,hashlib,importlib.metadata,platform,re,shutil,sys,zipfile
from dsine_utils import *
NAME='GAMECAM_LOCAL_NATIVE_U_DSINE_PILOT_REVIEW_20261130.zip'
SOURCE_SUFFIX={'.py','.md','.yaml','.yml','.cu','.cpp','.h','.cuh','.sh','.toml','.ini','.cfg','.txt'}
TEXT_SUFFIX=SOURCE_SUFFIX|{'.json','.jsonl','.csv','.log'}
SECRET=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
def copy(src,dst):dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
def main():
    assert (ROOT/'FINAL_REVIEW.md').exists() and (ROOT/'POST_CPU_COMPLETE.json').exists()
    assert read(ROOT/'results/scoring/SNAPSHOT_AUDIT.json')['status']=='PASS'
    verify_lock(execution=True)
    for r in read(ROOT/'SCORING_CODE_LOCK.json')['files']:assert sha(ROOT/r['path'])==r['sha256']
    for r in read(ROOT/'NORMAL_CACHE_LOCK.json')['files']:assert sha(ROOT/r['path'])==r['sha256']
    write(ROOT/'results/WINDOWS_ENVIRONMENT.json',dict(python=sys.version,platform=platform.platform(),packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata.get('Name')},
        isolated_addition=dict(name='geffnet',version='1.0.2',wheel_sha256=sha(ROOT/'assets/geffnet-1.0.2-py3-none-any.whl'),location='Task-only toolchain/deps',shared_environment_modified=False)))
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=True);expanded=delivery/'expanded';expanded.mkdir(exist_ok=False)
    for f in ROOT.iterdir():
        if f.is_file() and f.suffix in {'.py','.json','.md'}:copy(f,expanded/f.name)
    for name in ['candidate','results','logs']:
        for f in sorted((ROOT/name).rglob('*')):
            if not f.is_file() or '__pycache__' in f.parts:continue
            assert f.suffix.lower() not in {'.jpg','.jpeg','.pth','.pt','.safetensors','.so','.dll','.exe'}
            copy(f,expanded/f.relative_to(ROOT))
    for src,name in [(path(SOURCE_WIN),'DROID-W'),(ROOT/'reference/DSINE','DSINE')]:
        for f in sorted(src.rglob('*')):
            if not f.is_file() or '.git' in f.parts or '__pycache__' in f.parts:continue
            if f.suffix.lower() in SOURCE_SUFFIX or f.name.lower().startswith(('license','copying')):
                copy(f,expanded/'source_reference'/name/f.relative_to(src))
    for w in plan()['windows']:
        copy(path(w['data'])/'INPUT_MANIFEST.json',expanded/'source_reference/data_identity'/w['window']/'INPUT_MANIFEST.json')
        for kind in ['depth','features']:copy(path(w['cache'])/f'{kind}_RECEIPT_064.json',expanded/'source_reference/prior_receipts'/w['window']/f'{kind}_RECEIPT_064.json')
    for name in ['offline_eval.py','fullseq_common.py']:copy(path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')/name,expanded/'source_reference/frozen_metrics'/name)
    copy(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml'),expanded/'source_reference/frozen_r2.yaml')
    (expanded/'REPRODUCE.md').write_text('''# 复核入口

先阅读FINAL_REVIEW.md、PROTOCOL.json与锁文件。本包是已批准首阶段的16条本地轨迹证据，不授权后续种子、训练或远端实验。

四组为BASE_U_1、BASE_U_2、NORMAL_U、UNIFORM_U；四环境各64帧，seed43。原生U保留，DSINE法线角度只缩放初始化后的局部BA几何观测权重，系数下限0.5，10°到30°线性下降。等总量对照匹配各自BA入口的有效几何质量。

candidate/cache含全部256帧浮点预测法线及收据；candidate/outputs含轨迹、关键帧/U/仿射状态、BA日志和入口快照。results/scoring含绝对指标、配对比较、冻结评分器复核、独立数值审计与风险代理诊断。风险代理是GT位姿下极线违背，不能当作真实深度误差、动态GT或概率校准。

原始RGB、GT、Metric3D/FiT3D缓存、预训练权重、环境二进制不分发。保留输入身份与先验缓存收据；官方DSINE代码与权重身份见results/DSINE_SOURCE.json。依赖新增仅为任务目录内geffnet1.0.2。新复现需在独立目录准备同一资产和环境后重新锁定。

代码入口：prepare_inputs.py、test_cpu.py、freeze_execution.py、run_experiment.py、post_run_cpu.py、make_review.py。既有路径与输出已封存，不可覆盖。原生CUDA扩展未编译或替换。

完整Release ZIP包含全部派生数值文件。Git树展开报告、代码、统计和日志，二进制派生文件清单由EXPANDED_CONTENTS.json指向完整ZIP。SHA256_MANIFEST.csv记录身份；公开ZIP须校验哈希和CRC。
''',encoding='utf-8')
    rows=[]
    for f in sorted(expanded.rglob('*')):
        if not f.is_file():continue
        if f.suffix.lower() in TEXT_SUFFIX or not f.suffix:assert not any(s.search(f.read_bytes()) for s in SECRET),'Credential pattern in '+str(f)
        rows.append(dict(path=f.relative_to(expanded).as_posix(),bytes=f.stat().st_size,sha256=sha(f)))
    with (expanded/'SHA256_MANIFEST.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for f in sorted(expanded.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in rows:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),crc_pass=True,manifest_files=len(rows),archive_entries=len(rows)+1,
        secret_pattern_matches=0,raw_data_weights_env_binaries_excluded=True,remote_instance_connections=0)
    write(delivery/'PACKAGE_RECEIPT.json',receipt)
    (delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2),flush=True)
if __name__=='__main__':main()
