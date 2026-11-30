"""Report directly from sealed receipts; no inference or metric computation."""
from sentry_utils import *
def main():
    p=plan();coverage=read(ROOT/'results/MASK_COVERAGE_GATE.json')
    scoring=(ROOT/'results/scoring/scores.json').exists()
    s=read(ROOT/'results/scoring/scores.json') if scoring else None
    outcomes=read(ROOT/'RUN_OUTCOMES.json') if (ROOT/'RUN_OUTCOMES.json').exists() else []
    stop=read(ROOT/'SCHEDULE_STOPPED.json') if (ROOT/'SCHEDULE_STOPPED.json').exists() else None
    if s:
        d=s['decision'];lead=('通过本地开发筛选门槛，仍需未观察序列验证。' if d['status']=='PASS' else '未通过开发筛选门槛，不能升级为默认方案。')
    else:lead='对象历史覆盖未通过准入，按预设停止，不启动轨迹实验。'
    lines=['# 原生动态不确定性U＋SENTRY式可信对象历史：本地实验','',
      '2026-11-30，Asia/Shanghai。'+lead,'',
      f'本轮授权上限48条64帧轨迹；实际完成{len(outcomes)}条。仅使用本地CPU与RTX5060，远端实例连接次数0。',
      '四个窗口均已观察过，属于开发筛选；不同种子不是独立场景。','',
      '## 接入内容与边界','',
      'SENTRY官方S2 Tiny负责对象分割、身份历史与短时回溯检查。为U建立历史适配层是本实验新增设计，不是作者已实现的SLAM模块或完整SENTRY复现结论。',
      '原生FiT3D、双线性恢复、U仿射头/公式/在线梯度更新、匹配目标、深度先验、原生CUDA BA扩展及参数保留；A5=false。',
      '只在初始化完成后的前端局部BA入口改变网络观测权重，Final BA和Filler不添加历史修正。所有组Final BA均沿用7+12轮，深度正则关闭，各组一致。',
      '对象掩码只提供分组与身份对应；不按类别或掩码把汽车/行人直接标成动态。对象内不同表面共享中位数历史属于近似，不等于像素或物理点的稠密对应。','',
      '## 冻结方法','',
      '- RGB统一640×360。SAM2.1 Tiny、FP32、batch1，原生1024模型输入尺寸；无autocast、训练或权重更新。',
      '- 仅第一帧用16×16网格AMG自动生成候选，batch1；按质量乘稳定性排序、掩码IoU NMS，面积0.5%–30%，最多4对象；不人工选择、不使用GT框。',
      '- 使用官方SENTRY-S2 forward与reverse接口，回溯仅访问当前及过去RGB。保留官方配置与全部逐帧诊断，不在视频结束后重新选择历史路径。',
      '- U历史准入明确检查回溯meanIoU≥0.65、minIoU≥0.20、coverage≥0.75、至少3历史框、mask预测质量≥0.35、对象存在logit>0，并排除未解决严重失败与身份冲突。官方未触发救援不被视为通过核验。',
      '- 全分辨率掩码腐蚀1像素后按原生BA中心[::8,::8]采样为45×80，至少8格；重叠格点在全部实验组排除。FiT3D恢复的[3::8,3::8]不是掩码采样原点。',
      '- 历史保存三个更早且当时已可获得的已提交关键帧的原生UBA权重中位数；每个关键帧只写一次，不把修正值写回历史。最大RGB间隔8帧，可信历史遇拒绝/突变重置。',
      '- 当前原生UBA因子w=clip(1/max(45U−35,0.1),0,1)，向历史中位数混合25%，单次入口绝对改变量≤0.1，结果限制[0,1]。通过w_new/w乘原网络观测权重，原生U数组和仿射参数不直接改写。',
      '- 此限幅和等总权重匹配均作用于单次BA入口。原生内层迭代仍会更新状态与U，未声称每个内层状态均保持限幅或权重预算相等。','',
      '| 组别 | 实际作用 |','|---|---|',
      '| BASE_U | 原生U，适配器透传 |',
      '| PLAIN_HISTORY_U | 同一对象缓存，普通历史平滑；忽略身份可信与突变门控 |',
      '| TRUSTED_HISTORY_U | 仅可信且无突变的对象历史参与 |',
      '| UNIFORM_U | 在自身当前状态计算可信历史候选，再逐源帧匹配有效观测总权重的整体增/减 |','',
      '匹配总量包含原网络两个残差分量、原生源U因子与投影Z≥0.25的有效性；原生公共常数比例相消。匹配不保证残差能量、雅可比或Hessian相同，也不把不同轨迹变成同状态因果对照。','',
      '## 对象证据覆盖','',
      '| 环境 | 自动对象数 | 可信对象帧比例 | 平均可信BA格点覆盖 | 覆盖准入 |','|---|---:|---:|---:|---|']
    for r in coverage['windows']:lines.append(f"| {r['environment']} | {r['objects']} | {100*r['trusted_object_frame_fraction']:.3f}% | {100*r['mean_trusted_grid_area']:.3f}% | {'PASS' if r['eligible'] else 'FAIL'} |")
    lines+=['','覆盖门槛：至少3窗口可信对象帧比例≥1%且平均可信格点覆盖≥0.5%。该门槛只衡量信号可用性，不是分割或动态识别准确率。']
    if stop:lines+=['',f"预设停止状态：`{stop['status']}`。未因评分调整门槛，也未追加窗口或GPU重试。"]
    if s:
        lines+=['','## 轨迹结果','',f"完成{s['decision']['completed']}条，种子{s['decision']['seeds']}。GT在队列已结束后才由独立CPU评价器读取。",'',
          'ATE越低越好，平移单位为VIPER游戏坐标单位，不宣称米。每条完整64帧轨迹只进行一次全局Sim3对齐，RPE使用同一全局尺度；另报告SE3与原始路径比。','',
          '| 环境 | 方法 | 原生ATE均值 | 候选ATE均值 | 同种子配对变化 | 改善种子 | RPE15平移变化 |','|---|---|---:|---:|---:|---:|---:|']
        for r in s['windows']:lines.append(f"| {r['environment']} | {r['arm']} | {r['base_ATE_mean']:.6f} | {r['candidate_ATE_mean']:.6f} | {r['ATE_mean_paired_change_percent']:+.3f}% | {r['improved_seeds']}/{r['seeds']} | {r['RPE15T_mean_paired_change_percent']:+.3f}% |")
        lines+=['','相对变化先在同种子配对内计算，再按窗口平均、四窗口等权；不是两组算术均值之比。负值表示改善。', '',
          f"可信历史总体ATE变化 **{d['ATE_change_percent']:+.6f}%**，RPE15平移变化 **{d['RPE15T_change_percent']:+.6f}%**。",'',
          '可信历史相对普通历史/整体缩放的配对ATE变化：`'+json.dumps(d['trusted_vs_controls_ATE_change_percent'])+'`。','',
          '## 预设筛选门槛','']
        for k,v in d['gates'].items():lines.append(f"- {k}: {'PASS' if v else 'FAIL'}")
        lines+=['','要求48条完成、可信组ATE改善≥3%、至少3/4窗口且各至少2/3种子改善、RPE15平移退化≤5%，同时优于普通历史与等总权重组。它是开发筛选门槛，不是显著性或泛化证明。', '',
          '## 原生状态与干预审计','',
          '逐次BA日志保留实际改权覆盖、增权/减权访问、入口权重预算、对象历史来源与拒绝原因。CPU独立检查更早时间戳与可用时间、等总量误差、限幅及Final BA前后U逐元素一致。所有已运行配对的初始仿射头逐组核对。',
          '指标与既有冻结offline_eval.py交叉校验，主指标及RPE1/15/60容差1e−9。完整数值见results/scoring，原始轨迹和状态见candidate/outputs。']
    lines+=['','## 资源、证据与结论限制','',
      'CPU掩码准入13项、历史/活跃接线准入22项通过；GPU准入与资源以results/GPU_ADMISSION.json和NATIVE_PREFLIGHT.json为准。分割模型退出后才运行DROID，不把预计算成本排除后称为系统实时。',
      '官方SAM2可选连通分量后处理在缺少_C时按作者代码警告并跳过，相关警告与实际执行路径保留；没有为本实验编译扩展或修改共享环境。',
      '没有像素级真实误差标签，本轮不报告风险AUROC、概率校准或动态分割准确率。权重突变减小不能单独证明误差减小，独立轨迹的变化也不能证明反馈放大的因果机制。',
      '对象历史向对象级中位数收缩，也包含对象内部的空间平滑；没有当前帧对象聚合对照，不能把全部效果单独归因于时间记忆。普通历史组与可信历史组使用相同聚合方式。',
      'Night已有严重路径压缩；必须结合SE3、原始路径比与旋转指标解释，不能只凭Sim3称平移问题已解决。',
      '源码、权重、输入和协议身份见INPUT_LOCK.json与results/SOURCE.json；原生DROID源码为既有导出树，用逐文件SHA确认，不虚构Git HEAD。原生CUDA扩展保持原SHA。',
      '本轮只在D盘新目录生成证据，未停止其他进程，未连接、启停、重启或改写远端3090实验。','',
      '## 论文与实现','',
      '- SENTRY官方代码：https://github.com/HamadYA/SENTRY；本轮commit '+p['sam']['commit'],
      '- SENTRY方法页：https://hamadya.github.io/SENTRY/page/',
      '- SAM2Long只作为相关参考，本轮未运行：https://arxiv.org/abs/2410.16268','',
      '本轮到此结束，不自动增加模块、场景、种子、训练或远端任务。','']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    print('REVIEW_WRITTEN',len(outcomes))
if __name__=='__main__':main()
