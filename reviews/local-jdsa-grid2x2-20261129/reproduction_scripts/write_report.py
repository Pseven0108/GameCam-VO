"""Evidence-led report and figures; never modifies experimental outputs."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from common import ROOT,TASK,put

def main():
    r=json.loads((TASK/'evaluation/final/RESULTS.json').read_text())
    verified=json.loads((TASK/'reports/INDEPENDENT_METRIC_VALIDATION.json').read_text())
    cpu=json.loads((TASK/'reports/CPU_TEST_RESULTS.json').read_text())
    assert verified['all_pass'] and cpu['successful']
    p=json.loads((TASK/'configs/PROTOCOL.json').read_text())
    by={(x['environment'],x['label']):x for x in r['summaries']}
    colors=['#6c7887','#248978','#cd983b','#416ec4']
    labels=['ORIGINAL','A5','A5_GRID5','A5_GRID2']
    fig,axes=plt.subplots(3,4,figsize=(16,10))
    for col,w in enumerate(p['windows']):
        env=w['environment']
        for row,(metric,title) in enumerate([('ate_sim3_percent_gt_path','Sim3 ATE / GT path (%)'),('ate_se3_rmse','SE3 ATE (game units)'),('raw_path_ratio','Raw estimated / GT path')]):
            ax=axes[row,col]
            for i,label in enumerate(labels):
                values=[x[metric] for x in r['rows'] if x['environment']==env and x['label']==label]
                ax.bar(i,float(np.mean(values)),color=colors[i],alpha=.65)
                ax.scatter(i+np.linspace(-.1,.1,3),values,c=colors[i],edgecolors='black',linewidth=.4,zorder=3)
            ax.set_xticks(range(4),['Original','A5','Grid5','Grid2'],rotation=15)
            ax.set_ylabel(title);ax.grid(axis='y',alpha=.2)
            if row==0:ax.set_title(env+' / Train'+w['sequence'])
            if row==2:ax.axhline(1,ls='--',color='black',lw=1)
    fig.suptitle('A5 + fixed-pose JDSA: scale-grid complexity only\nThree seeds per observed 64-frame window; controls reused, 12 new trajectories')
    fig.tight_layout();fig.savefig(TASK/'evaluation/final/GRID_COMPLEXITY_COMPARISON.png',dpi=150)
    fig.savefig(TASK/'evaluation/final/GRID_COMPLEXITY_COMPARISON.pdf');plt.close(fig)
    table=['| 环境 | 方法 | n | Sim3 ATE | SE3 ATE | 原始路径/GT | RPE15平移 |',
           '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    cn={'ORIGINAL':'原版','A5':'A5','A5_GRID5':'A5＋5×5 JDSA','A5_GRID2':'A5＋2×2 JDSA'}
    for w in p['windows']:
        for label in labels:
            s=by[w['environment'],label]
            table.append(f"| {w['environment']} | {cn[label]} | 3 | {s['ate_sim3_rmse_mean']:.6f} | {s['ate_se3_rmse_mean']:.6f} | {s['raw_path_ratio_mean']:.6f} | {s['rpe15_translation_rmse_mean']:.6f} |")
    pairs=['| 环境 | 对照 | Sim3改善种子 | Sim3均值差 | SE3均值差 | 绝对对数路径比误差差 | 三指标联合筛选 |',
           '| --- | --- | ---: | ---: | ---: | ---: | --- |']
    for x in r['pair_summaries']:
        pairs.append(f"| {x['environment']} | {cn[x['reference']]} | {x['shape_wins']}/3 | {x['mean_delta_ate_sim3_rmse']:.6f} | {x['mean_delta_ate_se3_rmse']:.6f} | {x['mean_delta_raw_scale_log_error']:.6f} | {'满足' if x['joint_screen'] else '未满足'} |")
    outcomes=[]
    for w in p['windows']:
        env=w['environment'];a=by[env,'A5_GRID2'];b=by[env,'A5_GRID5'];c=by[env,'A5']
        direct=next(x for x in r['pair_summaries'] if x['environment']==env and x['reference']=='A5_GRID5')
        vs_a5=next(x for x in r['pair_summaries'] if x['environment']==env and x['reference']=='A5')
        outcomes.append(f"- **{env}**：2×2相对5×5的Sim3均值{'下降' if a['ate_sim3_rmse_mean']<b['ate_sim3_rmse_mean'] else '上升'} "
                        f"{abs(100*(a['ate_sim3_rmse_mean']/b['ate_sim3_rmse_mean']-1)):.2f}%，"
                        f"SE3由{b['ate_se3_rmse_mean']:.6f}变为{a['ate_se3_rmse_mean']:.6f}，"
                        f"原始路径比由{b['raw_path_ratio_mean']:.6f}变为{a['raw_path_ratio_mean']:.6f}；"
                        f"相对5×5{'满足' if direct['joint_screen'] else '不满足'}三指标联合筛选，"
                        f"相对A5{'满足' if vs_a5['joint_screen'] else '不满足'}。")
    main=[x for x in r['pair_summaries'] if x['reference']=='A5_GRID5' and x['environment']!='Day']
    passes=sum(x['joint_screen'] for x in main)
    headline=f"12/12新增轨迹完整完成，48/48新旧轨迹可评分。2×2相对5×5在Night/Rain/Snow中有{passes}/3个窗口满足预定的形状＋SE3＋路径比联合筛选。"
    if passes==3:
        decision='有条件保留为下一轮候选；当前样本仅支持这些已观察窗口，不晋升生产Baseline。'
    else:
        decision='不作为通用改进晋升Baseline；保留全部正负结果，按窗口判断网格缩减的作用。'
    protected=json.loads((TASK/'reports/VERIFIED_PROTECTED_BEFORE.json').read_text())['files']
    frozen=json.loads((TASK/'reports/VERIFIED_RUN_INPUT_FREEZE_v2.json').read_text())['files']
    text=f'''# A5＋独立JDSA：2×2尺度网格复杂度验证

2026-11-29，Asia/Shanghai。

**{headline} {decision}**

## 本轮到底改变什么

现有候选已经是独立固定Pose的JDSA，不是将Pose、深度、尺度一次联合求解。本轮仅将双线性尺度网格从5×5的25个控制量改为2×2的4个控制量，不增加偏移，不引入网络训练。两种网格都通过双线性插值影响整幅图像，不是将图像硬切成4或25块。

实际顺序保持：同一Frontend main-loop Local BA调用中，先固定Pose辅助求解disparity和尺度参数，再调用原生DROID-W BA。辅助求解含几何重投影项、A5加权先验项和既有数值阻尼；没有新增真实尺度锚点。没有改成论文完整HI-SLAM2系统，也没有改变辅助调用频率、接受规则或尺度初始化。

只在新目录中修改jdsa_controller.py两处：显式2×2 basis、按basis列数初始化参数。jdsa_math.py、A5控制、原生生产源码和已安装CUDA扩展保持逐字节一致。完整差异见candidate/reports/GRID_ONLY.diff；runtime_local.py仅将数据/缓存查找指向既有只读资产。

## 协议与范围

- 本地RTX5060/WSL，12次新增串行运行、零重试、零新增深度模型前向、零新数据下载、零服务器连接。
- 四个既有Train窗口：Day004 RGB1658–1721、Night010 RGB245–308、Rain031 RGB42–105、Snow034 RGB956–1019；各64帧、seeds43/44/45。
- DROID-W c3414af6047d06bafc1a6645d09f23247f3b2cdc、gamma_depth=0.01、640×360、stride=1、buffer96、同一Tracker权重/K/Native及Flip深度/FiT3D缓存、原生初始化/U/UBA、Final BA 7＋12和Filler。
- 复用36条已封存原版/A5/5×5轨迹，本轮不重跑这些对照；48条轨迹统一用冻结CPU评分器重新核算。
- Day是已有开发窗口；另三个窗口也已在上一轮观察过。它们用于机制跟进，不是新的独立盲测。Day部分历史对照使用早期显存策略，与本轮不同；Night/Rain/Snow对照与本轮使用一致的80%分配器缓存预算与固定allocator配置。
- GT只供独立CPU离线评分，推理进程不读取GT。所有平移数值为VIPER游戏坐标单位，不宣称米制精度。

## 全部均值结果

{chr(10).join(table)}

每条轨迹只做一次全局Sim3；RPE沿用该全局尺度，不按局部路段拟合。SE3不缩放。原始路径比接近1表示总路程接近GT，但它同时受形状、抖动、丢失位移影响，不能当成纯粹的物理尺度测量。

## 按种子配对结果

{chr(10).join(pairs)}

所有差值为2×2减对照，负误差差表示改善。预定联合筛选要求：3个种子中至少2个Sim3改善、平均Sim3下降、平均SE3不升、平均abs(log(原始路径比))不升。完整逐种子结果、均值/SD及n=3配对t区间均保留；小样本区间仅描述重复，不是跨环境泛化证据。检查了配对初始化RNG状态，不据此宣称原生CUDA原子归约及U反馈能够逐位确定性重现。复用历史对照也意味着耗时比较不是同期随机化的严格性能基准。

## 逐环境判断

{chr(10).join(outcomes)}

## 机制证据和边界

保存了每个BA事件的参数前后值、原始先验、disparity前后值、几何曲率/梯度、条件数和接受/拒绝状态；2×2真实GPU记录均为4参数。candidate/evaluation/final/JDSA_EVENT_DIAGNOSTICS.csv可检查控制量、条件性、尺度范围和clamp。BA_STAGE_COMPARISON.csv分别报告Frontend、Final BA和相同关键帧上的Filler路径比，禁止把不同关键帧集合的路程比混为同一统计。

本轮估计的是网格参数化改变后，连同关键帧选择及后续优化反馈在内的端到端影响。参数块仍沿用同一ep/lm数值阻尼，没有按控制量数目重新归一化；因此变化还包含新参数化在原有阻尼下的影响，不能将其细分为纯自由度效应或独立正则效应。不能据此分离固定输入下的直接求解效应，也不能证明所有尺度变化都来自网格参数。独立固定Pose的JDSA不能创造米制观测；若已有几何状态偏置，降低校正自由度也不保证恢复真实尺度。

没有根据结果追加尺度上下界、平滑正则、时序继承或更新限幅。若以后测试它们，必须独立立项和对照，不能将多个变化混为本轮2×2收益。

## 执行和完整性

- CPU检查{cpu['tests']}/{cpu['tests']}通过。首次CPU检查中两项预期使用了过严的逐位零/小于1ULP标准，原始失败日志保留；改为float64求和误差界及构造严格零残差后全通过，未修改求解公式或实验评价容差。
- {verified['checks']}项独立ATE/路径/RPE复算通过；{protected}个历史/共享保护文件和{frozen}个实际运行输入SHA不变。
- 新增轨迹12/12完整64帧；所有原始日志、种子/配置、共享缓存收据、轨迹、关键帧、JDSA数组和分阶段结果保留。
- 新增驻留警告{r['new_residency_warnings']}项。显存与耗时见逐运行表；没有停止其他应用，没有操作远端实验。
- 原始RGB/GT、模型权重、先验缓存及编译二进制不公开上传，其身份通过输入清单核验。

## 结论和停止

{decision} 现有结果仅支持四个已观察窗口内的对照，不代表完整HI-SLAM2复现或新的跨数据集验证。本轮完成后停止，不自动加入其他约束、扩大窗口或进入生产集成。

![网格复杂度比较](candidate/evaluation/final/GRID_COMPLEXITY_COMPARISON.png)
'''
    (ROOT/'FINAL_REVIEW.md').write_text(text,encoding='utf-8')
    put(TASK/'reports/FINAL_DECISION.json',dict(status='COMPLETED_BOUNDED_GRID_COMPLEXITY_STUDY',planned=12,complete=12,reused=36,scored=48,
         uniform_cross_window_joint_passes=passes,decision=decision,no_automatic_promotion=True,server_connections=0))
    print(headline+' '+decision,flush=True)

if __name__=='__main__':main()
