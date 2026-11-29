"""Render an evidence-first Chinese research review from sealed tables."""
import csv
import json
import numpy as np
from common import ROOT, plan, read, sha, write


def table(headers, rows):
    lines = ['|' + '|'.join(headers) + '|', '|' + '|'.join(['---'] * len(headers)) + '|']
    for row in rows:
        lines.append('|' + '|'.join(str(value) for value in row) + '|')
    return '\n'.join(lines)


def main():
    protocol = plan()
    diagnosis = read(ROOT / 'results/DIAGNOSIS_DECISION.json')
    complete = (ROOT / 'results/SCORING_COMPLETE.json').exists()
    score = read(ROOT / 'results/SCORING_COMPLETE.json') if complete else None
    zero = read(ROOT / 'results/ZERO_CONTROL_SCORING_COMPLETE.json') if (ROOT / 'results/ZERO_CONTROL_SCORING_COMPLETE.json').exists() else None
    lines = ['# UniDepthV2 在线滑动窗口尺度约束：本地先导实验', '',
             '日期：2026-11-30。数据为 VIPER Train 已有 Day004、Night010、Rain031、Snow034 四个64帧窗口；seed43；640×360；stride1；buffer96。所有平移误差均为 VIPER 游戏单位，未认证为米。', '']
    if complete:
        verdict = '通过本轮预设的探索门槛，仍需要独立窗口和多种子验证。' if score['temporal_scale_gate_passed'] else '未通过本轮预设的探索门槛，现有结果不支持将时变尺度版本作为通用改进。'
        if zero is not None and zero['temporal_wins_vs_zero'] < 3:
            verdict += ' 零尺度同构对照未给出跨至少3个窗口的额外支持。'
        lines += [f'**状态：R3 的16/16核心条件完成，另完成{zero["extra_runs"] if zero else 0}组零尺度同构对照。{verdict}**', '',
                  '本轮同时保留两次早期工程中断：R1 在原版初始化时 CUDA OOM；R2 完成白天64帧在线跟踪和 Final BA，但新增检查误拦截了离线 Filler 的临时乱序队列。两轮都在首次错误后停止，没有将它们计为完整成功或删去记录。R3 复用了既有本地成功脚本的0.8显存分配上限，并只修正 Filler 阶段的检查；没有据 GT 调参。核心计划加两次工程中断共18次启动；计入4组补充对照后共22次启动、20条完整轨迹。', '']
    else:
        lines += ['状态：完成四个原版在线诊断；按预设门槛未启动后续对比。', '']
    lines += ['## 1. 实际复用与新增部分', '',
              '- DROID-W：直接使用冻结 c3414af6 原生 Tracker、图连接、UBA、U、Final BA 和 Filler，保持原有迭代数、内参、网络权重与 gamma_depth=0.01。未编译或替换 BA 扩展。',
              '- UniDepthV2：复用已校验的官方单图 ViT-L、已知 K、resolution_level=0 深度缓存；按当前时间戳惰性读取。没有将其 confidence 冒充已校准概率或接入 U。',
              '- 尺度观测：直接复用前轮 `scale_math.py` 的多视几何支持和每关键帧中位数 log(先验深度×地图逆深度)。几何支持沿用两邻居、一致性5%、往返1低分辨率像素、视差角0.5°、每帧100像素、至少5帧。它证明内部一致性，不证明静态或真值准确。',
              '- 新增：一个 SciPy Huber 小规模 log 尺度状态求解和实例级 BA 参数适配层；不重写位姿求解器。HI-SLAM2 的对齐/几何交替思想用作方法参考，并未声称复现其完整系统或数值结果。', '',
              '具体源码路径在 `PROTOCOL.json` 的 reuse 字段中；输入/缓存/上游源码哈希见 `INPUT_LOCK.json`，执行前代码哈希见 `EXECUTION_CODE_LOCK.json`。', '',
              '## 2. 在线因果边界与局部一致性', '',
              '每个新输入的第一次前端主循环 BA 前，取此前至多12个已经优化过的关键帧，排除当前候选关键帧。对窗口内的当前地图与 UniDepth 深度计算尺度观测。SHARED_SCALE 使用窗口共用一个尺度；TEMPORAL_SCALE 使用每关键帧一个尺度，并惩罚相邻尺度变化，按真实时间戳间隔调节平滑。两者都限制单个输入事件提出的深度尺度修正为[0.8,1.25]。', '',
              '将当前前缀地图的逆深度 d 生成目标 d×exp(−x)，在原生 BA 的深度先验参数副本中替换已准入关键帧的目标。本输入后续 BA 沿用同一批冻结目标。位姿和地图由原生 UBA 在既有重投影图、历史连接与锚点下共同求解；观察器不直接缩放轨迹坐标，也不直接改写地图、U 或原生先验存储。', '',
              '该原型平滑的是**当前地图坐标尺度下的残余修正**，属于固定滞后窗口状态；不是已实现的贝叶斯滤波器，也未建立完整的全局地图变形或回环一致性保证。它能否修正局部漂移，由下述在线误差和几何诊断判断。', '',
              '## 3. 先按时间截断诊断', '',
              '以下每个运动样本来自当时前端状态的最后两个关键帧。GT 仅由采集封存后的独立 CPU 脚本读取，没有进入观察器或优化。距离比的变化也可能来自方向、匹配或运动估计误差，不能据此断言误差只有尺度。', '',
              table(['环境', '初始化后运动样本', 'GT/估计距离比P25', 'P75', 'log比IQR', '有效尺度观测事件', '进入探索门槛'],
                    [[r['environment'], r['post_bootstrap_motions'], f"{r['motion_scale_p25']:.4f}" if r['motion_scale_p25'] is not None else '无',
                      f"{r['motion_scale_p75']:.4f}" if r['motion_scale_p75'] is not None else '无',
                      f"{r['motion_log_scale_IQR']:.4f}" if r['motion_log_scale_IQR'] is not None else '无',
                      r['supported_observer_events'], '是' if r['passes_development_drift_gate'] else '否'] for r in diagnosis['summaries']]), '',
              '门槛预先设为：至少一个窗口有≥4个初始化后运动样本，且 log 距离比 IQR > log(1.1)。这是开发阶段假设准入，不是独立验证集筛选。所有四个窗口均保留，未按效果替换。', '']
    if complete:
        with (ROOT / 'results/ALL_METRICS.csv').open(encoding='utf-8-sig', newline='') as handle:
            metrics = list(csv.DictReader(handle))
        with (ROOT / 'results/RESOURCES.csv').open(encoding='utf-8-sig', newline='') as handle:
            resources = list(csv.DictReader(handle))
        with (ROOT / 'results/CAUSALITY_AND_PRIOR_AUDITS.csv').open(encoding='utf-8-sig', newline='') as handle:
            audits = list(csv.DictReader(handle))
        state_rows = []
        for window in protocol['windows']:
            for arm in ['SHARED_SCALE', 'TEMPORAL_SCALE']:
                run = ROOT / 'outputs' / (window['window'] + '__' + arm + '_seed43_001')
                events = [read(p) for p in sorted((run / 'observations').glob('*.json'))]
                fitted = [e for e in events if e['log_scales'] is not None]
                spans = [float(np.ptp(e['log_scales'])) for e in fitted]
                states = sum(len(e['log_scales']) for e in fitted)
                bounded = sum(e.get('scales_at_bound', 0) for e in fitted)
                state_rows.append(dict(environment=window['environment'], arm=arm, fitted_events=len(fitted),
                      state_count=states, bounded_states=bounded, bounded_fraction=bounded/states if states else 0.,
                      events_with_log_span_over_001=sum(v > .01 for v in spans),
                      median_within_window_log_span=float(np.median(spans)) if spans else None))
        write(ROOT / 'results/STATE_ACTIVITY_AUDIT.json', state_rows)
        labels = dict(BASE='原版', UNIDEPTH='UniDepth直接替换', SHARED_SCALE='窗口共用尺度', TEMPORAL_SCALE='时变平滑尺度')
        primary = [r for r in metrics if r['stage'] == 'CAUSAL_EMITTED_COMMON_KF']
        lines += ['## 4. 主结果：在线已输出位姿', '',
                  '每个窗口使用四种方法共同的真实关键帧时间戳集合。初始化的首批位姿在初始化结束后才首次输出；之后仅保存当时输出，不用后续 BA 改写过去的已输出记录。相邻共同关键帧间隔可变，但所有方法使用完全相同的配对；间隔列表随结果导出。表中局部位移误差是前一相机坐标系中的原始相对平移 RMSE，不为每段拟合尺度。', '',
                  table(['环境', '方法', '共同KF数', '局部位移RMSE↓', '局部旋转RMSE(°)↓', 'SE3 ATE↓', 'Sim3 ATE↓'],
                        [[r['environment'], labels[r['arm']], r['points'], f"{float(r['adjacent_common_kf_raw_translation_rmse']):.6f}",
                          f"{float(r['adjacent_common_kf_raw_rotation_rmse_deg']):.4f}", f"{float(r['ate_se3_rmse']):.6f}",
                          f"{float(r['ate_sim3_rmse']):.6f}"] for r in primary]), '',
                  f"时变版本的局部位移误差较原版改善 {sum(r['temporal_beats_base'] for r in score['comparisons'])}/4 窗口，较共用尺度改善 {sum(r['temporal_beats_shared'] for r in score['comparisons'])}/4。预设门槛{'通过' if score['temporal_scale_gate_passed'] else '失败'}：要求两项比较分别至少赢3/4窗口，且任一窗口 Sim3 ATE 相比原版不得恶化超过10%，完成率不降低。", '',
                  '共同集合仅覆盖所有方法都输出的关键帧，可能存在保留选择偏差。因此完整64帧结果同时列出，但其离线属性不能替代本节的在线结论。', '',
                  '## 5. 次结果：离线 Final BA＋Filler 完整64帧', '',
                  table(['环境', '方法', 'Sim3 ATE↓', 'SE3 ATE↓', '原始RPE15平移↓', '路程/GT'],
                        [[r['environment'], labels[r['arm']], f"{float(r['ate_sim3_rmse']):.6f}", f"{float(r['ate_se3_rmse']):.6f}",
                          f"{float(r['raw_rpe15_translation_rmse']):.6f}", f"{float(r['raw_path_ratio']):.4f}"]
                         for r in metrics if r['stage'] == 'OFFLINE_FINAL64']), '',
                  'Sim3 拟合一次全局尺度，主要反映形状；SE3 与原始 RPE 保留尺度敏感性。另有前端结束时的共同保留关键帧结果，见 ALL_METRICS.csv 中 FRONTEND_RETAINED_COMMON_KF。', '',
                  '## 6. 时间与审计', '',
                  table(['方法', '缓存跟踪平均秒/64输入', '观察器总秒/运行均值', '观察器事件P95秒最大值', '峰值allocated最大GiB'],
                        [[labels[arm], f"{np.mean([float(r['cache_backed_tracking_seconds']) for r in resources if r['arm']==arm]):.3f}",
                          f"{np.mean([float(r['observer_seconds']) for r in resources if r['arm']==arm]):.3f}",
                          f"{max(float(r['observer_p95_seconds']) for r in resources if r['arm']==arm):.4f}",
                          f"{max(float(r['peak_allocated_bytes']) for r in resources if r['arm']==arm)/1024**3:.3f}"] for arm in protocol['arms']]), '',
                  '这些时间包含观察与状态写盘，但使用预先计算的深度/特征缓存；未并发运行 UniDepthV2 推理，不构成端到端实时速度证据。原版也运行只读观察器以收集诊断，因此不是无观测器的裸跟踪速度。', '',
                  f"{len(audits)} 条运行通过未来读取、目标阶段、原生先验存储检查；各运行抽取一个封存前缀重算尺度观测，确认可以仅从当时数据得到同一观测（float32存储容差1e-5）。这不是 native CUDA 的逐位重复性证明。", '',
                  table(['环境', '尺度方案', '替换先验BA调用', '触及尺度边界的状态数'],
                        [[r['window'], labels[r['arm']], r['target_ba_calls'], r['observations_at_scale_bound']]
                         for r in audits if r['arm'] in {'SHARED_SCALE', 'TEMPORAL_SCALE'}]), '',
                  table(['环境', '方案', '拟合事件数', '状态触边比例', '窗口内log尺度跨度>0.01事件数'],
                        [[r['environment'], labels[r['arm']], r['fitted_events'], f"{100*r['bounded_fraction']:.1f}%",
                          r['events_with_log_span_over_001']] for r in state_rows]), '',
                  '## 7. 证据限制与下一步', '',
                  '- 四个窗口均属于此前已看过结果的开发窗口；单种子；不是盲测，不证明跨场景泛化。原生 CUDA 跟踪同seed也可能改变关键帧集合，单次差值不能作为稳定因果效应的最终证书。',
                  '- 先验来源与地图可能共享模型偏差；没有像素深度GT，不能判断尺度观测误差由 UniDepth、地图深度还是动态区域造成。',
                  '- 突变限制会让大尺度误差饱和，限制局部/共用尺度的可分性。触边次数全部报告，未按 GT 放宽上限或修改平滑系数。',
                  '- 方向和匹配错误仍需几何约束处理。本轮保留原生几何与U，不声称仅靠尺度可修复所有形变；尚未加入回环或全局地图变形。', '',
                  '若探索门槛通过，下一步应冻结实现并做独立窗口、多种子与真实 UniDepth 推理延迟验证；若失败，应先分析观测支持、尺度触边与几何误差，不直接进入正式大规模实验。', '']
        if zero is not None:
            with (ROOT / 'results/ZERO_CONTROL_COMMON_METRICS.csv').open(encoding='utf-8-sig', newline='') as handle:
                zero_metrics = list(csv.DictReader(handle))
            labels['MAP_SHAPE_ZERO'] = '地图形状＋零尺度修正'
            lines += ['## 7.1 补充的零尺度同构对照', '',
                      '代码审查发现，在 x=0 时，把原始单图深度目标换成当前地图形状也改变了正则项。为区分这种正则化变化与尺度观测的作用，在查看新对比的GT分数前冻结 ZERO_CONTROL_ADDENDUM.json，追加四个 MAP_SHAPE_ZERO 条件。其前缀观测、几何准入、冻结目标、干预阶段和原生 BA 完全一致，只令修正尺度恒为1。原16组代码、参数和四方共同集合主门槛不变。', '',
                      '下面另用五种方法共同的时间戳集合，因此数值不能直接与上面的四方集合相减。', '',
                      table(['环境', '方法', '五方共同KF数', '局部位移RMSE↓', 'SE3 ATE↓', 'Sim3 ATE↓'],
                            [[r['environment'], labels[r['arm']], r['common_points'], f"{float(r['local_translation_rmse']):.6f}",
                              f"{float(r['se3_ate']):.6f}", f"{float(r['sim3_ate']):.6f}"] for r in zero_metrics]), '',
                      f"时变尺度相对零尺度同构对照，局部位移误差改善 {zero['temporal_wins_vs_zero']}/4 窗口。零尺度也可能优于原版，说明 BASE→尺度版本的差异不能全部归因于尺度估计；TEMPORAL→SHARED 比较更直接检验时变自由度。单种子限制仍然存在。", '']
        if (ROOT / 'results/OBSERVATION_DIAGNOSTICS.json').exists():
            observation = read(ROOT / 'results/OBSERVATION_DIAGNOSTICS.json')
            lines += ['## 7.2 尺度观测与运动误差的事后诊断', '',
                      '在原版已经封存的同一个历史窗口内，对照 UniDepth/地图深度比与 GT/估计相邻运动距离比。没有把后者送入优化，也没有据此修改参数。二者并不等价：地图/运动可能含非尺度错误，深度模型单位也未独立标定到游戏单位。', '',
                      table(['环境', '事件数', '尺度变化Spearman相关', '按游戏单位定义的修正符号相反比例', '中位运动方向误差(°)'],
                            [[r['environment'], r['events'], f"{r['spearman_prior_vs_motion_scale']:.3f}" if r['spearman_prior_vs_motion_scale'] is not None else '无',
                              f"{100*r['opposite_correction_sign_fraction']:.1f}%", f"{r['median_motion_direction_error_degrees']:.3f}"]
                             for r in observation['summaries']]), '',
                      '这表明“深度比观测就是需要的局部运动尺度”在这些窗口中不能直接成立；夜间、雨天也有明显方向误差，标量尺度不能消除该分量。相关性只作描述，窗口高度重叠，不提供独立样本显著性证据，也不能据此确定退化的唯一根因。后续优先核对尺度观测可靠性、单位偏差与几何支持，再决定是否扩大时变状态。', '']
        if (ROOT / 'results/GEOMETRY_SUPPORT_AUDIT.csv').exists():
            with (ROOT / 'results/GEOMETRY_SUPPORT_AUDIT.csv').open(encoding='utf-8-sig', newline='') as handle:
                geo_rows = list(csv.DictReader(handle))
            lines += ['## 7.3 地图内部几何一致性代理', '',
                      '取前端结束、Final BA之前的地图，在五种方法共同保留的相同关键帧集合上复算双视角深度/往返投影支持。每窗口的时间戳、邻居与像素总数一致。比例高不代表外部运动正确，也不代表已建立全局或回环一致性保证。', '',
                      table(['环境', '方法', '共同保留KF数', '满足双视角几何支持比例'],
                            [[r['environment'], labels.get(r['arm'], r['arm']), r['common_retained_keyframes'],
                              f"{100*float(r['support_fraction']):.2f}%"] for r in geo_rows]), '']
    lines += ['## 8. 复现与文件', '',
              '入口：`test_cpu.py`、`run_phase.py --phase baseline`、`diagnose_cpu.py`、`run_phase.py --phase comparison`、`score_cpu_serialization_fix.py`，补充对照为 `run_zero_phase.py` 和 `score_zero_cpu.py`。原评分入口因numpy时间戳JSON序列化中断，修正版只转为Python int，公式、数据和冻结旧文件均未改动，见 ANALYSIS_SERIALIZATION_FIX.json。既有 one-shot 标记防止覆盖；复现应复制到新的独立输出目录并保留原结果。依赖已有本地 WSL droid-w 环境、冻结权重和缓存；交付不包含原始图像、模型权重或环境。', '',
              '- PROTOCOL.json：预注册窗口、超参数、因果边界、比较门槛。',
              '- results/BASELINE_PREFIX_MOTIONS.csv：按时间截断的运动诊断。',
              '- results/CAUSAL_PRIMARY_METRICS.csv：在线主结果。',
              '- results/ALL_METRICS.csv：在线、前端终态、离线Final64三种口径。',
              '- results/CAUSALITY_AND_PRIOR_AUDITS.csv：未来信息与原生存储审计。',
              '- outputs/：原始prefix状态、观测、逐BA记录和封存收据；原件保留在本地。', '',
              '参考：[在线贝叶斯尺度估计](https://arxiv.org/abs/1711.02768)提供局部尺度状态的先例；[HI-SLAM2](https://arxiv.org/html/2411.17982v2)提供对齐与几何交替优化的依据。两者的论文成绩不作为本实验成绩。', '']
    (ROOT / 'FINAL_REVIEW.md').write_text('\n'.join(lines), encoding='utf-8')
    write(ROOT / 'results/REPORT_RECEIPT.json', dict(status='COMPLETE', report_sha256=sha(ROOT / 'FINAL_REVIEW.md'),
          protocol_sha256=sha(ROOT / 'PROTOCOL.json'), score_sha256=sha(ROOT / 'results/SCORING_COMPLETE.json') if complete else None))
    print('REPORT_WRITTEN', ROOT / 'FINAL_REVIEW.md')


if __name__ == '__main__':
    main()
