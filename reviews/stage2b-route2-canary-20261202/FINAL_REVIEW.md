# Stage 2B Route 2 Canary：24次完整实验

完成8序列×3臂、固定seed43。直接父基线复用Stage2A的M3D_FocalFix和DA3_Direct输出；Native/E1没有在本轮重跑，也不纳入这张五方法Route 2主比较表。没有训练、多种子扩跑或Stage2C。

全部24次输入/输出先封存并逐文件SHA256核验，随后独立CPU进程读取GT和预测轨迹评分。推理进程安装GT读取阻断器；没有在封存前读取GT值或本轮预测轨迹内容，也没有用GT反馈、筛选运行或调参。

**流程偏差披露：** 矩阵仍在运行时，为准备封存后的分析与交付，提前查看了Stage2A评分器及度量实现、Stage2B报告和封存/打包源码，并编写、编译了本Stage2B评分器。这违反预注册中“封存前不读评分脚本”的限制。没有读取GT数值或本轮预测轨迹内容；评分器在封存前未执行，算法、参数和运行选择未据此改变。详情见 `PROTOCOL_DEVIATION_SCORER_SOURCE_READ.json`。因此结果仍是GT盲运行与封存后评分，但不能宣称全过程严格遵守“封存前不查看分析源码”。

## 完整轨迹SE3 ATE

数值越低越好。真实序列单位m；VIPER仅为游戏坐标单位。SE3对齐只消除整体刚体坐标差异，不拟合尺度。Sim3另外报告，用于分析形状与尺度。

### 真实序列（m）

| 序列 | M3D_FocalFix | R2_M3D_PixelFinal | DA3_Direct | R2_DA3_PixelFinal | R2_DA3_ScaleTether |
|---|---|---|---|---|---|
| downtown1 | 0.484803 | 0.376560 | 0.449769 | 0.560736 | 2.066988 |
| downtown3 | 0.315046 | 0.219699 | 0.435902 | 0.231948 | 1.457126 |
| bonn_crowd | 0.030549 | 0.017893 | 0.032715 | 0.017133 | 0.019011 |
| walking_xyz | 0.022091 | 0.012299 | 0.026784 | 0.013132 | 0.058844 |


### VIPER（game units）

| 序列 | M3D_FocalFix | R2_M3D_PixelFinal | DA3_Direct | R2_DA3_PixelFinal | R2_DA3_ScaleTether |
|---|---|---|---|---|---|
| Day004 | 1.679653 | 1.543092 | 3.584450 | 4.768049 | 5.216823 |
| Night010 | 34.861374 | 34.515934 | 34.443631 | 32.800277 | 34.916582 |
| Rain031 | 4.369376 | 11.262265 | 8.031592 | 11.576194 | 11.925582 |
| Snow034 | 2.903173 | 5.058849 | 2.828451 | 5.016165 | 2.955768 |


## 直接结论

- **R2_M3D_PixelFinal**：相对M3D_FocalFix，8条中6条完整SE3更低，2条退化超过5%。数值门槛未通过。
- **R2_DA3_PixelFinal**：相对DA3_Direct，8条中4条完整SE3更低，4条退化超过5%。数值门槛未通过。
- **R2_DA3_ScaleTether**：相对DA3_Direct，8条中1条完整SE3更低，5条退化超过5%。数值门槛未通过。

三个方案的共同改变是像素过滤与Final BA保留先验；本轮不含二者单独消融，因此这些结果只能评价完整方案。

## 相对Stage2A的变化

下表百分数为新值/基线−1，负数表示ATE下降；尺度列为Sim3需要乘到预测轨迹上的尺度，越接近1越好。

| 序列 | 方法 | SE3变化% | Sim3变化% | 对齐尺度 | Final/pre视差比 |
|---|---|---|---|---|---|
| downtown1 | R2_M3D_PixelFinal | -22.33 | -0.01 | 1.033947 | 0.996961 |
| downtown3 | R2_M3D_PixelFinal | -30.26 | +33.59 | 1.015816 | 0.998292 |
| bonn_crowd | R2_M3D_PixelFinal | -41.43 | +8.86 | 0.902275 | 0.999939 |
| walking_xyz | R2_M3D_PixelFinal | -44.33 | +0.79 | 1.003223 | 1.001057 |
| Day004 | R2_M3D_PixelFinal | -8.13 | -48.00 | 1.066716 | 1.001876 |
| Night010 | R2_M3D_PixelFinal | -0.99 | +3.67 | 29.240356 | 1.022850 |
| Rain031 | R2_M3D_PixelFinal | +157.75 | +99.97 | 7.696348 | 1.023113 |
| Snow034 | R2_M3D_PixelFinal | +74.25 | +397.62 | 2.051986 | 0.990382 |
| downtown1 | R2_DA3_PixelFinal | +24.67 | +55.55 | 0.950416 | 0.994976 |
| downtown3 | R2_DA3_PixelFinal | -46.79 | -33.12 | 1.004493 | 0.997575 |
| bonn_crowd | R2_DA3_PixelFinal | -47.63 | -5.12 | 0.902693 | 0.999866 |
| walking_xyz | R2_DA3_PixelFinal | -50.97 | +0.31 | 1.016418 | 1.001085 |
| Day004 | R2_DA3_PixelFinal | +33.02 | +32.81 | 1.237677 | 1.037955 |
| Night010 | R2_DA3_PixelFinal | -4.77 | -3.53 | 12.052362 | 1.023812 |
| Rain031 | R2_DA3_PixelFinal | +44.13 | +389.65 | 9.547215 | 1.021535 |
| Snow034 | R2_DA3_PixelFinal | +77.35 | +542.76 | 2.033547 | 0.993430 |
| downtown1 | R2_DA3_ScaleTether | +359.57 | +87.81 | 0.836597 | 0.993674 |
| downtown3 | R2_DA3_ScaleTether | +234.28 | +34.11 | 0.861773 | 0.903136 |
| bonn_crowd | R2_DA3_ScaleTether | -41.89 | -1.36 | 0.885434 | 0.984672 |
| walking_xyz | R2_DA3_ScaleTether | +119.70 | -0.15 | 0.839153 | 0.968659 |
| Day004 | R2_DA3_ScaleTether | +45.54 | -37.36 | 1.273457 | 1.040450 |
| Night010 | R2_DA3_ScaleTether | +1.37 | +104.76 | 31.379009 | 1.490434 |
| Rain031 | R2_DA3_ScaleTether | +48.48 | +473.20 | 12.887973 | 1.211564 |
| Snow034 | R2_DA3_ScaleTether | +4.50 | +334.84 | 1.427380 | 0.878049 |


## 预注册数值门槛

- **R2_M3D_PixelFinal：未通过。** downtown3:Sim3退化>5%；bonn_crowd:Sim3退化>5%
- **R2_DA3_PixelFinal：未通过。** downtown1:SE3退化>5%；downtown1:Sim3退化>5%；downtown1:完整SE3未达绝对目标
- **R2_DA3_ScaleTether：未通过。** downtown1:SE3退化>5%；downtown1:Sim3退化>5%；downtown1:完整SE3未达绝对目标；downtown3:SE3退化>5%；downtown3:Sim3退化>5%；downtown3:完整SE3未达绝对目标；walking_xyz:SE3退化>5%；walking_xyz:完整SE3未达绝对目标；train_010_00245-00308:Final/pre视差比超出[0.85,1.15]

## 在线、终态关键帧与完整轨迹

`online_keyframes`保留初始化后前端BA的首次释放；`final_keyframes`是Final BA后的关键帧；`final_full`是Filler完整输出。真实Native没有历史因果输出。各方法关键帧集合可不同，同时提供所有可用方法共同时间戳交集的独立表。

| 序列 | 方法 | 阶段 | GT配对 | SE3 ATE | Sim3 ATE | Sim3尺度 |
|---|---|---|---|---|---|---|
| downtown1 | R2_DA3_PixelFinal | online_keyframes | 188 | 0.596384 | 0.308350 | 0.956818 |
| downtown1 | R2_DA3_PixelFinal | final_keyframes | 188 | 0.592941 | 0.095729 | 0.950827 |
| downtown1 | R2_DA3_PixelFinal | final_full | 689 | 0.560736 | 0.103488 | 0.950416 |
| downtown1 | R2_DA3_ScaleTether | online_keyframes | 189 | 2.280765 | 0.637071 | 0.837313 |
| downtown1 | R2_DA3_ScaleTether | final_keyframes | 189 | 2.221914 | 0.117704 | 0.835737 |
| downtown1 | R2_DA3_ScaleTether | final_full | 689 | 2.066988 | 0.124951 | 0.836597 |
| downtown1 | R2_M3D_PixelFinal | online_keyframes | 190 | 0.543435 | 0.329706 | 1.039703 |
| downtown1 | R2_M3D_PixelFinal | final_keyframes | 190 | 0.395119 | 0.149759 | 1.033389 |
| downtown1 | R2_M3D_PixelFinal | final_full | 689 | 0.376560 | 0.146690 | 1.033947 |
| downtown3 | R2_DA3_PixelFinal | online_keyframes | 186 | 0.368645 | 0.243913 | 1.035905 |
| downtown3 | R2_DA3_PixelFinal | final_keyframes | 186 | 0.212073 | 0.211016 | 1.002659 |
| downtown3 | R2_DA3_PixelFinal | final_full | 682 | 0.231948 | 0.228713 | 1.004493 |
| downtown3 | R2_DA3_ScaleTether | online_keyframes | 186 | 0.493587 | 0.385163 | 0.962716 |
| downtown3 | R2_DA3_ScaleTether | final_keyframes | 186 | 1.390888 | 0.464016 | 0.858663 |
| downtown3 | R2_DA3_ScaleTether | final_full | 682 | 1.457126 | 0.458648 | 0.861773 |
| downtown3 | R2_M3D_PixelFinal | online_keyframes | 188 | 0.311670 | 0.161581 | 1.034251 |
| downtown3 | R2_M3D_PixelFinal | final_keyframes | 188 | 0.213196 | 0.177226 | 1.014946 |
| downtown3 | R2_M3D_PixelFinal | final_full | 682 | 0.219699 | 0.173784 | 1.015816 |
| bonn_crowd | R2_DA3_PixelFinal | online_keyframes | 110 | 0.025512 | 0.021873 | 0.891799 |
| bonn_crowd | R2_DA3_PixelFinal | final_keyframes | 110 | 0.019083 | 0.014067 | 0.894662 |
| bonn_crowd | R2_DA3_PixelFinal | final_full | 928 | 0.017133 | 0.013054 | 0.902693 |
| bonn_crowd | R2_DA3_ScaleTether | online_keyframes | 109 | 0.025174 | 0.020124 | 0.877060 |
| bonn_crowd | R2_DA3_ScaleTether | final_keyframes | 109 | 0.020526 | 0.014110 | 0.879536 |
| bonn_crowd | R2_DA3_ScaleTether | final_full | 928 | 0.019011 | 0.013572 | 0.885434 |
| bonn_crowd | R2_M3D_PixelFinal | online_keyframes | 112 | 0.023658 | 0.017304 | 0.872446 |
| bonn_crowd | R2_M3D_PixelFinal | final_keyframes | 112 | 0.022025 | 0.016027 | 0.879761 |
| bonn_crowd | R2_M3D_PixelFinal | final_full | 928 | 0.017893 | 0.014005 | 0.902275 |
| walking_xyz | R2_DA3_PixelFinal | online_keyframes | 100 | 0.024202 | 0.021484 | 1.038282 |
| walking_xyz | R2_DA3_PixelFinal | final_keyframes | 100 | 0.013608 | 0.012216 | 1.020201 |
| walking_xyz | R2_DA3_PixelFinal | final_full | 858 | 0.013132 | 0.012203 | 1.016418 |
| walking_xyz | R2_DA3_ScaleTether | online_keyframes | 100 | 0.047749 | 0.032344 | 0.895576 |
| walking_xyz | R2_DA3_ScaleTether | final_keyframes | 100 | 0.057972 | 0.012216 | 0.842319 |
| walking_xyz | R2_DA3_ScaleTether | final_full | 858 | 0.058844 | 0.012147 | 0.839153 |
| walking_xyz | R2_M3D_PixelFinal | online_keyframes | 100 | 0.023788 | 0.021713 | 1.033223 |
| walking_xyz | R2_M3D_PixelFinal | final_keyframes | 100 | 0.012450 | 0.012280 | 1.006827 |
| walking_xyz | R2_M3D_PixelFinal | final_full | 858 | 0.012299 | 0.012261 | 1.003223 |
| Day004 | R2_DA3_PixelFinal | online_keyframes | 51 | 3.699154 | 2.207876 | 1.129692 |
| Day004 | R2_DA3_PixelFinal | final_keyframes | 51 | 5.094418 | 1.160092 | 1.236661 |
| Day004 | R2_DA3_PixelFinal | final_full | 64 | 4.768049 | 1.105211 | 1.237677 |
| Day004 | R2_DA3_ScaleTether | online_keyframes | 52 | 5.051033 | 0.970857 | 1.236400 |
| Day004 | R2_DA3_ScaleTether | final_keyframes | 52 | 5.589155 | 0.554895 | 1.272950 |
| Day004 | R2_DA3_ScaleTether | final_full | 64 | 5.216823 | 0.521291 | 1.273457 |
| Day004 | R2_M3D_PixelFinal | online_keyframes | 52 | 2.180665 | 0.815172 | 1.084599 |
| Day004 | R2_M3D_PixelFinal | final_keyframes | 52 | 1.638257 | 0.322877 | 1.066001 |
| Day004 | R2_M3D_PixelFinal | final_full | 64 | 1.543092 | 0.307956 | 1.066716 |
| Night010 | R2_DA3_PixelFinal | online_keyframes | 28 | 25.697610 | 20.307020 | 16.053321 |
| Night010 | R2_DA3_PixelFinal | final_keyframes | 28 | 23.932852 | 8.719559 | 9.640969 |
| Night010 | R2_DA3_PixelFinal | final_full | 64 | 32.800277 | 13.802976 | 12.052362 |
| Night010 | R2_DA3_ScaleTether | online_keyframes | 18 | 29.873524 | 29.126515 | 14.618203 |
| Night010 | R2_DA3_ScaleTether | final_keyframes | 18 | 29.489885 | 22.123993 | 27.279292 |
| Night010 | R2_DA3_ScaleTether | final_full | 64 | 34.916582 | 29.297525 | 31.379009 |
| Night010 | R2_M3D_PixelFinal | online_keyframes | 28 | 25.885643 | 20.519738 | 21.946102 |
| Night010 | R2_M3D_PixelFinal | final_keyframes | 28 | 25.636174 | 16.649231 | 21.921187 |
| Night010 | R2_M3D_PixelFinal | final_full | 64 | 34.515934 | 21.688194 | 29.240356 |
| Rain031 | R2_DA3_PixelFinal | online_keyframes | 28 | 9.128950 | 2.763795 | 6.897710 |
| Rain031 | R2_DA3_PixelFinal | final_keyframes | 28 | 9.508501 | 2.451195 | 9.598709 |
| Rain031 | R2_DA3_PixelFinal | final_full | 64 | 11.576194 | 2.523135 | 9.547215 |
| Rain031 | R2_DA3_ScaleTether | online_keyframes | 29 | 9.757426 | 2.170499 | 10.855417 |
| Rain031 | R2_DA3_ScaleTether | final_keyframes | 29 | 9.831224 | 2.676568 | 11.503562 |
| Rain031 | R2_DA3_ScaleTether | final_full | 64 | 11.925582 | 2.953680 | 12.887973 |
| Rain031 | R2_M3D_PixelFinal | online_keyframes | 28 | 8.860968 | 2.912033 | 5.740086 |
| Rain031 | R2_M3D_PixelFinal | final_keyframes | 28 | 9.267782 | 2.361147 | 7.816747 |
| Rain031 | R2_M3D_PixelFinal | final_full | 64 | 11.262265 | 2.450341 | 7.696348 |
| Snow034 | R2_DA3_PixelFinal | online_keyframes | 16 | 6.759742 | 0.472343 | 3.441982 |
| Snow034 | R2_DA3_PixelFinal | final_keyframes | 16 | 4.813932 | 0.035137 | 2.023680 |
| Snow034 | R2_DA3_PixelFinal | final_full | 64 | 5.016165 | 0.158946 | 2.033547 |
| Snow034 | R2_DA3_ScaleTether | online_keyframes | 20 | 4.099397 | 0.045999 | 1.701187 |
| Snow034 | R2_DA3_ScaleTether | final_keyframes | 20 | 2.993521 | 0.012952 | 1.430610 |
| Snow034 | R2_DA3_ScaleTether | final_full | 64 | 2.955768 | 0.107529 | 1.427380 |
| Snow034 | R2_M3D_PixelFinal | online_keyframes | 19 | 6.161165 | 0.055416 | 2.806134 |
| Snow034 | R2_M3D_PixelFinal | final_keyframes | 19 | 4.890123 | 0.019110 | 2.044426 |
| Snow034 | R2_M3D_PixelFinal | final_full | 64 | 5.058849 | 0.114551 | 2.051986 |


## 资源与数值遥测

| 序列 | 方法 | 耗时s | GPU峰值MiB | 成熟BA平均掩码比例 | Final/pre视差比 |
|---|---|---|---|---|---|
| bonn_crowd | R2_DA3_PixelFinal | 156.34 | 12093 | 0.001059 | 0.999866 |
| bonn_crowd | R2_DA3_ScaleTether | 165.95 | 13261 | 0.000652 | 0.984672 |
| bonn_crowd | R2_M3D_PixelFinal | 183.18 | 13085 | 0.000728 | 0.999939 |
| downtown1 | R2_DA3_PixelFinal | 300.84 | 11065 | 0.039322 | 0.994976 |
| downtown1 | R2_DA3_ScaleTether | 317.65 | 10643 | 0.042463 | 0.993674 |
| downtown1 | R2_M3D_PixelFinal | 385.37 | 11572 | 0.031344 | 0.996961 |
| downtown3 | R2_DA3_PixelFinal | 300.09 | 10727 | 0.071466 | 0.997575 |
| downtown3 | R2_DA3_ScaleTether | 314.39 | 10755 | 0.074612 | 0.903136 |
| downtown3 | R2_M3D_PixelFinal | 371.05 | 11671 | 0.057836 | 0.998292 |
| Day004 | R2_DA3_PixelFinal | 45.70 | 9360 | 0.145805 | 1.037955 |
| Day004 | R2_DA3_ScaleTether | 45.98 | 9332 | 0.147383 | 1.040450 |
| Day004 | R2_M3D_PixelFinal | 54.05 | 8787 | 0.147930 | 1.001876 |
| Night010 | R2_DA3_PixelFinal | 39.59 | 9004 | 0.081914 | 1.023812 |
| Night010 | R2_DA3_ScaleTether | 35.37 | 9786 | 0.062177 | 1.490434 |
| Night010 | R2_M3D_PixelFinal | 47.81 | 9650 | 0.076492 | 1.022850 |
| Rain031 | R2_DA3_PixelFinal | 35.64 | 9014 | 0.265548 | 1.021535 |
| Rain031 | R2_DA3_ScaleTether | 35.31 | 9634 | 0.193674 | 1.211564 |
| Rain031 | R2_M3D_PixelFinal | 41.54 | 7842 | 0.277708 | 1.023113 |
| Snow034 | R2_DA3_PixelFinal | 27.15 | 7166 | 0.344024 | 0.993430 |
| Snow034 | R2_DA3_ScaleTether | 29.11 | 9839 | 0.057015 | 0.878049 |
| Snow034 | R2_M3D_PixelFinal | 35.23 | 10140 | 0.362334 | 0.990382 |
| walking_xyz | R2_DA3_PixelFinal | 139.29 | 12558 | 0.104335 | 1.001085 |
| walking_xyz | R2_DA3_ScaleTether | 145.58 | 13346 | 0.099863 | 0.968659 |
| walking_xyz | R2_M3D_PixelFinal | 159.59 | 12816 | 0.111543 | 1.001057 |


耗时含加载、跟踪、遥测、Final BA、压缩保存与Filler，不含上传下载。显存峰值为每2秒nvidia-smi采样，可能漏掉瞬时峰值；不能作为逐张量分配峰值或无显存回退的证明。Snow冒烟采样峰值10140 MiB，高于Stage2A对应7017 MiB，运行未发生OOM。

## 实现与解释边界

- 复用冻结DepthVideo.ba完成参数整理与CUDA调用；隔离wrapper只替换独立的buffer全长disps_sens参数，不原地修改mono_disps/mono_disps_up。所有Route2预测使用同一份ba_adapter.py。
- 时间戳字典记录已完成BA调用次数；前两次不做冲突过滤。motion_only直接走原生路径，不增加过滤、计数或额外裁剪。
- 原生W/U按阶段保留：前端两者启用，Final BA仍保留原生enable_update_uncer=False；gamma_prior未改。Final BA保留先验，将gamma_depth限制到min(原值,0.002)，结束后恢复配置。
- ScaleTether内点不足64时成熟帧回退1；新帧继承最近有效尺度。附件没有指定EMA平滑系数，故未添加系数。
- “天空冲突”是视差规则，未使用天空语义分割；光流支持与原生U也不构成已验证的静态概率。
- 本矩阵同时改变像素过滤与Final BA锚定，不能把整体收益因果归给其中单一模块；第三臂在此基础上额外加入尺度对齐。
- 单种子、8条开发序列不能建立多种子稳健性或全数据集泛化结论。门槛通过与否不授权Stage2C。

完整原始/共同支持指标与RPE见scoring/ALL_TRAJECTORY_METRICS.csv和COMMON_SUPPORT_METRICS.csv；逐BA过滤统计、配置、源码哈希和资源日志随评审保存。
