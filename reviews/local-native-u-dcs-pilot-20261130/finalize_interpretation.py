"""Add the interrupted-study decision and explicit supplemental-audit limits."""
from dcs_utils import *
bundle=read(ROOT/'results/scoring/scores.json');audit=read(ROOT/'results/scoring/SNAPSHOT_AUDIT_SUPPLEMENT.json')
report=ROOT/'FINAL_REVIEW.md';body=report.read_text(encoding='utf-8');assert '## 中断后的判断与复核限制' not in body
lines=['','## 中断后的判断与复核限制','',
    '**本轮状态为INCOMPLETE，不把进程中断判成算法失败或把单种子结果判成三种子结论。当前已完成的完整配对没有呈现总体收益，不建议直接扩大本版本。**',
    'seed43完整配对中，DCS相对基线1四窗口等权ATE退化7.61%，相对基线2退化5.98%，相对等总权重整体降权退化17.24%，RPE15平移相对基线1退化16.17%。Day明显退化；Night的ATE改善同时伴随RPE15旋转退化45.10%，且原始路径比仍只有0.1598；Rain、Snow不支持空间DCS总体优于整体降权。以上均是开发单种子点估计。','',
    'seed44仅Day的以下三条完整，缺少BASE_U_1配对，不纳入上述主表：','',
    '| 组别 | seed44 Day完整Sim3 ATE |','|---|---:|']
for arm in ['BASE_U_2','DCS_U','UNIFORM_U']:
    row=next(r for r in bundle['scores'] if r['seed']==44 and r['arm']==arm)
    lines.append(f'| {arm} | {row["ate_sim3_rmse"]:.9f} |')
lines+=['','**首次独立快照审计未通过原固定系数容差，原失败记录保留。** 43个快照的独立NumPy/SciPy投影坐标与有效性均满足原坐标检查，但8个快照的几何误差传播后超过原系数容差（rtol=1e-3、atol=1e-4），最大系数差约0.00204。原脚本、SCORING_CODE_LOCK、失败日志与POST_CPU_STOPPED.json未修改或删除。',
    f'补充审计以保存的实际FP32投影坐标独立重算DCS公式，43个快照最大公式误差 {audit["max_saved_coordinate_formula_error"]:.9g}，小于1e-6；原生U因子、两个分量的缩放和等总量匹配均通过。独立投影的最大坐标差 {audit["max_independent_projection_error"]:.9g} 个BA像素，不能宣称逐比特一致。',
    '另按DCS系数对残差范数全局2-Lipschitz的解析界限检查误差传播，全部快照通过。这是失败后加入的诊断性检查，不冒充预先冻结的科学门槛。没有更改推理、轨迹、科学配置或评分，也没有重跑GPU。详见SNAPSHOT_ARITHMETIC_DIAGNOSIS.json、SNAPSHOT_AUDIT_SUPPLEMENT.json及SCORING_SUPPLEMENT_CODE_LOCK.json。','',
    '本轮19条成功、1条中断、28条未开始，现已封存。继续运行需重新审阅中断原因和实验协议，不能删除标记后续写已封存目录。']
report.write_text(body+'\n'.join(lines)+'\n',encoding='utf-8')
write(ROOT/'FINAL_INTERPRETATION.json',dict(status='INCOMPLETE',complete=19,interrupted=1,unstarted=28,full_paired_seed=43,
    recommendation='Do not expand this bounded DCS version on the basis of existing results; no stable benefit established.',
    first_snapshot_audit='Original strict factor check failed in8/43 and remains recorded',supplemental_audit=audit['status'],
    final_review_sha256=sha(report),remote_connections=0))
print('FINAL_REVIEW_LIMITS_AND_PARTIAL_SEED44_APPENDED',flush=True)
