# Stage 2B-v3 Focused Route-2：16次完整轨迹实验

**结论：16/16次成功；两臂最终完整SE3 ATE均在8/8序列下降，但均未通过全部预注册数值门禁，Stage 2C未启动。**

Free+Gauge相对MicroTail在6/8条最终完整SE3更低，值得优先保留为研究线索。两臂仍在Downtown3的Sim3形状门禁及Night010的Final/pre视差比门禁失败；不能依据SE3全面下降宣布方法通过。

唯一科学父基线是Stage 2A M3D_FocalFix。DA3_Direct只作为已冻结参考展示，没有DA3新运行。8条序列、seed43、两臂共16次；复用16条M3D/DA3历史参考，共32条运行、每条三种输出。没有训练、重跑父基线、多种子扩跑或新阶段。

**电源：按最新指令保持远端实例在线，不关机。** 见POWER_POLICY_OVERRIDE.json和POWER_POLICY_FINAL_CHECK.json。

## 实现与验证

- 纯Python适配器只替换SLAM.backend；没有安装v2的在线DepthVideo.ba/CUDA dispatch过滤钩子，没有在线物理清洗、ConflictMask、ScaleTether或初始化改写。在线RGB、K、焦距修复、权重、W/U、前端和Filler沿用M3D_FocalFix。
- 冻结源码的真实API是video.mono_disps及cfg.tracking.uncertainty_params.gamma_depth，分别对应方案中的disps_sens与gamma_metric_depth。使用真实CUDA输入，未创建不起作用的同名属性。
- CleanStatic在Final前快照上一次计算：mono范围[0.020,5]、native U权重>=0.5、几何>0.020、abs(log(m/d))<=0.50；每帧>=64个nonsky像素时静态比例>=0.45。少于3帧通过仅取消帧门控；总像素<64时回退到nonsky静态像素。
- 两臂Pass1均为7次dense BA，metric prior开启、gamma=min(base,0.001)，仅使用隔离克隆先验中的CleanStatic像素。
- Free+Gauge：Pass2为12次prior-free BA、gamma=0；随后用有效像素的median(d_final/d_pass1)估计一个[0.1,10]全局恢复系数，同时调整低/高分辨率视差与w2c平移并set_dirty。恢复在backend返回前完成。
- MicroTail：Pass2前按abs(log(m/d_pass1))<=0.40重筛，<64像素回退Pass1 mask；12次BA使用min(base,0.00008)。
- 两臂finally均恢复原始先验storage/values、gamma与metric标志。没有额外在线clamp，也未在精确Gauge后增加破坏相似变换的clamp；原生BA的数值下限保持不变。
- 本地及远端CPU各13组通过，覆盖原版BA真实实参布局、在线/初始化无钩子、各阈值与两级回退、两轮调度、投影不变性及异常恢复。16次逐调用遥测全部通过，8次Gauge事件均早于保存和Filler。
- 使用克隆的RTX3090 24GB、torch2.1.0+cu118环境与GAMECAM_SINGLE_PROCESS_TRACKING=1。111个冻结文件及两枚CUDA扩展前后哈希一致；无CUDA/C++修改或重编译。

## 先封存、后评分

- GPU前PRE_GPU_CODE_SEAL冻结代码与CPU证据。完整16次输出形成396文件PRE_GT_SEAL，SHA256：`c7f84ed549bde46862f9261b1a6cc193b98d3cf161d2d800a5e250371dc32a4d`。
- 全部396文件、23个GPU前封存文件及80个父基线引用文件在评分前复核通过。之后才读取并适配评分源码；适配时间unix=1796199871.1707695，输出封存时间unix=1796199742.7907448。
- 评分器仅调整臂名、32条总运行/96条轨迹计数、封存状态、四方法共同支持标签及模块标签。度量函数与嵌套score函数的AST一致；GT度量没有向实验反向反馈。
- 48条复用父基线三阶段轨迹的SE3/Sim3/尺度/路程比全部精确复现v2原值（最大差0）；门禁循环与v2的AST相同。证据见SCORING_PROTOCOL_RECHECK.json。
- 96行完整支持、96行共同支持；192行尺度补充表、96行父基线比较、48行两臂策略对照。所有原始RPE/覆盖度指标保留。

## 方法与完整轨迹

| 表内名称 | 实际名称 |
|---|---|
| M3D-2A | M3D_FocalFix |
| Free+Gauge | R2v3_M3D_CleanPass1_FreePass2Gauge |
| MicroTail | R2v3_M3D_CleanMicroTail |
| DA3-ref | DA3_Direct |


ATE越低越好。实景单位m，VIPER单位game units，二者不能混合平均。SE3对齐只消除刚体坐标系差异，Sim3再拟合全局尺度；Sim3 ATE描述去除全局尺度后的轨迹形状残差，并非直接的深度图误差。

所有final_full输出覆盖100%输入帧；完整与四方法共同支持最终完整指标相同：True。Downtown1的GT关联支持为689/1427、Downtown3为682/1438，属于GT时间戳关联限制，不是预测缺帧。在线/终态关键帧另用各自支持与交集两套表。

### OWN_OUTPUT_SUPPORT — 真实序列（m）

| 序列 | M3D-2A | Free+Gauge | MicroTail | DA3-ref |
|---|---|---|---|---|
| downtown1 | 0.484803 | 0.411326 | 0.424111 | 0.449769 |
| downtown3 | 0.315046 | 0.205164 | 0.296469 | 0.435902 |
| bonn_crowd | 0.030549 | 0.015673 | 0.017895 | 0.032715 |
| walking_xyz | 0.022091 | 0.013051 | 0.012385 | 0.026784 |


### OWN_OUTPUT_SUPPORT — VIPER（game units）

| 序列 | M3D-2A | Free+Gauge | MicroTail | DA3-ref |
|---|---|---|---|---|
| Day004 | 1.679653 | 1.123001 | 1.496055 | 3.584450 |
| Night010 | 34.861374 | 33.941504 | 33.534981 | 34.443631 |
| Rain031 | 4.369376 | 2.539859 | 4.203261 | 8.031592 |
| Snow034 | 2.903173 | 2.617631 | 2.631820 | 2.828451 |


### INTERSECTION_OF_ALL_FOUR_METHODS — 真实序列（m）

| 序列 | M3D-2A | Free+Gauge | MicroTail | DA3-ref |
|---|---|---|---|---|
| downtown1 | 0.484803 | 0.411326 | 0.424111 | 0.449769 |
| downtown3 | 0.315046 | 0.205164 | 0.296469 | 0.435902 |
| bonn_crowd | 0.030549 | 0.015673 | 0.017895 | 0.032715 |
| walking_xyz | 0.022091 | 0.013051 | 0.012385 | 0.026784 |


### INTERSECTION_OF_ALL_FOUR_METHODS — VIPER（game units）

| 序列 | M3D-2A | Free+Gauge | MicroTail | DA3-ref |
|---|---|---|---|---|
| Day004 | 1.679653 | 1.123001 | 1.496055 | 3.584450 |
| Night010 | 34.861374 | 33.941504 | 33.534981 | 34.443631 |
| Rain031 | 4.369376 | 2.539859 | 4.203261 | 8.031592 |
| Snow034 | 2.903173 | 2.617631 | 2.631820 | 2.828451 |


## 父基线变化与门禁

下表负数表示ATE下降；abs(log尺度)差为新值减父基线，负数表示对齐尺度更接近1。每臂均以M3D_FocalFix为父基线。

| 序列 | 方法 | SE3变化% | Sim3变化% | 对齐尺度 | abs(log尺度)差 |
|---|---|---|---|---|---|
| downtown1 | Free+Gauge | -15.16 | -19.76 | 1.038756 | -0.006706 |
| downtown3 | Free+Gauge | -34.88 | +41.97 | 1.010460 | -0.023393 |
| bonn_crowd | Free+Gauge | -48.70 | +2.37 | 0.923760 | -0.158985 |
| walking_xyz | Free+Gauge | -40.92 | -0.21 | 1.016214 | -0.047271 |
| Day004 | Free+Gauge | -33.14 | -17.84 | 1.043699 | -0.024468 |
| Night010 | Free+Gauge | -2.64 | +12.36 | 14.616756 | -1.361683 |
| Rain031 | Free+Gauge | -41.87 | -9.20 | 1.216662 | -0.200461 |
| Snow034 | Free+Gauge | -9.84 | -1.48 | 1.361125 | -0.040192 |
| downtown1 | MicroTail | -12.52 | -28.76 | 1.040486 | -0.005042 |
| downtown3 | MicroTail | -5.90 | +119.81 | 0.991006 | -0.024764 |
| bonn_crowd | MicroTail | -41.42 | +2.70 | 0.895056 | -0.127419 |
| walking_xyz | MicroTail | -43.94 | +0.09 | 0.992504 | -0.055830 |
| Day004 | MicroTail | -10.93 | -31.33 | 1.063326 | -0.005836 |
| Night010 | MicroTail | -3.80 | -33.83 | 17.202138 | -1.198818 |
| Rain031 | MicroTail | -3.80 | -29.09 | 1.471200 | -0.010494 |
| Snow034 | MicroTail | -9.35 | -6.15 | 1.363796 | -0.038232 |


### Free+Gauge

最终完整SE3下降8/8，全部数值门禁：**FAIL**。

| 序列 | 门禁 | 实测 | 阈值 | 通过 |
|---|---|---|---|---|
| bonn_crowd | SE3_ABSOLUTE_MAX | 0.015673 | 0.024 | True |
| bonn_crowd | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.513042 | 1.05 | True |
| bonn_crowd | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.023716 | 1.05 | True |
| walking_xyz | SE3_ABSOLUTE_MAX | 0.013051 | 0.024 | True |
| walking_xyz | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.590777 | 1.05 | True |
| walking_xyz | sim3_ate_rmse_MAX_REGRESSION_RATIO | 0.997896 | 1.05 | True |
| downtown1 | SE3_ABSOLUTE_MAX | 0.411326 | 0.45 | True |
| downtown1 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.848440 | 1.05 | True |
| downtown1 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 0.802415 | 1.05 | True |
| downtown3 | SE3_ABSOLUTE_MAX | 0.205164 | 0.32 | True |
| downtown3 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.651218 | 1.05 | True |
| downtown3 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.419670 | 1.05 | False |
| Snow034 | FINAL_OVER_PRE_DISPARITY_RANGE | 1.003125 | [0.85, 1.15] | True |
| Night010 | FINAL_OVER_PRE_DISPARITY_RANGE | 1.181709 | [0.85, 1.15] | False |


- 失败：downtown3 sim3_ate_rmse_MAX_REGRESSION_RATIO = 1.419670，阈值1.05。
- 失败：Night010 FINAL_OVER_PRE_DISPARITY_RANGE = 1.181709，阈值[0.85, 1.15]。

### MicroTail

最终完整SE3下降8/8，全部数值门禁：**FAIL**。

| 序列 | 门禁 | 实测 | 阈值 | 通过 |
|---|---|---|---|---|
| bonn_crowd | SE3_ABSOLUTE_MAX | 0.017895 | 0.024 | True |
| bonn_crowd | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.585788 | 1.05 | True |
| bonn_crowd | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.027037 | 1.05 | True |
| walking_xyz | SE3_ABSOLUTE_MAX | 0.012385 | 0.024 | True |
| walking_xyz | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.560648 | 1.05 | True |
| walking_xyz | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.000912 | 1.05 | True |
| downtown1 | SE3_ABSOLUTE_MAX | 0.424111 | 0.45 | True |
| downtown1 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.874811 | 1.05 | True |
| downtown1 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 0.712445 | 1.05 | True |
| downtown3 | SE3_ABSOLUTE_MAX | 0.296469 | 0.32 | True |
| downtown3 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.941034 | 1.05 | True |
| downtown3 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 2.198063 | 1.05 | False |
| Snow034 | FINAL_OVER_PRE_DISPARITY_RANGE | 1.006432 | [0.85, 1.15] | True |
| Night010 | FINAL_OVER_PRE_DISPARITY_RANGE | 1.183126 | [0.85, 1.15] | False |


- 失败：downtown3 sim3_ate_rmse_MAX_REGRESSION_RATIO = 2.198063，阈值1.05。
- 失败：Night010 FINAL_OVER_PRE_DISPARITY_RANGE = 1.183126，阈值[0.85, 1.15]。

## Final Sim3与尺度

| 序列 | 方法 | SE3 | Sim3 | 对齐尺度 |
|---|---|---|---|---|
| downtown1 | M3D-2A | 0.484803 | 0.146704 | 1.045745 |
| downtown1 | Free+Gauge | 0.411326 | 0.117718 | 1.038756 |
| downtown1 | MicroTail | 0.424111 | 0.104519 | 1.040486 |
| downtown1 | DA3-ref | 0.449769 | 0.066531 | 0.959593 |
| downtown3 | M3D-2A | 0.315046 | 0.130085 | 1.034376 |
| downtown3 | Free+Gauge | 0.205164 | 0.184678 | 1.010460 |
| downtown3 | MicroTail | 0.296469 | 0.285936 | 0.991006 |
| downtown3 | DA3-ref | 0.435902 | 0.341982 | 1.032340 |
| bonn_crowd | M3D-2A | 0.030549 | 0.012865 | 0.787975 |
| bonn_crowd | Free+Gauge | 0.015673 | 0.013171 | 0.923760 |
| bonn_crowd | MicroTail | 0.017895 | 0.013213 | 0.895056 |
| bonn_crowd | DA3-ref | 0.032715 | 0.013759 | 0.776057 |
| walking_xyz | M3D-2A | 0.022091 | 0.012165 | 1.065404 |
| walking_xyz | Free+Gauge | 0.013051 | 0.012139 | 1.016214 |
| walking_xyz | MicroTail | 0.012385 | 0.012176 | 0.992504 |
| walking_xyz | DA3-ref | 0.026784 | 0.012165 | 1.086295 |
| Day004 | M3D-2A | 1.679653 | 0.592225 | 1.069551 |
| Day004 | Free+Gauge | 1.123001 | 0.486577 | 1.043699 |
| Day004 | MicroTail | 1.496055 | 0.406652 | 1.063326 |
| Day004 | DA3-ref | 3.584450 | 0.832166 | 1.168615 |
| Night010 | M3D-2A | 34.861374 | 20.920543 | 57.045646 |
| Night010 | Free+Gauge | 33.941504 | 23.505704 | 14.616756 |
| Night010 | MicroTail | 33.534981 | 13.843401 | 17.202138 |
| Night010 | DA3-ref | 34.443631 | 14.308213 | 35.966844 |
| Rain031 | M3D-2A | 4.369376 | 1.225364 | 1.486719 |
| Rain031 | Free+Gauge | 2.539859 | 1.112598 | 1.216662 |
| Rain031 | MicroTail | 4.203261 | 0.868967 | 1.471200 |
| Rain031 | DA3-ref | 8.031592 | 0.515295 | 2.654601 |
| Snow034 | M3D-2A | 2.903173 | 0.023020 | 1.416946 |
| Snow034 | Free+Gauge | 2.617631 | 0.022680 | 1.361125 |
| Snow034 | MicroTail | 2.631820 | 0.021604 | 1.363796 |
| Snow034 | DA3-ref | 2.828451 | 0.024729 | 1.401898 |


## 两种第二阶段策略的对照

下表为MicroTail减Free+Gauge。两者共享CleanStatic与Pass1设计，第二阶段同时存在prior开关、IRLS重筛、gamma及Gauge处理差异，因此这是两个策略的联合对照，不能分解为单独Gauge或单独重筛的收益。单次GPU运行还可能包含浮点数值波动。

| 序列 | SE3绝对差 | SE3变化% | Sim3变化% |
|---|---|---|---|
| downtown1 | +0.012785 | +3.11 | -11.21 |
| downtown3 | +0.091305 | +44.50 | +54.83 |
| bonn_crowd | +0.002222 | +14.18 | +0.32 |
| walking_xyz | -0.000666 | -5.10 | +0.30 |
| Day004 | +0.373054 | +33.22 | -16.43 |
| Night010 | -0.406523 | -1.20 | -41.11 |
| Rain031 | +1.663402 | +65.49 | -21.90 |
| Snow034 | +0.014189 | +0.54 | -4.75 |


## 三阶段、两套支持详细表

online_keyframes为前端首次释放，final_keyframes为Final后的关键帧，final_full为Filler完整输出。在线代码完全沿用父基线；任何本轮在线数值差异都不能归因于尚未执行的Final适配器。共同支持用于控制关键帧集合变化，GPU浮点非确定性仍需多种子验证。

### OWN_OUTPUT_SUPPORT

| 序列 | 方法 | 阶段 | GT配对 | SE3 | Sim3 | 对齐尺度 | abs(log尺度) |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D-2A | online_keyframes | 189 | 0.550963 | 0.326808 | 1.040715 | 0.039908 |
| downtown1 | M3D-2A | final_keyframes | 189 | 0.497892 | 0.156462 | 1.043487 | 0.042568 |
| downtown1 | M3D-2A | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.044730 |
| downtown1 | Free+Gauge | online_keyframes | 189 | 0.551057 | 0.326930 | 1.040717 | 0.039910 |
| downtown1 | Free+Gauge | final_keyframes | 189 | 0.424534 | 0.127195 | 1.037032 | 0.036363 |
| downtown1 | Free+Gauge | final_full | 689 | 0.411326 | 0.117718 | 1.038756 | 0.038024 |
| downtown1 | MicroTail | online_keyframes | 189 | 0.551223 | 0.327102 | 1.040725 | 0.039918 |
| downtown1 | MicroTail | final_keyframes | 189 | 0.440144 | 0.112503 | 1.038979 | 0.038238 |
| downtown1 | MicroTail | final_full | 689 | 0.424111 | 0.104519 | 1.040486 | 0.039688 |
| downtown1 | DA3-ref | online_keyframes | 188 | 0.591797 | 0.304321 | 0.957055 | 0.043894 |
| downtown1 | DA3-ref | final_keyframes | 188 | 0.491837 | 0.069442 | 0.958743 | 0.042132 |
| downtown1 | DA3-ref | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 0.041246 |
| downtown3 | M3D-2A | online_keyframes | 188 | 0.311871 | 0.164513 | 1.034043 | 0.033476 |
| downtown3 | M3D-2A | final_keyframes | 188 | 0.304886 | 0.118512 | 1.036164 | 0.035525 |
| downtown3 | M3D-2A | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.033799 |
| downtown3 | Free+Gauge | online_keyframes | 188 | 0.311924 | 0.164445 | 1.034057 | 0.033490 |
| downtown3 | Free+Gauge | final_keyframes | 188 | 0.196118 | 0.175200 | 1.011073 | 0.011012 |
| downtown3 | Free+Gauge | final_full | 682 | 0.205164 | 0.184678 | 1.010460 | 0.010406 |
| downtown3 | MicroTail | online_keyframes | 188 | 0.311941 | 0.165056 | 1.034009 | 0.033444 |
| downtown3 | MicroTail | final_keyframes | 188 | 0.294832 | 0.282461 | 0.989604 | 0.010451 |
| downtown3 | MicroTail | final_full | 682 | 0.296469 | 0.285936 | 0.991006 | 0.009035 |
| downtown3 | DA3-ref | online_keyframes | 186 | 0.440116 | 0.353188 | 1.034067 | 0.033500 |
| downtown3 | DA3-ref | final_keyframes | 186 | 0.419590 | 0.325135 | 1.034413 | 0.033834 |
| downtown3 | DA3-ref | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.031828 |
| bonn_crowd | M3D-2A | online_keyframes | 112 | 0.023573 | 0.017265 | 0.873028 | 0.135788 |
| bonn_crowd | M3D-2A | final_keyframes | 112 | 0.036387 | 0.014906 | 0.769316 | 0.262254 |
| bonn_crowd | M3D-2A | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 0.238289 |
| bonn_crowd | Free+Gauge | online_keyframes | 112 | 0.023794 | 0.017376 | 0.871589 | 0.137438 |
| bonn_crowd | Free+Gauge | final_keyframes | 112 | 0.019378 | 0.015099 | 0.901106 | 0.104132 |
| bonn_crowd | Free+Gauge | final_full | 928 | 0.015673 | 0.013171 | 0.923760 | 0.079303 |
| bonn_crowd | MicroTail | online_keyframes | 112 | 0.023999 | 0.017614 | 0.871252 | 0.137824 |
| bonn_crowd | MicroTail | final_keyframes | 112 | 0.022237 | 0.015387 | 0.873283 | 0.135496 |
| bonn_crowd | MicroTail | final_full | 928 | 0.017895 | 0.013213 | 0.895056 | 0.110869 |
| bonn_crowd | DA3-ref | online_keyframes | 110 | 0.025607 | 0.021882 | 0.890562 | 0.115903 |
| bonn_crowd | DA3-ref | final_keyframes | 110 | 0.035837 | 0.014635 | 0.769889 | 0.261508 |
| bonn_crowd | DA3-ref | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 0.253529 |
| walking_xyz | M3D-2A | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.033983 |
| walking_xyz | M3D-2A | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.067257 |
| walking_xyz | M3D-2A | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 0.063354 |
| walking_xyz | Free+Gauge | online_keyframes | 100 | 0.022905 | 0.020556 | 1.034584 | 0.033999 |
| walking_xyz | Free+Gauge | final_keyframes | 100 | 0.013593 | 0.012206 | 1.020158 | 0.019957 |
| walking_xyz | Free+Gauge | final_full | 858 | 0.013051 | 0.012139 | 1.016214 | 0.016084 |
| walking_xyz | MicroTail | online_keyframes | 100 | 0.022901 | 0.020552 | 1.034577 | 0.033993 |
| walking_xyz | MicroTail | final_keyframes | 100 | 0.012274 | 0.012225 | 0.996417 | 0.003590 |
| walking_xyz | MicroTail | final_full | 858 | 0.012385 | 0.012176 | 0.992504 | 0.007524 |
| walking_xyz | DA3-ref | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.035372 |
| walking_xyz | DA3-ref | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.086640 |
| walking_xyz | DA3-ref | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 0.082773 |
| Day004 | M3D-2A | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.066620 |
| Day004 | M3D-2A | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.066898 |
| Day004 | M3D-2A | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.067239 |
| Day004 | Free+Gauge | online_keyframes | 52 | 1.813718 | 0.703074 | 1.068911 | 0.066641 |
| Day004 | Free+Gauge | final_keyframes | 52 | 1.197651 | 0.515919 | 1.043482 | 0.042563 |
| Day004 | Free+Gauge | final_full | 64 | 1.123001 | 0.486577 | 1.043699 | 0.042771 |
| Day004 | MicroTail | online_keyframes | 52 | 1.813379 | 0.703154 | 1.068894 | 0.066624 |
| Day004 | MicroTail | final_keyframes | 52 | 1.598501 | 0.430426 | 1.063092 | 0.061182 |
| Day004 | MicroTail | final_full | 64 | 1.496055 | 0.406652 | 1.063326 | 0.061402 |
| Day004 | DA3-ref | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.094040 |
| Day004 | DA3-ref | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.159544 |
| Day004 | DA3-ref | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.155820 |
| Night010 | M3D-2A | online_keyframes | 28 | 25.844016 | 20.824746 | 19.167414 | 2.953212 |
| Night010 | M3D-2A | final_keyframes | 28 | 25.892059 | 14.474779 | 39.882124 | 3.685928 |
| Night010 | M3D-2A | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 4.043852 |
| Night010 | Free+Gauge | online_keyframes | 28 | 26.429550 | 22.165918 | 17.994291 | 2.890055 |
| Night010 | Free+Gauge | final_keyframes | 28 | 25.376351 | 15.121973 | 11.904103 | 2.476883 |
| Night010 | Free+Gauge | final_full | 64 | 33.941504 | 23.505704 | 14.616756 | 2.682169 |
| Night010 | MicroTail | online_keyframes | 28 | 25.838846 | 20.724754 | 19.281465 | 2.959144 |
| Night010 | MicroTail | final_keyframes | 28 | 24.816894 | 10.288161 | 14.471288 | 2.672167 |
| Night010 | MicroTail | final_full | 64 | 33.534981 | 13.843401 | 17.202138 | 2.845034 |
| Night010 | DA3-ref | online_keyframes | 28 | 25.666948 | 20.905969 | 13.932040 | 2.634191 |
| Night010 | DA3-ref | final_keyframes | 28 | 25.755701 | 11.006535 | 36.413727 | 3.594946 |
| Night010 | DA3-ref | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 3.582598 |
| Rain031 | M3D-2A | online_keyframes | 36 | 3.225671 | 2.556349 | 1.216783 | 0.196210 |
| Rain031 | M3D-2A | final_keyframes | 36 | 3.875871 | 1.126428 | 1.489949 | 0.398742 |
| Rain031 | M3D-2A | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.396572 |
| Rain031 | Free+Gauge | online_keyframes | 35 | 3.289626 | 2.617156 | 1.224117 | 0.202220 |
| Rain031 | Free+Gauge | final_keyframes | 35 | 2.264488 | 1.031393 | 1.220749 | 0.199465 |
| Rain031 | Free+Gauge | final_full | 64 | 2.539859 | 1.112598 | 1.216662 | 0.196111 |
| Rain031 | MicroTail | online_keyframes | 35 | 3.289727 | 2.616715 | 1.224217 | 0.202301 |
| Rain031 | MicroTail | final_keyframes | 35 | 3.670012 | 0.821747 | 1.471321 | 0.386161 |
| Rain031 | MicroTail | final_full | 64 | 4.203261 | 0.868967 | 1.471200 | 0.386078 |
| Rain031 | DA3-ref | online_keyframes | 33 | 6.169802 | 2.452679 | 2.017570 | 0.701894 |
| Rain031 | DA3-ref | final_keyframes | 33 | 7.181517 | 0.488879 | 2.660643 | 0.978568 |
| Rain031 | DA3-ref | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.976294 |
| Snow034 | M3D-2A | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.309409 |
| Snow034 | M3D-2A | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.348291 |
| Snow034 | M3D-2A | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.348504 |
| Snow034 | Free+Gauge | online_keyframes | 20 | 2.646807 | 0.035772 | 1.362612 | 0.309403 |
| Snow034 | Free+Gauge | final_keyframes | 20 | 2.637241 | 0.022282 | 1.360854 | 0.308112 |
| Snow034 | Free+Gauge | final_full | 64 | 2.617631 | 0.022680 | 1.361125 | 0.308311 |
| Snow034 | MicroTail | online_keyframes | 20 | 2.646828 | 0.035754 | 1.362616 | 0.309406 |
| Snow034 | MicroTail | final_keyframes | 20 | 2.651531 | 0.021254 | 1.363522 | 0.310071 |
| Snow034 | MicroTail | final_full | 64 | 2.631820 | 0.021604 | 1.363796 | 0.310272 |
| Snow034 | DA3-ref | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.313655 |
| Snow034 | DA3-ref | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.337616 |
| Snow034 | DA3-ref | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.337827 |


### INTERSECTION_OF_ALL_FOUR_METHODS

| 序列 | 方法 | 阶段 | GT配对 | SE3 | Sim3 | 对齐尺度 | abs(log尺度) |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D-2A | online_keyframes | 186 | 0.551491 | 0.326273 | 1.040792 | 0.039982 |
| downtown1 | M3D-2A | final_keyframes | 186 | 0.496342 | 0.156721 | 1.043298 | 0.042386 |
| downtown1 | M3D-2A | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.044730 |
| downtown1 | Free+Gauge | online_keyframes | 186 | 0.551585 | 0.326392 | 1.040795 | 0.039984 |
| downtown1 | Free+Gauge | final_keyframes | 186 | 0.423369 | 0.127480 | 1.036887 | 0.036223 |
| downtown1 | Free+Gauge | final_full | 689 | 0.411326 | 0.117718 | 1.038756 | 0.038024 |
| downtown1 | MicroTail | online_keyframes | 186 | 0.551751 | 0.326560 | 1.040802 | 0.039992 |
| downtown1 | MicroTail | final_keyframes | 186 | 0.439174 | 0.112794 | 1.038854 | 0.038118 |
| downtown1 | MicroTail | final_full | 689 | 0.424111 | 0.104519 | 1.040486 | 0.039688 |
| downtown1 | DA3-ref | online_keyframes | 186 | 0.590139 | 0.303125 | 0.957276 | 0.043664 |
| downtown1 | DA3-ref | final_keyframes | 186 | 0.493595 | 0.069616 | 0.958719 | 0.042157 |
| downtown1 | DA3-ref | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 0.041246 |
| downtown3 | M3D-2A | online_keyframes | 170 | 0.311648 | 0.164045 | 1.034188 | 0.033617 |
| downtown3 | M3D-2A | final_keyframes | 170 | 0.304060 | 0.117502 | 1.036251 | 0.035610 |
| downtown3 | M3D-2A | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.033799 |
| downtown3 | Free+Gauge | online_keyframes | 170 | 0.311700 | 0.163986 | 1.034201 | 0.033629 |
| downtown3 | Free+Gauge | final_keyframes | 170 | 0.195499 | 0.174205 | 1.011193 | 0.011131 |
| downtown3 | Free+Gauge | final_full | 682 | 0.205164 | 0.184678 | 1.010460 | 0.010406 |
| downtown3 | MicroTail | online_keyframes | 170 | 0.311716 | 0.164566 | 1.034156 | 0.033585 |
| downtown3 | MicroTail | final_keyframes | 170 | 0.294470 | 0.282368 | 0.989680 | 0.010374 |
| downtown3 | MicroTail | final_full | 682 | 0.296469 | 0.285936 | 0.991006 | 0.009035 |
| downtown3 | DA3-ref | online_keyframes | 170 | 0.445339 | 0.357585 | 1.034278 | 0.033703 |
| downtown3 | DA3-ref | final_keyframes | 170 | 0.415457 | 0.325109 | 1.033368 | 0.032823 |
| downtown3 | DA3-ref | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.031828 |
| bonn_crowd | M3D-2A | online_keyframes | 79 | 0.023322 | 0.016809 | 0.874517 | 0.134083 |
| bonn_crowd | M3D-2A | final_keyframes | 79 | 0.034479 | 0.013997 | 0.782048 | 0.245839 |
| bonn_crowd | M3D-2A | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 0.238289 |
| bonn_crowd | Free+Gauge | online_keyframes | 79 | 0.023669 | 0.017031 | 0.872671 | 0.136196 |
| bonn_crowd | Free+Gauge | final_keyframes | 79 | 0.018414 | 0.014702 | 0.910638 | 0.093610 |
| bonn_crowd | Free+Gauge | final_full | 928 | 0.015673 | 0.013171 | 0.923760 | 0.079303 |
| bonn_crowd | MicroTail | online_keyframes | 79 | 0.023944 | 0.017339 | 0.872101 | 0.136850 |
| bonn_crowd | MicroTail | final_keyframes | 79 | 0.021707 | 0.015459 | 0.881053 | 0.126638 |
| bonn_crowd | MicroTail | final_full | 928 | 0.017895 | 0.013213 | 0.895056 | 0.110869 |
| bonn_crowd | DA3-ref | online_keyframes | 79 | 0.026075 | 0.022513 | 0.894607 | 0.111371 |
| bonn_crowd | DA3-ref | final_keyframes | 79 | 0.034467 | 0.012036 | 0.778155 | 0.250830 |
| bonn_crowd | DA3-ref | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 0.253529 |
| walking_xyz | M3D-2A | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.033983 |
| walking_xyz | M3D-2A | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.067257 |
| walking_xyz | M3D-2A | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 0.063354 |
| walking_xyz | Free+Gauge | online_keyframes | 100 | 0.022905 | 0.020556 | 1.034584 | 0.033999 |
| walking_xyz | Free+Gauge | final_keyframes | 100 | 0.013593 | 0.012206 | 1.020158 | 0.019957 |
| walking_xyz | Free+Gauge | final_full | 858 | 0.013051 | 0.012139 | 1.016214 | 0.016084 |
| walking_xyz | MicroTail | online_keyframes | 100 | 0.022901 | 0.020552 | 1.034577 | 0.033993 |
| walking_xyz | MicroTail | final_keyframes | 100 | 0.012274 | 0.012225 | 0.996417 | 0.003590 |
| walking_xyz | MicroTail | final_full | 858 | 0.012385 | 0.012176 | 0.992504 | 0.007524 |
| walking_xyz | DA3-ref | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.035372 |
| walking_xyz | DA3-ref | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.086640 |
| walking_xyz | DA3-ref | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 0.082773 |
| Day004 | M3D-2A | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.066620 |
| Day004 | M3D-2A | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.066898 |
| Day004 | M3D-2A | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.067239 |
| Day004 | Free+Gauge | online_keyframes | 52 | 1.813718 | 0.703074 | 1.068911 | 0.066641 |
| Day004 | Free+Gauge | final_keyframes | 52 | 1.197651 | 0.515919 | 1.043482 | 0.042563 |
| Day004 | Free+Gauge | final_full | 64 | 1.123001 | 0.486577 | 1.043699 | 0.042771 |
| Day004 | MicroTail | online_keyframes | 52 | 1.813379 | 0.703154 | 1.068894 | 0.066624 |
| Day004 | MicroTail | final_keyframes | 52 | 1.598501 | 0.430426 | 1.063092 | 0.061182 |
| Day004 | MicroTail | final_full | 64 | 1.496055 | 0.406652 | 1.063326 | 0.061402 |
| Day004 | DA3-ref | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.094040 |
| Day004 | DA3-ref | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.159544 |
| Day004 | DA3-ref | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.155820 |
| Night010 | M3D-2A | online_keyframes | 27 | 23.276804 | 15.106786 | 21.904262 | 3.086681 |
| Night010 | M3D-2A | final_keyframes | 27 | 23.443654 | 11.671943 | 37.555744 | 3.625826 |
| Night010 | M3D-2A | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 4.043852 |
| Night010 | Free+Gauge | online_keyframes | 27 | 23.281408 | 15.236324 | 21.804017 | 3.082094 |
| Night010 | Free+Gauge | final_keyframes | 27 | 22.222675 | 9.584039 | 11.695734 | 2.459224 |
| Night010 | Free+Gauge | final_full | 64 | 33.941504 | 23.505704 | 14.616756 | 2.682169 |
| Night010 | MicroTail | online_keyframes | 27 | 23.269893 | 14.910509 | 22.051647 | 3.093387 |
| Night010 | MicroTail | final_keyframes | 27 | 22.424947 | 8.816542 | 13.688800 | 2.616578 |
| Night010 | MicroTail | final_full | 64 | 33.534981 | 13.843401 | 17.202138 | 2.845034 |
| Night010 | DA3-ref | online_keyframes | 27 | 23.047158 | 15.250423 | 15.923129 | 2.767773 |
| Night010 | DA3-ref | final_keyframes | 27 | 23.350975 | 10.028392 | 34.116524 | 3.529782 |
| Night010 | DA3-ref | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 3.582598 |
| Rain031 | M3D-2A | online_keyframes | 33 | 3.327050 | 2.646381 | 1.220026 | 0.198872 |
| Rain031 | M3D-2A | final_keyframes | 33 | 3.944989 | 1.150893 | 1.492698 | 0.400585 |
| Rain031 | M3D-2A | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.396572 |
| Rain031 | Free+Gauge | online_keyframes | 33 | 3.369706 | 2.674859 | 1.224600 | 0.202614 |
| Rain031 | Free+Gauge | final_keyframes | 33 | 2.321167 | 1.041798 | 1.221413 | 0.200008 |
| Rain031 | Free+Gauge | final_full | 64 | 2.539859 | 1.112598 | 1.216662 | 0.196111 |
| Rain031 | MicroTail | online_keyframes | 33 | 3.369799 | 2.674387 | 1.224700 | 0.202696 |
| Rain031 | MicroTail | final_keyframes | 33 | 3.766668 | 0.831395 | 1.471850 | 0.386520 |
| Rain031 | MicroTail | final_full | 64 | 4.203261 | 0.868967 | 1.471200 | 0.386078 |
| Rain031 | DA3-ref | online_keyframes | 33 | 6.169802 | 2.452679 | 2.017570 | 0.701894 |
| Rain031 | DA3-ref | final_keyframes | 33 | 7.181517 | 0.488879 | 2.660643 | 0.978568 |
| Rain031 | DA3-ref | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.976294 |
| Snow034 | M3D-2A | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.309409 |
| Snow034 | M3D-2A | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.348291 |
| Snow034 | M3D-2A | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.348504 |
| Snow034 | Free+Gauge | online_keyframes | 20 | 2.646807 | 0.035772 | 1.362612 | 0.309403 |
| Snow034 | Free+Gauge | final_keyframes | 20 | 2.637241 | 0.022282 | 1.360854 | 0.308112 |
| Snow034 | Free+Gauge | final_full | 64 | 2.617631 | 0.022680 | 1.361125 | 0.308311 |
| Snow034 | MicroTail | online_keyframes | 20 | 2.646828 | 0.035754 | 1.362616 | 0.309406 |
| Snow034 | MicroTail | final_keyframes | 20 | 2.651531 | 0.021254 | 1.363522 | 0.310071 |
| Snow034 | MicroTail | final_full | 64 | 2.631820 | 0.021604 | 1.363796 | 0.310272 |
| Snow034 | DA3-ref | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.313655 |
| Snow034 | DA3-ref | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.337616 |
| Snow034 | DA3-ref | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.337827 |


## 筛选、尺度恢复与资源

| 序列 | 方法 | Pass1帧 | Pass1像素 | Pass1保留% | Pass2像素 | s_restore | Final/pre | 耗时s | 采样峰值MiB |
|---|---|---|---|---|---|---|---|---|---|
| bonn_crowd | MicroTail | 94 | 233362 | 67.83 | 232974 | 1.000000 | 0.987796 | 192.08 | 13091 |
| bonn_crowd | Free+Gauge | 94 | 233377 | 67.83 | 0 | 0.875757 | 0.996187 | 190.30 | 12637 |
| downtown1 | MicroTail | 391 | 1010636 | 95.73 | 952898 | 1.000000 | 0.999257 | 396.81 | 11559 |
| downtown1 | Free+Gauge | 391 | 1010632 | 95.73 | 0 | 1.001503 | 0.998050 | 396.00 | 11679 |
| downtown3 | MicroTail | 359 | 735469 | 73.82 | 674830 | 1.000000 | 0.958281 | 383.72 | 11511 |
| downtown3 | Free+Gauge | 359 | 735715 | 73.84 | 0 | 0.999858 | 0.969462 | 390.37 | 11521 |
| Day004 | MicroTail | 52 | 83964 | 44.85 | 80508 | 1.000000 | 1.024302 | 56.28 | 8777 |
| Day004 | Free+Gauge | 52 | 83958 | 44.85 | 0 | 1.020296 | 1.006129 | 58.25 | 9353 |
| Night010 | MicroTail | 28 | 89193 | 88.49 | 62151 | 1.000000 | 1.183126 | 52.38 | 9819 |
| Night010 | Free+Gauge | 28 | 89680 | 88.97 | 0 | 1.501423 | 1.181709 | 50.16 | 10925 |
| Rain031 | MicroTail | 35 | 72498 | 57.54 | 63913 | 1.000000 | 1.183379 | 50.20 | 9843 |
| Rain031 | Free+Gauge | 35 | 72496 | 57.54 | 0 | 1.233549 | 0.990891 | 50.19 | 10449 |
| Snow034 | MicroTail | 20 | 38292 | 53.18 | 35943 | 1.000000 | 1.006432 | 33.71 | 9363 |
| Snow034 | Free+Gauge | 20 | 38291 | 53.18 | 0 | 1.010675 | 1.003125 | 37.64 | 7383 |
| walking_xyz | MicroTail | 100 | 222726 | 72.50 | 204709 | 1.000000 | 0.958673 | 164.51 | 13279 |
| walking_xyz | Free+Gauge | 100 | 222718 | 72.50 | 0 | 0.992904 | 0.971416 | 165.07 | 13279 |


资源耗时包含模型加载、跟踪、遥测、Final BA、保存与Filler，不含传输。显存每2秒nvidia-smi采样，可能漏掉瞬时峰值。Free+Gauge的Pass2像素数为0表示prior禁用，不表示没有几何约束；MicroTail的s_restore=1表示该臂不执行Gauge。

Final/pre为逐像素视差比的中位数，不等于两个中位数之比或轨迹尺度比。Gauge恢复的是Pass1建立的锚，不保证该锚相对pre-final未偏移：Night两臂约1.18的结果正说明这一点。

## 结论与后续边界

1. **优先保留Free+Gauge作为研究线索，当前不晋级。** 它在6/8条最终完整SE3优于MicroTail，Bonn、Downtown1、Downtown3及Day/Rain的SE3下降较明显；Downtown3 Sim3仍超过父基线5%上限。
2. **MicroTail也不能作为通过门禁的增强。** 它在Walking和Night的最终SE3优于Free+Gauge，VIPER四条Sim3均低于父基线，但Downtown3的Sim3退化更大，Night视差比同样越界。
3. **SE3全面改善不足以证明可靠。** 两臂通过实景所有绝对SE3上限和5% SE3退化门禁，Bonn/Walking/Downtown1的Sim3门禁也通过；共同失败集中在Downtown3形状和Night锚定稳定性。
4. **Gauge实现正确不等于尺度锚正确。** 它数学上保持投影不变，恢复步骤和finally时序均通过，但Pass1本身可以改变尺度。Night Free+Gauge对齐尺度仍约14.62，MicroTail仍约17.20，无法称为尺度问题已解决。
5. 两臂都是结束后的Final BA研究，未新增在线修正，不能宣称在线漂移抑制成功。没有CleanStatic独立消融，不能把父基线到本轮的全部收益单独归于静态筛选、Pass1锚定或Gauge。
6. 当前仅seed43和八条开发序列；未验证多种子稳定性、泛化或实时速度。没有根据本轮GT修改方法或重跑。两臂均未过全部门禁，Stage2C_started=false，远端继续在线。

完整指标与RPE：scoring/ALL_TRAJECTORY_METRICS.csv、COMMON_SUPPORT_METRICS.csv；尺度补充：SUPPORT_SUMMARY_METRICS.csv；唯一父基线对照：BASELINE_COMPARISONS.csv；两策略对照：ARM_COMPARISON.csv；门禁：ROUTE2_GATE_ASSESSMENT.json。
