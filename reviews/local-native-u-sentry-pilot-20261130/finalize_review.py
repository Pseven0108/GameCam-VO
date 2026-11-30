"""Clarify gate closure and identity interventions without rescoring data."""
from sentry_utils import *
def main():
    assert read(ROOT/'SCHEDULE_STOPPED.json')['status']=='STOP_INSUFFICIENT_INTERVENTION'
    s=read(ROOT/'results/scoring/scores.json');d=read(ROOT/'results/MECHANISM_DIAGNOSIS.json')
    assert s['decision']['completed']==16 and s['decision']['seeds']==[43]
    masks=read(ROOT/'results/MASK_COVERAGE_GATE.json')
    rows=s['scores'];diag={r['environment']:r for r in d['windows']}
    lines=['# 原生U＋SENTRY式可信对象历史：本地四环境实验','',
      '**结论：首批16条完整轨迹完成后，因实际干预覆盖不足，按预设停止；没有启动剩余32条。当前未建立轨迹收益证据，不升级默认方案。**','',
      '2026-11-30，Asia/Shanghai。本轮只运行本地CPU和RTX5060，远端3090连接次数0。四环境各64帧、seed43、四组，共16条，全部一次完成。','',
      '## 为什么没有运行到48条','',
      '方案先用seed43的16条做工程与实际改权覆盖准入，不读取GT；要求至少3/4窗口的可信组改变≥0.1%的受控BA边像素访问。只有Day和Rain满足，因此在读取GT前关闭队列。停止决定不是根据ATE作出，也没有改阈值、重跑或替换场景。','',
      '| 环境 | 平均可信掩码网格覆盖 | 实际改权访问比例 | 原因 |','|---|---:|---:|---|']
    gate=read(ROOT/'results/SEED43_ENGINEERING_GATE.json')
    reason={'Day':'正常产生历史修正','Night':'可用历史中位数均为1，选中像素的修正为恒等','Rain':'对象历史中位数为1，仅少数当前像素被向上修正','Snow':'历史最大只有2条，未达到3条准入要求'}
    for w,g in zip(masks['windows'],gate['checks']):lines.append(f"| {w['environment']} | {100*w['mean_trusted_grid_area']:.3f}% | {100*g['fraction']:.6f}% | {reason[w['environment']]} |")
    lines+=['','掩码覆盖是每帧BA网格的唯一位置比例；实际改权是局部BA中重复的边像素访问比例，二者分母不同。高掩码覆盖不代表U修正生效，更不代表动态识别准确率。','',
      '## 单种子轨迹结果','',
      'ATE越低越好，单位为VIPER游戏坐标单位，不宣称米。负的相对变化表示改善。每条完整64帧只拟合一次全局Sim3，RPE共用该尺度。','',
      '| 环境 | 原生U ATE | 普通历史 ATE | 可信历史 ATE | 等总权重 ATE | 可信相对原生 |','|---|---:|---:|---:|---:|---:|']
    for w in plan()['windows']:
        rr={r['arm']:r for r in rows if r['window']==w['window']};pair=next(r for r in s['paired'] if r['window']==w['window'] and r['arm']=='TRUSTED_HISTORY_U')
        vals=[rr[a]['ate_sim3_rmse'] for a in plan()['arms']]
        lines.append('| '+w['environment']+' | '+' | '.join(f'{v:.6f}' for v in vals)+f" | {pair['ATE_change_percent']:+.3f}% |")
    lines+=['',f"四窗口等权的可信历史ATE配对变化为 **{s['decision']['ATE_change_percent']:+.6f}%**，RPE15平移变化为 **{s['decision']['RPE15T_change_percent']:+.6f}%**。这是seed43的描述性点估计，包含两个零干预窗口的运行差异，不是可信历史的纯因果效应。",'',
      '**Night和Snow的普通历史、可信历史及等总权重三组，所有受控调用均未实际改动观测权重。** Night可信组119/119、Snow可信组40/40调用走恒等透传。它们的ATE变化不能归功于模块。现有单种子、独立运行差异不能进一步区分CUDA数值波动、执行时序或其他未隔离因素。','',
      'Day有真实改权但ATE变化+0.15%；Rain有小范围增权，ATE变化−1.76%。这些点估计不支持稳定收益或空间选择机制成立。','',
      '可信组相对普通历史和等总权重的四窗口配对ATE平均变化分别为−0.593%和−1.861%，同样包含零干预窗口，不能作为可信历史优越性的证据。','',
      '原计划的三种子精度门槛未进入正式评价：seed44/45未运行，无法判断至少2/3种子改善或稳定性。results/scoring/DEVELOPMENT_GATE.json保留冻结程序对已有数据的形式检查字段，不把其中布尔值解释为三种子结论。','',
      '## 零干预原因与资源','',
      'Night：两对象的所有已保存原生UBA历史中位数均为1。虽然有2446次对象历史读取/应用分支访问，空间修正始终为恒等，实际改权0。其可信组原始路径长度比为'+f"{diag['Night']['raw_path_ratio']:.6f}"+'，压缩问题仍在。','',
      'Snow：初始化后局部BA仅40次，从RGB窗口相对索引36开始；在既定可用时间、遮挡、源时间和8帧有效期条件下，最多取得2条更早历史。准入需要3条，因此全部返回原生U。这说明当前历史合同与该窗口关键帧密度不匹配，不是分割缓存覆盖不足。','',
      f"分割缓存896条对象帧记录，总耗时{masks['seconds']:.2f}秒，峰值张量显存{masks['peak_allocated_bytes']/1024**2:.1f}MiB。16条DROID的最大峰值张量显存为{max(r['peak_allocated_MiB'] for r in rows):.1f}MiB。预计算与DROID分进程串行，不能据此宣称系统实时。",'',
      'CPU掩码准入13项、历史接线准入22项通过；896条对象帧证据重建精确一致。全部16条指标与冻结评价器交叉核验，主指标及RPE1/15/60差异<1e−9；所有四组初始仿射头一致，Final BA前后U逐元素一致，1396个保护文件哈希未变。','',
      '## 本轮判断','',
      '原生U＋SENTRY式可信历史的工程接入已验证，但当前合同在两环境没有产生干预，未满足扩展条件。此结果不否定所有对象记忆方法，也不支持直接扩大到3090或默认启用。后续修改历史有效期、对象选择或融合位置属于新方案，需要另行固定协议；本轮不自动执行。','',
      '以下保留完整方法、逐组数据、适用范围和原始门槛定义。','']
    existing=(ROOT/'FINAL_REVIEW.md').read_text(encoding='utf-8')
    body=existing[existing.index('## 接入内容与边界'):]
    body=body.replace('## 预设筛选门槛','## 原始三种子门槛的形式检查（未作完整三种子评估）')
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines)+'\n'+body,encoding='utf-8')
    write(ROOT/'results/INTERPRETATION.json',dict(status='STOP_INSUFFICIENT_INTERVENTION',completed=16,unstarted=32,seeds_completed=[43],
       three_seed_performance_gate_evaluated=False,stopped_before_GT=True,zero_intervention_windows=['Night','Snow'],
       no_GT_scores_or_scientific_runs_modified=True,conclusion='No established trajectory benefit; do not expand current adapter'))
    print('INTERPRETATION_FINALIZED_WITHOUT_RESCORING')
if __name__=='__main__':main()
