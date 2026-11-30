"""Seal complete derived evidence, excluding original datasets and weights."""
import csv,hashlib,importlib.metadata,platform,re,shutil,sys,zipfile
from dcs_utils import *
NAME='GAMECAM_LOCAL_NATIVE_U_DCS_PILOT_REVIEW_20261130.zip'
SOURCE_SUFFIX={'.py','.md','.yaml','.yml','.cu','.cpp','.h','.cuh','.sh','.toml','.ini','.cfg'}
TEXT_SUFFIX=SOURCE_SUFFIX|{'.json','.jsonl','.csv','.log','.txt'}
SECRET=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
def copy(src,dst):dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
def main():
    scored=read(ROOT/'results/scoring/COMPLETE.json')['scored'];assert scored>0
    assert read(ROOT/'results/scoring/SNAPSHOT_AUDIT_SUPPLEMENT.json')['status']=='PASS_WITH_RECORDED_PRECISION_LIMIT'
    verify_lock(execution=True)
    for row in read(ROOT/'SCORING_CODE_LOCK.json')['files']:assert sha(ROOT/row['path'])==row['sha256']
    for row in read(ROOT/'SCORING_SUPPLEMENT_CODE_LOCK.json')['files']:assert sha(ROOT/row['path'])==row['sha256']
    write(ROOT/'results/WINDOWS_ENVIRONMENT.json',dict(python=sys.version,platform=platform.platform(),packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata.get('Name')}))
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=True);expanded=delivery/'expanded';expanded.mkdir(exist_ok=False)
    for p in ROOT.iterdir():
        if p.is_file() and p.suffix in {'.py','.json','.md'}:copy(p,expanded/p.name)
    for name in ['candidate','results','logs']:
        for p in sorted((ROOT/name).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:continue
            assert p.suffix.lower() not in {'.jpg','.jpeg','.pth','.pt','.safetensors','.so','.dll','.exe'}
            copy(p,expanded/p.relative_to(ROOT))
    for p in sorted(path(SOURCE_WIN).rglob('*')):
        if not p.is_file() or '.git' in p.parts or '__pycache__' in p.parts:continue
        if p.suffix.lower() in SOURCE_SUFFIX or p.name.lower().startswith(('license','copying')) or p.name in {'requirements.txt','CMakeLists.txt'}:copy(p,expanded/'source_reference/DROID-W'/p.relative_to(path(SOURCE_WIN)))
    for w in plan()['windows']:
        copy(path(w['data'])/'INPUT_MANIFEST.json',expanded/'source_reference/data_identity'/w['window']/'INPUT_MANIFEST.json')
        for kind in ['depth','features']:copy(path(w['cache'])/f'{kind}_RECEIPT_064.json',expanded/'source_reference/prior_receipts'/w['window']/f'{kind}_RECEIPT_064.json')
    for name in ['offline_eval.py','fullseq_common.py']:copy(path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')/name,expanded/'source_reference/frozen_metrics'/name)
    copy(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml'),expanded/'source_reference/frozen_r2.yaml')
    write(expanded/'source_reference/SOURCE_IDENTITIES.json',dict(DROID_W_exported_source_tree=SOURCE_WIN,identity='Per-file INPUT_LOCK hashes; no inferred Git HEAD',native_extension=read(ROOT/'results/NATIVE_PREFLIGHT.json'),native_extension_rebuilt=False))
    (expanded/'REPRODUCE.md').write_text(f'''# 复核入口

本包包含本地原生U＋DCS式外层重加权实验的全部已完成证据：{scored}条完整64帧轨迹。先阅读FINAL_REVIEW.md、PROTOCOL.json、APPROVED_PROPOSAL.json与锁文件。不得覆盖已封存输出或将本包视为新实验授权。

四组为原生U、同种子原生U重复、空间DCS缩放及等总几何权重整体缩放。原生U模型和在线更新保留；外部系数只在初始化后的局部BA入口生效。DCS尺度为1 BA像素，下限0.1，当前与过去状态可用，无新增模型或权重。一次后端调用内系数冻结，下次重新计算，未增加求解次数。

完整轨迹、关键帧状态、初始仿射参数、BA日志与固定时刻入口快照位于candidate/outputs；results/scoring包含逐种子绝对指标、配对变化、独立快照审计和冻结评价器交叉校验。指标中的平移单位为VIPER游戏单位，不宣称米。

原始RGB、GT、Metric3D和FiT3D先验缓存、模型权重及环境二进制不分发；提供身份清单与缓存收据。扩展源码仅参考，原生共享扩展未更换。新复现应在独立目录恢复相同资产和环境后重新锁定协议。

公开Git树提供文本报告、代码、日志、CSV及源代码参考；完整Release ZIP还包含全部派生NPZ/NPY和事件数据。EXPANDED_CONTENTS.json列出Git视图省略的派生数值资产。SHA256_MANIFEST.csv覆盖交付文件身份。

四个窗口已经参与开发；种子和重复基线不构成独立场景或显著性证据。等总权重只控制各自BA入口的标量质量，不隔离反馈因果；没有像素真实误差校准实验。本轮远端3090连接次数0。
''',encoding='utf-8')
    rows=[]
    for p in sorted(expanded.rglob('*')):
        if not p.is_file():continue
        if p.suffix.lower() in TEXT_SUFFIX or not p.suffix:assert not any(pattern.search(p.read_bytes()) for pattern in SECRET),'Credential pattern in '+str(p)
        rows.append(dict(path=p.relative_to(expanded).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    with (expanded/'SHA256_MANIFEST.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for p in sorted(expanded.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in rows:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    receipt=dict(status='SEALED',archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),crc_pass=True,manifest_files=len(rows),archive_entries=len(rows)+1,secret_pattern_matches=0,raw_data_weights_env_binaries_excluded=True,remote_instance_connections=0)
    write(delivery/'PACKAGE_RECEIPT.json',receipt)
    (delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(receipt,indent=2),flush=True)
if __name__=='__main__':main()
