"""Add evidence-based prose after scoring; do not change any metric or locked code."""
import numpy as np
from dinov3_utils import *
data=read(ROOT/'results/scoring/scores.json')
report=ROOT/'FINAL_REVIEW.md'
assert '## 结果判断' not in report.read_text(encoding='utf-8')
text='''
## 结果判断

本候选不继续扩展：没有达到总体ATE改善至少3%、至少3/4窗口稳定优于两次基线的门槛。仅Snow满足稳定窗口条件；四窗口等权RPE15平移退化0.918%，虽然小于5%上限，但不能抵消ATE和跨窗口稳定性的失败。

- Day：只有seed43改善；seed45相对两次基线ATE分别退化77.07%和77.81%，说明当前特征替换存在明显种子敏感性。
- Night：seed43相对基线1改善55.85%，seed44退化62.08%，seed45退化3.80%。配对百分比平均为+3.34%；绝对ATE均值之比为-5.03%。两者权重不同，不能把绝对均值之比替换成预设配对指标。相对基线2的配对平均退化30.62%。
- Rain：配对平均仅改善0.31%，只有1/3种子改善，不满足稳定改善条件。
- Snow：三个种子都优于两次基线，ATE相对两次基线分别改善20.31%、18.81%；该局部收益值得保留为负例筛查中的正例，但不据此启动下一阶段。

同种子基线重复的ATE变化绝对值平均4.77%，最大29.71%来自Night seed44；这是真实观察到的执行波动。不能把整体+1.16%的变化解释为确定的普遍退化，也不能以单个较优种子宣布候选有效。Day seed45的大幅退化和仅一个稳定收益窗口共同支持停止扩展。

## 优化后U和UBA的描述性统计

下表为各自最终关键帧状态的三种子均值，关键帧和优化状态可能不同；不是同状态反事实，也不评价真实误差预测能力。

| 环境 | 基线1 U均值 | 候选 U均值 | 基线1 UBA均值 | 候选 UBA均值 |
| --- | ---: | ---: | ---: | ---: |
'''
for env in ['Day','Night','Rain','Snow']:
    rows=data['diagnostics']
    def mean(arm,key):return float(np.mean([r[key] for r in rows if r['environment']==env and r['arm']==arm]))
    text+=f"| {env} | {mean('BASE_U_1','U_mean'):.6f} | {mean('DINOV3_U','U_mean'):.6f} | {mean('BASE_U_1','UBA_mean'):.6f} | {mean('DINOV3_U','UBA_mean'):.6f} |\n"
text+='''
本实验确认更换特征会改变U和UBA，且这些特征进入真实原生BA；它没有包含空间置乱、等质量均匀权重或真实稠密误差校准条件，因此仍不能回答收益究竟来自空间选择还是整体先验强弱，也不能回答反馈放大的因果机制。

## CPU启动恢复说明

首次离线评分在导入冻结评价器时缺少fullseq_common路径，发生在创建评分目录和读取GT之前。仅在启动环境中把冻结评价器目录加入PYTHONPATH，随后完成原锁定脚本的评分、特征审计和报告。没有修改锁定的模型、轨迹代码、指标代码、输入或结果，也没有重跑GPU实验。原失败日志和CPU_PATH_RECOVERY.json保留。
'''
report.write_text(report.read_text(encoding='utf-8')+text,encoding='utf-8')
write(ROOT/'results/REVIEW_INTERPRETATION.json',dict(status='ADDED_AFTER_SCORING',metrics_modified=False,GPU_reruns=0,report_sha256=sha(report)))
print('REVIEW_INTERPRETATION_ADDED',flush=True)
