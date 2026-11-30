"""Write evidence-grounded Chinese review, after locked offline scoring."""
from dcs_utils import *
import numpy as np
def main():
    bundle=read(ROOT/'results/scoring/scores.json');decision=bundle['decision'];scores=bundle['scores'];windows=bundle['windows'];diag=bundle['diagnostics']
    engineering=read(ROOT/'results/SEED43_ENGINEERING_GATE.json');audit=read(ROOT/'results/scoring/SNAPSHOT_AUDIT_SUPPLEMENT.json');native=read(ROOT/'results/NATIVE_PREFLIGHT.json')
    p=plan();completed=len(scores);seed_values=decision['seeds']
    def avg(rows,key):return float(np.mean([r[key] for r in rows]))
    def window_comparison(name,control,candidate):return next(r for r in windows if r['window']==name and r['control']==control and r['candidate']==candidate)
    lines=['# 原生 U＋DCS 式鲁棒重加权：本地四环境实验评审','',
        f'2026-11-30，Asia/Shanghai。本地 CPU／RTX 5060。完成 {completed}/48 条完整64帧轨迹，种子为 {seed_values}。',
        f'首批实际干预门槛：**{engineering["status"]}**；完整开发筛选门槛：**{decision["status"]}**。','']
    interrupted=(ROOT/'EXTERNAL_INTERRUPTION.json').exists()
    if interrupted:
        lines+=['**运行环境中断：19条完成，第20条在第18帧后失去进程，28条未开始。按首次失败停止规则封存，没有重跑。** 首批16条覆盖准入已通过；本轮停止原因是进程丢失，不是覆盖不足或ATE表现。','',
            '未捕获原生异常或退出码；无法从现有证据判定中断来源。Windows系统启动时间为2026-11-23，本次不宣称整机重启。原任务调度会话不可用，随后检查无本任务Windows Python及WSL轨迹进程；没有启动、停止或重启任何远端任务。','',
            'GT在队列封存后才用于CPU离线评分。完成的19条全部评分，但四组完整配对只有seed43的16条；seed44中Day的DCS、整体降权和基线2三条单独保留绝对结果，不混入主配对比较。不能据此评价三种子稳定性。','']
    elif completed<48:lines+=['按预设覆盖门槛在读取GT前关闭队列，未运行剩余条件；不能把单种子形式检查当作完整三种子评价。','']
    lines+=['ATE 越低越好，单位为 VIPER 游戏坐标单位，不宣称米。每条完整轨迹只进行一次全局 Sim3 对齐；RPE沿用这一尺度。百分比先按窗口／种子配对，再对种子和四窗口等权平均，不等于绝对均值相除。','',
        '| 环境 | 基线1 ATE | 基线2 ATE | DCS ATE | 整体降权ATE | DCS对基线1 | DCS对基线2 | DCS对整体降权 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for w in p['windows']:
        paired_seeds={r['seed'] for r in bundle['paired'] if r['window']==w['window'] and r['control']=='BASE_U_1' and r['candidate']=='DCS_U'}
        rr=[r for r in scores if r['window']==w['window'] and r['seed'] in paired_seeds];ab=[avg([r for r in rr if r['arm']==a],'ate_sim3_rmse') for a in p['arms']]
        changes=[window_comparison(w['window'],a,'DCS_U')['ATE_mean_paired_change_percent'] for a in ['BASE_U_1','BASE_U_2','UNIFORM_U']]
        lines.append('| '+w['environment']+' | '+' | '.join(f'{v:.6f}' for v in ab)+' | '+' | '.join(f'{v:+.3f}%' for v in changes)+' |')
    lines+=['',f'DCS相对基线1的四窗口等权配对ATE变化：**{decision["equal_window_ATE_change_percent"]:+.6f}%**；相对基线2：**{decision["candidate_vs_second_baseline_ATE_change_percent"]:+.6f}%**。',
        f'相对等总几何权重整体降权组的ATE变化：**{decision["DCS_vs_uniform_equal_window_ATE_change_percent"]:+.6f}%**；相对基线1的RPE15平移变化：**{decision["equal_window_RPE15T_change_percent"]:+.6f}%**。',
        (f'满足两次基线与至少2/3种子要求的窗口：**{decision["qualified_windows"]}/4**。' if completed==48 else '三种子稳定性门槛**未具备评价条件**；以下配对ATE仅为seed43的描述性点估计。')+f'同种子重复基线的ATE变化绝对值均值 {decision["baseline_repeat_ATE_mean_abs_change_percent"]:.6f}%，最大 {decision["baseline_repeat_ATE_max_abs_change_percent"]:.6f}%。','',
        '## 实际干预和覆盖准入','',
        '| 环境 | 首批DCS正质量边像素访问 | 实际空间降权访问 | 比例 | 覆盖通过 |','|---|---:|---:|---:|---|']
    for r in engineering['rows']:lines.append(f'| {r["environment"]} | {r["positive_mass_edge_pixel_visits"]} | {r["spatial_changed_visits"]} | {100*r["changed_fraction"]:.6f}% | {r["passed"]} |')
    lines+=['','比例分母是原始有效几何质量大于零的重复边像素访问，不是唯一图像像素、真实动态区域比例或识别准确率。要求至少3/4窗口达到0.1%，不根据GT或覆盖结果改阈值。','',
        '| 环境 | 全部已运行DCS降权访问率 | 下限0.1访问率 | 累计入口几何权重减少 |','|---|---:|---:|---:|']
    for w in p['windows']:
        dd=[r for r in diag if r['window']==w['window'] and r['arm']=='DCS_U'];total=sum(r['positive_mass_visits'] for r in dd);mass=sum(r['entry_base_mass'] for r in dd)
        lines.append(f'| {w["environment"]} | {100*sum(r["spatial_changed_visits"] for r in dd)/total if total else 0:.6f}% | {100*sum(r["floor_visits"] for r in dd)/total if total else 0:.6f}% | {100*(1-sum(r["entry_applied_mass"] for r in dd)/mass) if mass else 0:.6f}% |')
    lines+=['','## 固定方法与对照','',
        'DCS原论文为Robust Map Optimization using Dynamic Covariance Scaling，ICRA2013，DOI 10.1109/ICRA.2013.6630557。此处借用其非负协方差缩放机制，适配到稠密局部BA入口，不是完整论文复现或g2o鲁棒核导数移植。',
        '残差r为当前原生网络对应target减去当前位姿／视差的重投影坐标，按45×80 BA网格计量。q=||r||²/(1 BA像素)²，s=min(1,2/(1+q))，a=max(0.1,s²)。1 BA像素对应8个跟踪图像像素；无效投影取a=1。尺度、下限和覆盖阈值在执行前冻结。',
        '只在初始化后的FRONTEND_MAIN_LOOP_LOCAL_BA，将两个残差分量的原网络权重各乘一次a。一次原生后端调用内a保持不变，下次调用重新计算；不增加、拆分BA调用或内层迭代。原生U因子仍由原求解器计算，未重复乘入。',
        '保留FiT3D、原生双线性恢复、U仿射头／公式／在线更新、匹配网络和目标、Metric3D深度、gamma_depth=0.01及原生CUDA扩展。U特征一致性更新不直接读取网络权重，但会受到位姿／视差改变的间接反馈影响。',
        'BASE_U_1为主基线，BASE_U_2为同配置同种子的独立进程重复。DCS_U为空间缩放。UNIFORM_U在自身当前状态计算DCS候选场，逐源帧匹配network_weight×native_UBA×native_Z_valid在两个分量的有效权重总和。它控制几何观测总量，不是降低深度先验系数。',
        '所有组均排除初始化、第二阶段初始化、19次最终BA和filler的DCS干预。最终BA沿用7+12次原生路径，filler保持原配置。各组同种子初始仿射参数逐组一致；所有终态有限，最终BA前后U逐元素一致。','',
        '## 工程和独立复核','',
        f'CPU准入 {read(ROOT/"results/CPU_TESTS.json")["count"]} 项通过；受保护输入 {len(read(ROOT/"INPUT_LOCK.json")["files"])} 项。原生GPU烟雾测试仅一次合成BA调用，投影与原生CUDA projmap的最大坐标误差 {native["native_projection_max_error"]:.9g}；有效性一致。烟雾测试不是64帧研究轨迹。',
        f'原生CUDA扩展SHA256：`{EXT_SHA}`，未重新编译或更换。环境torch={native["torch"]}，CUDA={native["cuda"]}，GPU={native["gpu"]}。',
        f'独立NumPy float64／SciPy几何复核 {audit["snapshots"]} 个保存的BA入口快照，验证坐标、原生有效性、DCS平方信息系数、原生U因子只应用一次、整体缩放常数和等总量匹配。记录全部容差与最大误差，不宣称Python与CUDA逐比特等价。',
        '全部轨迹指标与既有冻结offline_eval.py交叉校验，ATE、全局尺度与RPE1/15/60误差小于1e-9。评分脚本单独锁定，GT仅在队列关闭后读取。','',
        '| 组别 | 平均轨迹耗时秒 | 最大峰值张量显存MiB | 累计适配器耗时秒 |','|---|---:|---:|---:|']
    for arm in p['arms']:
        rr=[r for r in scores if r['arm']==arm];dd=[r for r in diag if r['arm']==arm]
        lines.append(f'| {arm} | {avg(rr,"tracking_seconds"):.3f} | {max(r["peak_allocated_MiB"] for r in rr):.3f} | {sum(r["adapter_seconds"] for r in dd):.3f} |')
    if (ROOT/'ENGINEERING_QUEUE_ADJUSTMENT.json').exists():
        lines+=['','### 资源调度修正记录','',
            '前三条轨迹完成后，无其他研究进程但桌面负载常在10%—25%波动，原调度要求连续两次利用率小于10%，导致长时间等待。只停止了本任务处于等待中的CPU调度进程；确认没有本任务轨迹正在运行。记录后将桌面利用率准入上限改为30%，仍要求连续两次无其他本地研究任务且空闲显存至少5.7GiB。',
            '由独立续跑入口从第4条未开始条件继续，前三条轨迹、原执行脚本与原执行锁保持不变；没有科学条件重试。ENGINEERING_QUEUE_ADJUSTMENT.json及QUEUE_ADJUSTMENT_CODE_LOCK.json保存原因、原锁身份和续跑代码。修正发生在读取GT之前，没有更改PROTOCOL、DCS尺度／下限、原生求解参数或任何已完成结果；桌面竞争可能影响耗时，故耗时只作描述。']
    lines+=['','耗时含逐次观察器、权重匹配与抽样快照保存；不作为未经仪器干预的实时性能结论。GPU任务前等待本地空闲资源，没有停止其他任务。','',
        '## 原生U和路径的描述性诊断','',
        '| 环境 | 基线1 U均值 | DCS U均值 | 基线1 UBA均值 | DCS UBA均值 | Night类压缩检查：基线1路径比 | DCS路径比 |','|---|---:|---:|---:|---:|---:|---:|']
    for w in p['windows']:
        paired_seeds={r['seed'] for r in bundle['paired'] if r['window']==w['window'] and r['control']=='BASE_U_1' and r['candidate']=='DCS_U'}
        bb=[r for r in diag if r['window']==w['window'] and r['arm']=='BASE_U_1' and r['seed'] in paired_seeds];cc=[r for r in diag if r['window']==w['window'] and r['arm']=='DCS_U' and r['seed'] in paired_seeds]
        bs=[r for r in scores if r['window']==w['window'] and r['arm']=='BASE_U_1' and r['seed'] in paired_seeds];cs=[r for r in scores if r['window']==w['window'] and r['arm']=='DCS_U' and r['seed'] in paired_seeds]
        lines.append(f'| {w["environment"]} | {avg(bb,"U_mean"):.6f} | {avg(cc,"U_mean"):.6f} | {avg(bb,"UBA_mean"):.6f} | {avg(cc,"UBA_mean"):.6f} | {avg(bs,"raw_path_ratio"):.6f} | {avg(cs,"raw_path_ratio"):.6f} |')
    lines+=['','U统计来自各自最终关键帧状态，关键帧和优化状态可不同，属于描述性观察。独立端到端轨迹即使在各自入口匹配标量权重总量，也没有共享相同状态、残差能量、雅可比或Hessian，不能据此证明反馈放大的因果链。',
        '几何残差可能来自动态物体、匹配错误、位姿错误或深度错误。本批没有经过独立审计的逐像素真实误差标签，不报告风险校准、AUROC或动态概率准确性。四个窗口均已参与开发，不构成保留集或泛化证据。','',
        '## 预设开发门槛','']
    for key,value in decision['gates'].items():lines.append(f'- {key}: {value}')
    lines+=['','预设要求：48条全部完成；四窗口等权配对ATE改善至少3%；至少3/4窗口对两次基线均平均改善，且至少2/3种子同时优于两次基线；RPE15平移退化不超过5%；同时优于等总权重整体降权组。门槛用于开发筛选，不是统计显著性检验。','',
        '## 文件入口','',
        '- PROTOCOL.json、APPROVED_PROPOSAL.json、AUTHORIZATION.json和三个锁文件：授权、协议、输入、执行与评分身份。',
        '- candidate/outputs：所有已运行轨迹、关键帧状态、初始仿射参数、逐次BA日志及固定时刻快照。',
        '- results/SEED43_ENGINEERING_GATE.json：读取GT前的实际干预门槛。',
        '- results/scoring/scores.csv、paired_comparison.csv、window_summary.csv：完整绝对指标和配对比较。',
        '- results/scoring/U_diagnostics.csv、SNAPSHOT_AUDIT_SUPPLEMENT.json、EVALUATOR_CROSSCHECK.json、DEVELOPMENT_GATE.json：诊断及独立复核。','',
        '本轮远端3090连接次数0。未执行GNC、DSINE、训练、新窗口或下一研究阶段。']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('DCS_FINAL_REVIEW_WRITTEN',completed,decision['status'])
if __name__=='__main__':main()
