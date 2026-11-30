"""Reuse the audited local runner and delivery machinery in an isolated study."""
import pathlib
import shutil

ROOT=pathlib.Path(__file__).resolve().parent
OLD=ROOT.parent/'GameCam-VO-VDA-CAUSAL-PILOT-20261130-R2'
for name in ['common.py','run_wsl.py','ba_observer.py','run_native.py','score_cpu.py','build_delivery.py','publish_review.py']:
    target=ROOT/name
    if target.exists():raise RuntimeError('Preserve existing source '+name)
    shutil.copyfile(OLD/name,target)

path=ROOT/'common.py'
path.write_text(path.read_text(encoding='utf-8').replace('VDA single-vs-causal','MoGe-2 common-support'),encoding='utf-8')
path=ROOT/'run_native.py'
text=path.read_text(encoding='utf-8').replace('VDA','derived MoGe/control')
start=text.index('        if value.shape!=(360,640)')
end=text.index('        reads.append',start)
text=text[:start]+'''        from prior_contract import validate_input
        support=None
        if prior is not None:
            with np.load(path,allow_pickle=False) as data:support=data['support'].copy()
        validate_input(value,support)
'''+text[end:]
path.write_text(text,encoding='utf-8')

path=ROOT/'score_cpu.py'
text=path.read_text(encoding='utf-8')
for a,b in [('VDA_SINGLE','BASE_COMMON'),('VDA_STREAM','MOGE_COMMON'),('stream','moge'),('single','masked')]:text=text.replace(a,b)
path.write_text(text,encoding='utf-8')

path=ROOT/'build_delivery.py'
text=path.read_text(encoding='utf-8').replace('GAMECAM_VDA_CAUSAL_PRIOR_PILOT','GAMECAM_MOGE2_PRIOR_PILOT').replace('Dense VDA model prediction','Dense MoGe/control prediction')
start=text.index("    old=ROOT.parent/")
end=text.index("    write(expanded/'LOCAL_DENSE",start)
text=text[:start]+text[end:]
text=text.replace("['vda','native']","['moge','utils3d','native','native_day']")
text=text.replace("rglob('RECEIPT.json')","rglob('*RECEIPT.json')")
start=text.index("    (expanded/'REPRODUCE.md').write_text(")
end=text.index('    rows=[]',start)
text=text[:start]+'''    (expanded/'REPRODUCE.md').write_text('''+repr('''# 复核说明

先读 FINAL_REVIEW.md 和 PROTOCOL.json。BASE 是完整原生 Metric3D；BASE_COMMON 与 MOGE_COMMON 使用逐像素完全相同的共同有效区域。MoGe 的 mask 只是有效几何掩码。

原始未掩码深度、官方掩码深度、掩码和派生输入，以及完整地图/U 状态保留本地，身份见 LOCAL_DENSE_EVIDENCE_MANIFEST.json。原始 ZIP 包含所有轨迹、在线前缀、BASE 前端地图、其他地图的位姿派生文件、代码、逐 BA 日志、评分与审计。Git 树展开文本；二进制证据包含在 ZIP。

原始 RGB、GT 相机文件、模型权重、环境与 CUDA 二进制不分发。原件不覆写。复算需要 INPUT_LOCK 中的只读资产与单独 CPU GT 评分。复现必须新目录和新锁，不能删除 one-shot 标记重跑。

CAUSAL_EMITTED_COMMON_KF 是在线主指标；OFFLINE_FINAL64 包含 Final BA/Filler，必须单独解释。深度预测与跟踪分开运行，缓存辅助耗时不是端到端实时速度。仅本地单种子开发实验。
''')+''',encoding='utf-8')
'''+text[end:]
path.write_text(text,encoding='utf-8')

path=ROOT/'publish_review.py'
text=path.read_text(encoding='utf-8').replace('vda-causal-prior-pilot','moge2-prior-pilot').replace('reused_scoped_vda','reused_scoped_moge')
text=text.replace('Metric VDA single-vs-causal prior pilot','MoGe-2 common-support depth-prior pilot')
text=text.replace('12/12 R2 conditions completed;causal VDA ','12/12 conditions completed;MoGe-2 ')
text=text.replace('One pre-tracking adapter interruption retained.','No failed scientific conditions omitted.')
text=text.replace('metric VDA single-vs-causal12-condition pilot','MoGe-2 common-support12-condition pilot')
path.write_text(text,encoding='utf-8')
print('REUSED_TEMPLATES_READY')
