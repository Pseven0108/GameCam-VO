"""Build a Chinese evidence report from sealed outcomes,not hand-entered scores."""
import csv
import numpy as np
from common import ROOT,plan,read,write,sha


def main():
    p=plan();s=read(ROOT/'results/SCORING_COMPLETE.json');audit=read(ROOT/'results/PRIOR_AUDIT_COMPLETE.json')
    with (ROOT/'results/ALL_METRICS.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    key='adjacent_common_kf_raw_translation_rmse'
    def fmt(value):return f'{float(value):.6f}' if value not in [None,'','None'] else 'N/A'
    lines=['# MoGe-2 深度先验：共同有效区域控制实验','',
      '2026-11-30；VIPER Train 四个既有64帧窗口，seed43，12个本地开发条件。',
      '',f'**12/12 跟踪条件完成；预设探索门槛：{"通过" if s["exploratory_gate_passed"] else "未通过"}。**',
      '',f'MoGe-2 在线局部平移优于同区域原版 {sum(r["moge_beats_masked"] for r in s["comparisons"])}/4，且不差于完整原版 {sum(r["moge_not_worse_base"] for r in s["comparisons"])}/4。超过10%的局部/形状退化窗口数：{sum(r["severe_degradation"] for r in s["comparisons"])}。',
      '', '## 比较含义','',
      '- BASE：原版 Metric3D 深度，保留原生零值。',
      '- BASE_COMMON：原版数值，限制在共同有效区域。',
      '- MOGE_COMMON：MoGe-2 数值，限制在完全相同的共同有效区域。',
      '', '共同区域=MoGe 官方几何有效掩码∩MoGe有限正深度∩原版有限正深度。B/C 区域外统一+inf，经原生 DepthVideo 倒数变成零深度约束。掩码不是动态物体分割或置信概率。MoGe 与 BASE_COMMON 比较识别共同区域内深度数值效果；BASE_COMMON 与 BASE 比较识别区域限制效果。初始化、优化和后续状态都可能受到影响。',
      '', '## 在线主结果','',
      '数值越小越好。每个窗口使用三组共同的真实已输出关键帧；相邻共同关键帧的间隔和数量在 COMMON_TIMESTAMPS 中。平移为 VIPER 原始游戏坐标单位，非物理米。在线位姿在实际输出时冻结，初始化有延迟，Final BA/Filler 没有进入此表。',
      '', '|环境|方法|共同点数|局部平移 RMSE|局部旋转 RMSE(°)|SE3 ATE|Sim3 ATE|',
      '|---|---|---:|---:|---:|---:|---:|']
    for r in rows:
        if r['stage']=='CAUSAL_EMITTED_COMMON_KF':lines.append('|'+ '|'.join([r['environment'],r['arm'],r['points'],fmt(r[key]),fmt(r['adjacent_common_kf_raw_rotation_rmse_deg']),fmt(r['ate_se3_rmse']),fmt(r['ate_sim3_rmse'])])+'|')
    lines+=['','## 共同区域控制的效果','', '|环境|MoGe相对同区域原版：局部平移变化|MoGe相对完整原版：局部平移变化|MoGe/同区域原版 Sim3|MoGe/完整原版 Sim3|>10%退化|', '|---|---:|---:|---:|---:|---|']
    for r in s['comparisons']:
        lines.append(f'|{r["environment"]}|{100*(r["local_ratio_moge_vs_masked"]-1):+.2f}%|{100*(r["local_ratio_moge_vs_base"]-1):+.2f}%|{r["shape_ratio_moge_vs_masked"]:.4f}|{r["shape_ratio_moge_vs_base"]:.4f}|{r["severe_degradation"]}|')
    lines+=['','## 离线 Final BA + Filler 全64帧','', '此表经过序列末尾优化，与在线主表分开解释。', '', '|环境|方法|Sim3 ATE|SE3 ATE|原始 RPE1平移|原始 RPE15平移|路径比|','|---|---|---:|---:|---:|---:|---:|']
    for r in rows:
        if r['stage']=='OFFLINE_FINAL64':lines.append('|'+ '|'.join([r['environment'],r['arm'],fmt(r['ate_sim3_rmse']),fmt(r['ate_se3_rmse']),fmt(r['raw_rpe1_translation_rmse']),fmt(r['raw_rpe15_translation_rmse']),fmt(r['raw_path_ratio'])])+'|')
    lines+=['','## 输入与优化审计','',
      f'- {audit["raw_frames"]}帧原始预测、{audit["derived_inputs"]}帧派生输入逐像素通过审计；B/C 全分辨率和原生3::8采样支持完全一致。有效数值逐位保持，区域外逆深度为0。',
      f'- {s["native_BA_and_prior_audits_passed"]}组通过在线封存、真实原生深度输入和逐 BA 审计；无未来深度读取，运行时不读 GT。原始数据、权重和源码哈希保持。',
      '- 采用既有冻结 DROID-W 及本地运行器，原生 U、FiT3D、UBA 和深度系数0.01保持；仅输入深度/支持变化。Final BA 的原版深度约束关闭规则照用，Filler 照用。',
      '', '|环境|平均共同区域覆盖|低分辨率约束覆盖|MoGe/原版深度中位比(诊断)|','|---|---:|---:|---:|']
    for r in audit['summary']:lines.append(f'|{r["environment"]}|{100*r["mean_common_valid_fraction"]:.2f}%|{100*r["mean_lowres_common_valid_fraction"]:.2f}%|{r["median_depth_ratio"]:.4f}|')
    receipts=[read(ROOT/'cache'/w['window']/'RAW_RECEIPT.json') for w in p['windows']]
    predictions=[r for receipt in receipts for r in receipt['frames'] if r['forward_seconds'] is not None]
    peak=max(r['peak_allocated_bytes'] for r in predictions)
    resources=[read(ROOT/'outputs'/(r['window']+'__'+r['arm']+'_seed43_001')/'COMPLETE.json') for r in p['schedule']]
    smoke=read(ROOT/'cache'/p['windows'][0]['window']/'SMOKE_RECEIPT.json')['frames'][0]
    lines+=['', '## 资源与源码复用','',
      f'- MoGe-2 官方 V2 vits-normal，resolution_level=0，已存在且哈希核验的权重；源码 revision `{p["moge_source_revision"]}`。',
      '- 官方 FP16 autocast、FP32几何；使用固定水平视场角；保留官方内部学习尺度，不加外部尺度校准。原始未掩码 Z、官方掩码 Z 与掩码全部保留。',
      f'- 单图 smoke 成功，峰值张量显存 {smoke["peak_allocated_bytes"]/1024**2:.1f} MiB；256帧包含1帧 smoke 复用。其余推理中位前向耗时 {np.median([r["forward_seconds"] for r in predictions]):.4f} 秒，峰值 {peak/1024**2:.1f} MiB。',
      f'- 跟踪最大峰值张量显存 {max(r["peak_allocated_bytes"] for r in resources)/1024**2:.1f} MiB，最大保留显存 {max(r["peak_reserved_bytes"] for r in resources)/1024**2:.1f} MiB。原版先验和FiT3D取冻结缓存，耗时不能称端到端实时。',
      '- 重用既有 VDA 受控实验的原生运行器、BA记录、共同时间戳评分、打包发布器；移除 VDA 状态和推理适配，新增 MoGe薄适配及支持边界检查。没有改求解器、安装环境或运行远端科学实验。',
      '', '## 结论边界','',
      ('该种子开发实验达到预设门槛，后续仍需另行确认多种子和长序列。' if s['exploratory_gate_passed'] else '该种子开发实验未达到预设门槛，不能将 MoGe-2 推荐为当前默认深度先验。逐窗口的获益和退化应同时保留。'),
      '', '本实验只能评价上述4个既有短窗口、此模型/分辨率/种子下的深度输入效果。未验证其他模型档位、训练、长序列泛化、绝对物理尺度或端到端实时性能。没有自动扩展实验。',
      '', '## 复核入口','',
      '[协议](PROTOCOL.json) · [在线主数据](results/ONLINE_PRIMARY.csv) · [全部指标](results/ALL_METRICS.csv) · [门槛与比较](results/SCORING_COMPLETE.json) · [支持审计](results/PRIOR_SUPPORT_AUDIT.csv) · [资源](results/RESOURCES.csv)',
      '', '完整 ZIP 包含展开文本、所有轨迹/在线前缀与可分发状态；原始稠密缓存和完整地图在本地保留并提供哈希清单。RGB、GT相机文件、模型权重、环境和CUDA二进制不分发。','']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(ROOT/'results/REPORT_RECEIPT.json',dict(status='COMPLETE',report_sha256=sha(ROOT/'FINAL_REVIEW.md')))
    print('REPORT_COMPLETE',flush=True)


if __name__=='__main__':main()
