# Clean-latest CPU replay + four-sequence E1 diagnostic

日期：2026-12-01（Asia/Shanghai）。状态：四次 E1 完成、全部完整轨迹独立评分；尺度输出先封存后评分。

执行完成不等于所有研究假设通过。Native 因果尺度对照缺少历史在线状态，明确为 N/A；不得据此宣称本轮已证明 Native 在线尺度修复。

本轮只新增四次获批 E1，未重跑 Native/Geometry，未扩大序列或种子。服务器保持开机。

## 主要结果

E1 相对 Native 在 1/4 条序列的最终 Sim3 ATE 更低，在 2/4 条序列的最终 SE3 ATE 更低。
E1 clean-latest 在线关键帧 SE3 ATE 在 2/4 条序列上低于同一 E1 的原始在线输出。
不能将单种子、四条特定序列的胜负次数解释为充分的泛化证据。

| Sequence | Native SE3 | E1 SE3 | Geometry SE3 | Native Sim3 | E1 Sim3 | Geometry Sim3 | Native KF | E1 KF |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown1 | 8.52992 | 7.62122 | 6.42208 | 0.14956 | 0.27105 | 0.29301 | 391.00000 | 388.00000 |
| downtown3 | 7.25040 | 4.73616 | 4.02345 | 0.15412 | 0.54461 | 0.46357 | 370.00000 | 402.00000 |
| bonn_crowd | 0.01379 | 0.02010 | 0.07038 | 0.01287 | 0.01442 | 0.06784 | 112.00000 | 110.00000 |
| walking_xyz | 0.08183 | 0.27631 | 0.29311 | 0.01217 | 0.01213 | 0.01192 | 100.00000 | 100.00000 |


这次结果不支持直接把 E1 替换成新的默认 Baseline：downtown1/3 的 SE3 ATE 虽下降，但 Sim3 形状误差分别从约0.150/0.154升至0.271/0.545；bonn_crowd 的两项ATE均略恶化。
walking_xyz 的 Sim3 ATE 约0.01213，与 Native 的0.01217非常接近，单种子结果不足以证明这点微小差异稳定；其全局对齐尺度却从1.3687升至12.3398，原生尺度明显压缩。这说明保持形状不等于保持尺度。

独立 UniDepth 的最终地图离线校正把 Native downtown1/3 的SE3 ATE降至约2.130/1.500，达到了米级但尚未达到亚米级；walking_xyz 则由0.08183降至0.01274。这里没有用GT拟合新尺度，但也没有证明其在线版本同样有效。
E1 的因果 clean_latest 在两条downtown上改善在线SE3，在crowd和walking上恶化；walking在线SE3由0.25990变为0.36303。最终地图上的离线校正却能把同一E1最终轨迹降至约0.01236，二者评价阶段不同，不能用后者替代前者。
因此当前判断是：保留原始Baseline；clean_latest可继续作为诊断候选，尚不满足通用在线尺度修复的准入。本轮没有进一步调参或新增实验。

![三组最终轨迹指标](THREE_ARM_COMPARISON.png)

![同一GT支持上的SE3和Sim3轨迹](THREE_ARM_TRAJECTORIES.png)

## Part 1：VIPER 离线规则验证

复用 RECOVERY-003 与 R3 D1 的观测和首次输出；零新 SLAM、零新深度推理，原始 score_v2 未修改。
新结果存入独立目录。跳过阶段切换首事件，MAD≤0.11486409730327682 且至少五个关键帧准入后，覆盖每个 timestamp 的最新 log_scale，取干净历史中位数；64帧保留全部历史，不施加旧5%爬坡。

D0 在线关键帧 ATE（旧 damped/MAD → clean-latest）：Day 10.36070→4.27379，Night 25.85846→22.40686，Rain 8.56929→3.09526，Snow 0.28188→0.21681，单位为游戏坐标单位。
Day 末尺度2.43859→1.92029，Rain 1.13434→2.33253，Night 2.03980→2.85195。Rain 锁死与 Day 末段过冲有所缓解，Night 仍显著异常。
这不是普遍成功：Snow 在最终64帧上统一使用末尺度的离线 ATE 从0.06796变为0.33242。详见 part1/FINAL_REVIEW.md、完整逐组 score_v2 与曲线。
clean_latest 是用户指定、基于已观察开发窗提出的规则，不能称为独立测试。可选平滑变体未添加，未根据评分调参。
本轮将跳过首事件、最新值历史中位数和取消旧爬坡限制作为组合候选验证，没有再分解这些规则各自的因果贡献。

## Part 2A：干预究竟改变什么

沿用先前七序列3090合同：源码43c1425b7ea02633f87d70ed0d5fdf420b89a59e及其已封存运行快照；不是历史VIPER c3414版本。两组可比性以该真实世界合同为准。
buffer560、seed43、stride1、downtown480×360、TUM/Bonn512×384，复用同一冻结PyTorch/CUDA扩展、权重与预处理。
独立包装器只在已初始化的 Frontend 主循环调用期间关闭 metric_depth_reg，用 finally 恢复；初始化、second-stage、Final BA 与 Filler 保持历史 Native 行为。
原生 Final BA 本身会临时关闭深度正则，所以“未改变 Final BA”不等于该阶段 D=1。
逐次 BA 实参已核验 Local D=0、enable_udba=True、enable_update_uncer=True。完整阶段日志与源码随包。

此比较估计的是 post-init frontend D 的总效应，包括后续关键帧选择和优化状态反馈，不能当作固定状态直接效应。
Geometry 原组同时跳过 Metric3D/FiT3D 并在多个阶段关闭 D/W/U；因此 E1 与 Geometry 的差异不能单独归因于 W/U。
若 E1 保持形状，这只支持这些序列上关闭主循环 D 仍可维持形状；若退化，则应结合关键帧变化分析，不能武断归因于网络深度或动态权重其中之一。

## Part 2B：外部深度只做尺度诊断

UniDepthV2 使用本地既有权重、原生FP32、batch1、resolution_level0；未下载或替换模型。只为 Native 与 E1 实际需要的时间戳生成一次缓存，不反馈给 BA。
官方数据集 CPU 去畸变→resize→crop→RGB 的适配器与 Native 的973个关键帧图像逐位一致，K_out/8与DepthVideo完全一致。
另外对 E1 实际保存的 1000 张关键帧图像逐位核验，并检查四次运行所有输入帧的 K_out，全部一致；Native/E1配置差异仅限冻结允许的路径和组名，详见CONFIG_EQUIVALENCE_AUDIT.json。
downtown有效 K_out=[276.93625,280.32800,233.43427,176.53978]，未错误使用原图fx893.34。其余K见INPUT_ADAPTER_VERIFICATION.json。
几何支持、低分辨率先验采样及MAD阈值沿用封存定义。长序列 clean_latest 容量80，观测窗12。
half_log_difference 使用观察上下文RGB时间中点，属于诊断统计，不用于重新调整规则。

| Sequence | Method | Stage | SE3 ATE | Sim3 ATE | Fitted scale | Raw path ratio |
| --- | --- | --- | --- | --- | --- | --- |
| downtown1 | e1_CAUSAL_CLEAN_LATEST_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 2.18627 | 0.77034 | 1.22444 | 0.80532 |
| downtown1 | e1_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 2.30596 | 0.27105 | 1.27688 | 0.78066 |
| downtown1 | e1_RAW_final | FINAL_FULL_TRAJECTORY | 7.62122 | 0.27105 | 0.58099 | 1.71573 |
| downtown1 | e1_RAW_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 8.00851 | 0.39896 | 0.58298 | 1.74596 |
| downtown1 | e1_TERMINAL_CAUSAL_SCALE_OFFLINE_final | FINAL_FULL_TRAJECTORY | 3.07126 | 0.27105 | 1.40783 | 0.70805 |
| downtown1 | native_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 2.12964 | 0.14956 | 1.25175 | 0.79329 |
| downtown1 | native_RAW_final | FINAL_FULL_TRAJECTORY | 8.52992 | 0.14956 | 0.55328 | 1.79475 |
| downtown3 | e1_CAUSAL_CLEAN_LATEST_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 1.28456 | 0.28257 | 0.86461 | 1.18292 |
| downtown3 | e1_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 1.83365 | 0.54461 | 0.83113 | 1.19680 |
| downtown3 | e1_RAW_final | FINAL_FULL_TRAJECTORY | 4.73616 | 0.54461 | 0.64685 | 1.53775 |
| downtown3 | e1_RAW_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 4.44931 | 0.47912 | 0.64375 | 1.54978 |
| downtown3 | e1_TERMINAL_CAUSAL_SCALE_OFFLINE_final | FINAL_FULL_TRAJECTORY | 1.90015 | 0.54461 | 0.82560 | 1.20483 |
| downtown3 | native_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 1.50009 | 0.15412 | 0.85264 | 1.17063 |
| downtown3 | native_RAW_final | FINAL_FULL_TRAJECTORY | 7.25040 | 0.15412 | 0.54359 | 1.83616 |
| bonn_crowd | e1_CAUSAL_CLEAN_LATEST_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 0.06352 | 0.04832 | 0.70411 | 1.76733 |
| bonn_crowd | e1_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 0.01702 | 0.01442 | 0.91917 | 1.80494 |
| bonn_crowd | e1_RAW_final | FINAL_FULL_TRAJECTORY | 0.02010 | 0.01442 | 1.15768 | 1.43308 |
| bonn_crowd | e1_RAW_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 0.04966 | 0.04846 | 0.90064 | 1.37956 |
| bonn_crowd | e1_TERMINAL_CAUSAL_SCALE_OFFLINE_final | FINAL_FULL_TRAJECTORY | 0.01837 | 0.01442 | 0.90040 | 1.84257 |
| bonn_crowd | native_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 0.01673 | 0.01287 | 0.90597 | 1.85858 |
| bonn_crowd | native_RAW_final | FINAL_FULL_TRAJECTORY | 0.01379 | 0.01287 | 1.05062 | 1.60269 |
| walking_xyz | e1_CAUSAL_CLEAN_LATEST_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 0.36303 | 0.24252 | 0.40242 | 1.11311 |
| walking_xyz | e1_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 0.01236 | 0.01213 | 0.99218 | 1.48892 |
| walking_xyz | e1_RAW_final | FINAL_FULL_TRAJECTORY | 0.27631 | 0.01213 | 12.33983 | 0.11972 |
| walking_xyz | e1_RAW_online | ONLINE_FIRST_EMISSION_KEYFRAMES | 0.25990 | 0.23418 | 2.41263 | 0.21733 |
| walking_xyz | e1_TERMINAL_CAUSAL_SCALE_OFFLINE_final | FINAL_FULL_TRAJECTORY | 0.01372 | 0.01213 | 0.97913 | 1.50877 |
| walking_xyz | native_OFFLINE_GLOBAL_SCALE_final | FINAL_FULL_TRAJECTORY | 0.01274 | 0.01217 | 0.98758 | 1.50554 |
| walking_xyz | native_RAW_final | FINAL_FULL_TRAJECTORY | 0.08183 | 0.01217 | 1.36873 | 1.08629 |


![尺度层的分阶段SE3误差](SCALE_LAYER_SE3_COMPARISON.png)

![因果尺度与冻结准入门限](E1_CAUSAL_SCALE_AND_GATE.png)

## 在线与离线证据边界

历史 Native 没有保存逐事件前端地图和首次位姿输出时间，故 Native 因果尺度与在线ATE为N/A；没有将最终地图倒填为在线状态，也没有偷偷重跑 Native。
E1 在线结果来自真实前端事件的已沉淀关键帧、以及首次输出位姿。新尺度仅作用于新输出平移增量，原生BA和旋转不变；这可改变输出轨迹形状，不是对最终轨迹拟合一个全局尺度。
首次准入前的位姿会延迟到初始化后输出；精确延迟与覆盖率保留在CAUSAL_TRACE.json，不能宣称零延迟在线系统。
E1_TERMINAL_CAUSAL_SCALE_OFFLINE_final 是把最后因果尺度统一作用于最终轨迹的离线诊断；它不能代替在线流。OFFLINE_GLOBAL_SCALE 使用完整最终地图，同样不能冒充在线证据。
全局正尺度变换保持Sim3形状误差和旋转RPE不变，此不变量已逐组检查。
UniDepth/VO一致性不是独立物理GT；深度的域偏差仍可使尺度校正过头或不足。
这里的独立深度来源指未用本轮GT拟合且没有反馈到原生BA，不等于已证明这些真实序列与UniDepth预训练集完全不重叠；本轮未重新开展预训练重叠审计。
“干净”仅表示通过本轮几何支持和跨帧MAD门控，不保证深度正确或场景静态。低离散度也可能对应共同尺度偏差。
clean_latest保存的是各时间戳最后一次准入时的尺度值；当地图整体尺度随BA变化时，不同历史条目的观测年代可能不同，80帧容量只限制历史长度，不能自动证明消除了这种状态混合。

## 评分合同与局限

每条轨迹分别计算一个SE3与一个全局Sim3，RPE1/15不逐段拟合尺度。raw_path_ratio只在相同GT配对时间支持计算，同时受位姿抖动、GT噪声和运动幅度影响，不等同于全局尺度。
downtown GT稀疏（689/1427、682/1438），固定RGB lag与关联GT sample lag分别保留配对数，不混为一个帧间隔。
downtown相机与GT传感器局部姿态基变换尚未独立确立；原始旋转RPE及平移RPE方向解释带此局限，不能将巨大RPE直接称为旋转跟踪失败。
Bonn保留官方T_ROS/Tm及首帧归一化，Tm含约1.0593相似尺度，分数按官方变换后GT约定报告，不与未经处理的mocap米制分数无条件等同。
显存为1Hz nvidia-smi采样峰值，可能漏短尖峰。运行耗时包含观测写入、无损回读、Final BA和Filler；不是纯GPU推理速度。
GT只用于独立评分和原生官方离线评价，不反馈到BA或新尺度估计。输入选择沿用已冻结官方RGB/Depth/GT关联，不能声称数据读取阶段完全没有GT元数据。

## 保存和停止

所有旧资产、权重、冻结扩展、既有Native/Geometry结果保持不变；本轮新结果无损回传并核验SHA。
仅在完整本地副本验证且进程退出、无活动引用后回收本轮远端NPZ/staging副本，原始归档和历史结果未清理。
数据盘硬性保留10GiB。17项CPU合同测试通过；原始运行与新增I/O的完整日志、状态、归档清单和SHA证据均保留。
公开包不含原始RGB/GT、权重、环境二进制和大张量块，提供其SHA与本地保留路径。完整评审ZIP与展开文件一起发布。
本阶段结束，不扩大实验，不开发新算法，不关闭实例。
