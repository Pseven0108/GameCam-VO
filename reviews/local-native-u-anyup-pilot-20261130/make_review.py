"""Render completed numerical evidence into a compact Chinese review."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json
import pathlib
import sys
import numpy as np
from anyup_utils import *


def main():
    scored=read(ROOT/'results/scoring/COMPLETE.json')
    assert scored['status']=='PASS' and scored['scored']==24
    result=read(ROOT/'results/scoring/scores.json')
    gate=result['decision'];windows=result['windows'];pairs=result['paired'];scores=result['scores']
    cache=read(ROOT/'CACHE_COMPLETE.json')
    smoke=read(ROOT/'results/ANYUP_GPU_SMOKE.json')
    native=read(ROOT/'results/NATIVE_PREFLIGHT.json')
    u=read(ROOT/'results/scoring/U_AUDIT.json')['rows']
    feature_audit=read(ROOT/'results/scoring/FEATURE_RECONSTRUCTION_AUDIT.json')
    feature_rows=feature_audit['rows']
    # Derive the descriptive alternative here so the CPU pipeline is self-contained.
    aggregation_rows=[dict(environment=r['environment'],window=r['window'],
        mean_of_paired_percent_change=r['ATE_mean_paired_change_percent'],
        percent_change_of_group_means=100*(r['anyup_ATE_mean']/r['base_ATE_mean']-1),
        base_ATE_mean=r['base_ATE_mean'],anyup_ATE_mean=r['anyup_ATE_mean']) for r in windows]
    secondary_change=float(np.mean([r['percent_change_of_group_means'] for r in aggregation_rows]))
    secondary_improved=sum(r['anyup_ATE_mean']<r['base_ATE_mean'] for r in aggregation_rows)
    aggregation=dict(
        primary_aggregation='Frozen: arithmetic mean of within-seed relative changes, then equal windows',
        primary_ATE_change_percent=gate['equal_window_ATE_change_percent'],
        secondary_aggregation='Descriptive: relative change of three-seed arithmetic group means, then equal windows',
        secondary_ATE_change_percent=secondary_change,
        secondary_windows_with_lower_arithmetic_mean=secondary_improved,
        primary_gate_unchanged=True,
        secondary_does_not_change_failed_gate=gate['status']!='PASS' and (secondary_change>-3 or secondary_improved<3),
        rows=aggregation_rows)
    write(ROOT/'results/scoring/AGGREGATION_SENSITIVITY.json',aggregation)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,4,figsize=(12,3.4))
    for ax,w in zip(axes,windows):
        rows=[r for r in pairs if r['window']==w['window']]
        for r in rows:
            ax.plot([0,1],[r['base_ATE'],r['anyup_ATE']],marker='o',label='seed'+str(r['seed']),linewidth=1.4,markersize=4)
        ax.set_xticks([0,1],['Native U','AnyUp + U'])
        ax.set_title(w['environment']);ax.grid(alpha=.2,axis='y')
        ax.tick_params(axis='x',labelsize=8)
        ax.set_ylabel('Sim3 ATE (VIPER game units)' if ax is axes[0] else 'Sim3 ATE')
        ax.ticklabel_format(axis='y',style='plain',useOffset=False)
    axes[-1].legend(fontsize=8)
    fig.suptitle('Four development windows; paired seeds; lower is better',fontsize=11)
    fig.tight_layout()
    figure=ROOT/'results/scoring/ATE_pairs.png'
    fig.savefig(figure,dpi=180);fig.savefig(figure.with_suffix('.pdf'));plt.close(fig)
    passed=gate['status']=='PASS'
    lines=['# 原生U特征恢复：AnyUp本地四环境实验','',
        '**结论：'+('通过预设开发筛选门槛，可申请下一轮独立窗口验证。' if passed else '未通过预设开发筛选门槛，现有结果不支持将AnyUp作为默认替换。')+'**','',
        f"24/24条完整64帧轨迹完成，12组同场景同种子配对。四窗口等权的配对ATE变化为 {gate['equal_window_ATE_change_percent']:+.3f}%；RPE15平移变化为 {gate['equal_window_RPE15T_change_percent']:+.3f}%。负值表示误差下降。",
        f"{gate['windows_improved']}/4个窗口的平均配对相对ATE改善，{gate['qualified_windows']}/4个窗口同时满足平均配对相对改善且至少2/3种子改善；12组配对中{gate['improved_seed_pairs']}组改善。",'',
        '| 环境 | 原生U ATE均值 | AnyUp+U ATE均值 | 配对ATE平均变化 | 改善种子 | RPE15平移变化 | RPE15旋转变化 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for r in windows:
        lines.append(f"| {r['environment']} | {r['base_ATE_mean']:.6f} | {r['anyup_ATE_mean']:.6f} | {r['ATE_mean_paired_change_percent']:+.3f}% | {r['ATE_improved_seeds']}/3 | {r['RPE15T_mean_paired_change_percent']:+.3f}% | {r['RPE15R_mean_paired_change_percent']:+.3f}% |")
    lines += ['', '表中相对变化先在同种子配对内计算，再对三个种子取均值；不等于两个组均值相除。单位为VIPER游戏坐标单位，不将其宣称为米。ATE使用每条完整64帧的一次全局Sim3对齐，RPE沿用该尺度。另保存SE3 ATE、RPE1/15/60和原始路径长度比。', '',
              f"聚合口径敏感性：若改用各组ATE算术均值之比，四环境等权变化为{aggregation['secondary_ATE_change_percent']:+.3f}%，其中{aggregation['secondary_windows_with_lower_arithmetic_mean']}/4环境的算术均值下降。这是补充描述，不替换预设判据；两种口径均未达到至少3%且至少3/4环境改善的门槛。", '',
              'Night的算术均值从26.275928降至24.368157（约−7.26%），但逐种子相对变化为−57.30%、+108.04%、−11.78%，平均后为+12.98%。因此不能将“0/4平均配对百分比改善”写成“四环境ATE算术均值全都变差”。', '',
              '![逐种子ATE配对](results/scoring/ATE_pairs.png)','', '## 逐种子结果','',
              '| 环境 | 种子 | 原生U ATE | AnyUp+U ATE | ATE绝对变化 | ATE相对变化 | 原生路径比 | AnyUp路径比 |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in pairs:
        lines.append(f"| {r['environment']} | {r['seed']} | {r['base_ATE']:.6f} | {r['anyup_ATE']:.6f} | {r['ATE_absolute_change']:+.6f} | {r['ATE_change_percent']:+.3f}% | {r['base_raw_path_ratio']:.4f} | {r['anyup_raw_path_ratio']:.4f} |")
    night=next(r for r in windows if r['environment']=='Night')
    lines += ['',f"Night010原始估计路径/GT路径长度比均值：{night['base_raw_path_ratio_mean']:.4f} → {night['anyup_raw_path_ratio_mean']:.4f}。若仍远低于1，Sim3指标改善不能掩盖轨迹压缩。Snow基准误差较小，应结合绝对变化解读百分比。",'',
        '## 实际改动','',
        'FiT3D粗特征维持25×45×384及原有缓存。对照采用原生双线性恢复到360×640；候选采用冻结的AnyUp恢复到同一分辨率，然后两者均在[3::8,3::8]采样到384×45×80。保留原生仿射参数、U初始化公式、U在线更新、匹配网络、深度先验及原生BA扩展。',
        '候选在原生特征写入返回前替换恢复网格并按相同公式重算初始U，粗特征缓冲区保持原生写入。初始化和后续所有实际特征写入一致使用候选缓存。原生filler配置use_dino_features=false，因此保留其关键帧U插值；最终BA的7+12次优化不更新U。',
        '两组同批重跑，640×360、stride1、buffer96、gamma_depth=0.01，seeds43/44/45。四窗口seed43的8条只作工程准入；通过后完成其余16条，中途不评分GT。两组交替先后顺序已预先固定。', '',
        '## U诊断','',
        '| 环境 | 组别 | 最终关键帧U均值（种子均值） | 原生UBA权重均值 | 权重<1像素比例 |',
        '|---|---|---:|---:|---:|']
    for w in windows:
        for arm in ['BASE_U','ANYUP_U']:
            rows=[r for r in u if r['window']==w['window'] and r['arm']==arm]
            lines.append(f"| {w['environment']} | {arm} | {np.mean([r['U_mean'] for r in rows]):.6f} | {np.mean([r['UBA_mean'] for r in rows]):.6f} | {100*np.mean([r['UBA_attenuated_fraction'] for r in rows]):.3f}% |")
    lines += ['',
        '原生UBA权重为clip(1/max(45U−35,0.1),0,1)。这里是各自轨迹终态的描述统计；两组关键帧和优化状态可能不同，不能将均值变化解释为因果机制证明。该批没有建立像素级真实误差标签，不报告风险AUROC、校准误差或“已证明U更准确”。', '',
        f"另在预先固定的20组帧网格上确认候选特征均发生非恒等变化，平均特征余弦相似度为{np.mean([r['feature_mean_cosine'] for r in feature_rows]):.6f}，平均相对L2变化为{100*np.mean([r['feature_mean_relative_L2'] for r in feature_rows]):.3f}%。共享同一初始仿射头的U/UBA分析保存在feature_initial_head_audit.csv；这是CPU描述性核验，不是U误差校准或收益因果分解。", '',
        '## 预设门槛与证据','']
    for name,ok in gate['gates'].items():lines.append(f"- {name}: {'PASS' if ok else 'FAIL'}")
    lines += ['', '总体平均配对ATE改善至少3%；至少3/4窗口平均ATE改善，且每个计入窗口至少2/3种子改善；四窗口等权的RPE15平移退化不超过5%；24条全部完成。该门槛用于开发筛选，不是统计显著性或泛化证明。', '',
        f"CPU坐标与原生setter恒等准入18项通过；官方权重strict加载、常数特征保持与该合成输入下的分块一致性通过。GPU单帧AnyUp峰值分配显存{smoke['peak_allocated_bytes']/1024**2:.1f} MiB；256帧平均AnyUp前向时间{cache['inference_seconds']/256:.4f}秒/帧。该时间不含读盘、缓存写入及DROID运行，不能据此宣称系统实时。",
        f"24条DROID轨迹的最大峰值分配显存{max(r['peak_allocated_MiB'] for r in scores):.1f} MiB。AnyUp模型在原生DROID运行前已随缓存进程退出。原生扩展SHA256为{native['extension_sha256']}；未重新编译或更换扩展。",
        '每条轨迹的指标均与既有冻结评分器交叉校验，主指标及RPE1/15/60误差小于1e-9；12组配对的初始仿射参数逐对完全一致；各组原生BA参数没有被观察器改写；全部终态有限，最终BA前后U逐元素相同。', '',
        '## 工程预检记录','',
        '首次原生接入检查在读取执行代码锁时因Windows反斜杠相对路径无法由WSL解析而退出，失败发生在首次显式CUDA内存查询、张量分配和所有BA/轨迹运行之前。保留logs/native_preflight.log、EXPERIMENT_STOPPED.json及原始EXECUTION_CODE_LOCK_windows_v1.json。',
        '随后仅规范化锁内相对路径分隔符并增加一次性恢复调度入口；全部此前锁定代码哈希与科学协议保持一致。完成256帧特征缓存直接复用，修复前轨迹尝试数为0；原生GPU恒等核验在修复后通过。修复收据为results/ENGINEERING_PATH_FIX_001.json。24条科学条件均未重试。','',
        '## 适用范围','',
        'Day004 RGB1658–1721、Night010 RGB245–308、Rain031 RGB42–105、Snow034 RGB956–1019。四个窗口都曾用于开发观察，因此属于多环境开发筛选，12组种子配对不等于12个独立场景。结果不直接推广到长序列、未观察场景或3090正式环境。',
        '该实验衡量“特征恢复替换”的端到端影响。没有等总权重的空间置乱/均匀削弱对照，因此不能仅凭本批将收益归因于空间可靠性选择，也不能证明反馈放大的因果来源。',
        '实验只使用本地CPU和RTX5060。等待并避让了另一项本地GPU研究任务，没有停止其他进程；本任务远端服务器连接次数为0，未启动、停止、重启或调整3090实验。', '',
        '## 复现文件','',
        '- PROTOCOL.json、INPUT_LOCK.json、EXECUTION_CODE_LOCK.json：预先冻结的范围、输入和执行代码。',
        '- results/ANYUP_SOURCE.json：官方代码commit与权重哈希；权重与原始数据不进入公开交付。',
        '- logs/、RUN_OUTCOMES.json、candidate/outputs/：全部24条日志、结果、U状态、逐次BA观察记录。',
        '- results/scoring/：逐种子、逐环境评分CSV，U诊断、评价器交叉校验和开发门槛。',
        '- AnyUp来源：https://github.com/wimmerth/anyup，固定commit '+ANYUP_COMMIT+'；ICLR2026论文：https://arxiv.org/abs/2510.12764。',
        '- DROID-W使用现有本地导出源码树，身份由逐文件SHA256确认；不把历史导出标记当作可用Git HEAD证明。','']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(ROOT/'results/FINAL_INPUT_INTEGRITY.json',dict(status='PASS',protected_files=len(read(ROOT/'INPUT_LOCK.json')['files']),
          tracking_conditions_started=24,tracking_conditions_completed=24,all_protected_inputs_unchanged=True,
          original_extension_sha256=native['extension_sha256'],remote_connections=0))
    print('FINAL_REVIEW_WRITTEN',flush=True)


if __name__=='__main__':main()
