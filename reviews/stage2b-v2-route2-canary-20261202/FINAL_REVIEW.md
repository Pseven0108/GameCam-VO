# Stage 2B-v2 Route-2：24次完整轨迹实验

**结论：两项实现修复均通过，但三个方案均未通过全部预注册数值门禁；不进入Stage 2C。**

M3D-Final的最终SE3 ATE在8/8序列下降，值得保留为后续研究线索。Downtown3的Sim3形状误差却从0.130085 m升到0.275489 m（+111.78%）；Bonn也超过5%形状退化限值，不能据SE3下降宣布成功。加入后初始化掩码后，真实序列仅有小幅额外改善，VIPER的Day、Night、Rain、Snow四条完整SE3均比M3D-Final更差，其中Rain为+58.58%。DA3掩码方案也未通过Downtown1和Night数值门禁。

完成8序列×3臂、固定seed43；复用Stage2A的16个M3D_FocalFix/DA3_Direct父基线，共40条运行、每条三种输出。Native/E1未重跑，不作为本轮直接父基线。没有训练、多种子扩跑或Stage2C。

**电源状态：用户最新要求“实验结束后不关机”，覆盖早先冻结文件中的关机要求。保持远端实例在线。** 见`POWER_POLICY_OVERRIDE.json`。

## 实验与封存

- 24/24运行成功并回传；每次均保存完整预测轨迹、首次因果释放、终态关键帧和地图原始证据。
- 本地与远端CPU检查各14组通过；Snow034 M3D掩码臂先通过冒烟，作为24次之一，没有重跑或用GT筛选。
- 初始化两阶段不累计`_kf_fe_steps`，冲突恒为0；新关键帧前三次成功的非初始化BA保护；天空阈值0.020。
- Final BA原生CUDA实参核验：Pass1七次min(base_gamma,0.001)，Pass2十二次min(base_gamma,0.0004)。Final原生U更新标志、W/U路径和gamma_prior保留，finally恢复gamma和metric标志。
- FinalOnly始终仅做物理清洗。未使用ScaleTether，未更改模型、焦距转换、K、输入、原版源码或冻结扩展。
- 矩阵封存覆盖594文件，SHA256：`79317dbf17df1cf9df8cebc3370c84608d0f7e9b97794b16406c9b82cbc7c5bc`。完成封存并逐文件复核后，才首次查看并适配本轮独立评分源码；评分器仅改三个臂名、封存状态兼容及模块标签，度量公式未改。
- 评分适配时间unix=1796164582.544657；封存时间unix=1796164375.25361。`SCORER_ADAPTATION_AUDIT.json`保留两者哈希与顺序。
- 本轮按既定规则先封存后评分；旧Stage2B报告中的“提前查看评分源码”偏差描述不适用于本轮。Stage2A复用基线的历史协议仍以其原始记录为准。

## 方法缩写

| 表内名称 | 实际臂名 |
|---|---|
| M3D-2A | M3D_FocalFix |
| M3D-Final | R2v2_M3D_FinalOnly |
| M3D-MaskFinal | R2v2_M3D_PostInitMaskFinal |
| DA3-2A | DA3_Direct |
| DA3-MaskFinal | R2v2_DA3_PostInitMaskFinal |


## 最终完整轨迹：完整与共同支持

ATE越小越好。真实序列单位m；VIPER仅为game units，不能解释为米或与真实序列混合平均。SE3只消除整体刚体坐标系差异；Sim3另外拟合一个全局尺度。下表完整支持指每种方法自己的输出；共同支持指五方法时间戳交集。所有final_full输出均覆盖100%输入帧，故这两套最终完整表数值相同。Downtown的GT时间戳仅匹配其中部分输入：Downtown1为689/1427，Downtown3为682/1438；这不是预测缺帧。关键帧集合可不同，后文另列两套支持。

### OWN_OUTPUT_SUPPORT — 真实序列（m）

| 序列 | M3D-2A | M3D-Final | M3D-MaskFinal | DA3-2A | DA3-MaskFinal |
|---|---|---|---|---|---|
| downtown1 | 0.484803 | 0.392489 | 0.392348 | 0.449769 | 0.539223 |
| downtown3 | 0.315046 | 0.283582 | 0.270187 | 0.435902 | 0.234863 |
| bonn_crowd | 0.030549 | 0.017672 | 0.017378 | 0.032715 | 0.016535 |
| walking_xyz | 0.022091 | 0.012625 | 0.012237 | 0.026784 | 0.012990 |


### OWN_OUTPUT_SUPPORT — VIPER（game units）

| 序列 | M3D-2A | M3D-Final | M3D-MaskFinal | DA3-2A | DA3-MaskFinal |
|---|---|---|---|---|---|
| Day004 | 1.679653 | 1.419804 | 1.599578 | 3.584450 | 3.874552 |
| Night010 | 34.861374 | 33.631629 | 34.275509 | 34.443631 | 34.391919 |
| Rain031 | 4.369376 | 3.829662 | 6.072979 | 8.031592 | 7.692449 |
| Snow034 | 2.903173 | 2.103366 | 2.108200 | 2.828451 | 2.094815 |


### INTERSECTION_OF_ALL_FIVE_METHODS — 真实序列（m）

| 序列 | M3D-2A | M3D-Final | M3D-MaskFinal | DA3-2A | DA3-MaskFinal |
|---|---|---|---|---|---|
| downtown1 | 0.484803 | 0.392489 | 0.392348 | 0.449769 | 0.539223 |
| downtown3 | 0.315046 | 0.283582 | 0.270187 | 0.435902 | 0.234863 |
| bonn_crowd | 0.030549 | 0.017672 | 0.017378 | 0.032715 | 0.016535 |
| walking_xyz | 0.022091 | 0.012625 | 0.012237 | 0.026784 | 0.012990 |


### INTERSECTION_OF_ALL_FIVE_METHODS — VIPER（game units）

| 序列 | M3D-2A | M3D-Final | M3D-MaskFinal | DA3-2A | DA3-MaskFinal |
|---|---|---|---|---|---|
| Day004 | 1.679653 | 1.419804 | 1.599578 | 3.584450 | 3.874552 |
| Night010 | 34.861374 | 33.631629 | 34.275509 | 34.443631 | 34.391919 |
| Rain031 | 4.369376 | 3.829662 | 6.072979 | 8.031592 | 7.692449 |
| Snow034 | 2.903173 | 2.103366 | 2.108200 | 2.828451 | 2.094815 |


## 父基线对照与门禁

- **M3D-Final**：相对M3D-2A，完整SE3下降8/8，退化超过5%为0/8；全部数值门禁**未通过**。
  - bonn_crowd：sim3_ate_rmse_MAX_REGRESSION_RATIO，实测1.085324，阈值1.05。
  - downtown3：sim3_ate_rmse_MAX_REGRESSION_RATIO，实测2.117756，阈值1.05。
- **M3D-MaskFinal**：相对M3D-2A，完整SE3下降7/8，退化超过5%为1/8；全部数值门禁**未通过**。
  - bonn_crowd：sim3_ate_rmse_MAX_REGRESSION_RATIO，实测1.062958，阈值1.05。
  - downtown3：sim3_ate_rmse_MAX_REGRESSION_RATIO，实测2.057391，阈值1.05。
- **DA3-MaskFinal**：相对DA3-2A，完整SE3下降6/8，退化超过5%为2/8；全部数值门禁**未通过**。
  - downtown1：SE3_ABSOLUTE_MAX，实测0.539223，阈值0.45。
  - downtown1：se3_ate_rmse_MAX_REGRESSION_RATIO，实测1.198889，阈值1.05。
  - train_010_00245-00308：FINAL_OVER_PRE_DISPARITY_RANGE，实测1.168081，阈值[0.85, 1.15]。

下表变化为新值/父基线−1，负数表示ATE下降；abs(log尺度)差值为新值−父基线，负数表示整体尺度更接近1。

| 序列 | 方法 | SE3变化% | Sim3变化% | 对齐尺度 | abs(log尺度)差 |
|---|---|---|---|---|---|
| downtown1 | M3D-Final | -19.04 | -32.68 | 1.037301 | -0.008108 |
| downtown3 | M3D-Final | -9.99 | +111.78 | 0.992266 | -0.026035 |
| bonn_crowd | M3D-Final | -42.15 | +8.53 | 0.904698 | -0.138135 |
| walking_xyz | M3D-Final | -42.85 | +1.01 | 1.009738 | -0.053664 |
| Day004 | M3D-Final | -15.47 | -61.83 | 1.061544 | -0.007514 |
| Night010 | M3D-Final | -3.53 | +4.88 | 13.057614 | -1.474480 |
| Rain031 | M3D-Final | -12.35 | -58.71 | 1.418837 | -0.046734 |
| Snow034 | M3D-Final | -27.55 | -48.51 | 1.270961 | -0.108731 |
| downtown1 | M3D-MaskFinal | -19.07 | -32.86 | 1.037293 | -0.008116 |
| downtown3 | M3D-MaskFinal | -14.24 | +105.74 | 0.995727 | -0.029517 |
| bonn_crowd | M3D-MaskFinal | -43.11 | +6.30 | 0.905604 | -0.139135 |
| walking_xyz | M3D-MaskFinal | -44.61 | +0.07 | 1.004174 | -0.059189 |
| Day004 | M3D-MaskFinal | -4.77 | -58.86 | 1.069964 | +0.000387 |
| Night010 | M3D-MaskFinal | -1.68 | +25.56 | 15.639412 | -1.294058 |
| Rain031 | M3D-MaskFinal | +38.99 | -78.25 | 1.892281 | +0.241211 |
| Snow034 | M3D-MaskFinal | -27.38 | -49.99 | 1.271753 | -0.108107 |
| downtown1 | DA3-MaskFinal | +19.89 | +2.23 | 0.951804 | +0.008151 |
| downtown3 | DA3-MaskFinal | -46.12 | -38.64 | 0.987930 | -0.019685 |
| bonn_crowd | DA3-MaskFinal | -49.46 | -6.89 | 0.907833 | -0.156835 |
| walking_xyz | DA3-MaskFinal | -51.50 | -1.27 | 1.016754 | -0.066158 |
| Day004 | DA3-MaskFinal | +8.09 | -54.61 | 1.189777 | +0.017946 |
| Night010 | DA3-MaskFinal | -0.15 | +103.79 | 12.470435 | -1.059237 |
| Rain031 | DA3-MaskFinal | -4.22 | +17.10 | 2.478580 | -0.068609 |
| Snow034 | DA3-MaskFinal | -25.94 | -62.63 | 1.269564 | -0.099153 |


## 掩码单独归因：M3D-MaskFinal 相对 M3D-Final

两者使用相同物理清洗和两阶段Final锚定，差别是后初始化冲突掩码，因此该差值隔离本轮掩码开关的影响。Final完整支持与共同支持相同；在线与终态关键帧的两套差值均在`scoring/MASK_ATTRIBUTION.csv`。由于每臂只有一次GPU运行，小差值仍可能包含运行数值波动。

| 序列 | SE3绝对差 | SE3变化% | Sim3变化% | abs(log尺度)差 |
|---|---|---|---|---|
| downtown1 | -0.000141 | -0.04 | -0.27 | -0.000008 |
| downtown3 | -0.013395 | -4.72 | -2.85 | -0.003482 |
| bonn_crowd | -0.000294 | -1.67 | -2.06 | -0.001001 |
| walking_xyz | -0.000388 | -3.08 | -0.94 | -0.005525 |
| Day004 | +0.179774 | +12.66 | +7.80 | +0.007900 |
| Night010 | +0.643879 | +1.91 | +19.71 | +0.180423 |
| Rain031 | +2.243317 | +58.58 | -47.32 | +0.287945 |
| Snow034 | +0.004833 | +0.23 | -2.87 | +0.000623 |


真实四条SE3增益约0.04%–4.72%；VIPER四条SE3均退化。Rain虽然Sim3从0.505929降到0.266539，SE3却从3.829662升到6.072979，整体尺度从1.418837偏到1.892281，说明形状与尺度存在相反变化。不能把像素屏蔽比例正常当成运动修正有效的证据。

## 在线、终态关键帧和完整输出的两套详细表

`online_keyframes`是前端首次释放，保留其当时的位姿；`final_keyframes`是Final BA后的关键帧；`final_full`是Filler完整输出。首次释放评分的SE3/Sim3对齐仅用于事后度量，不向在线算法反馈GT或尺度。Final锚定的主要收益发生在结束后的BA，不能宣称为在线修正收益。

### OWN_OUTPUT_SUPPORT

| 序列 | 方法 | 阶段 | GT配对 | SE3 ATE | Sim3 ATE | 对齐尺度 | abs(log尺度) |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D-2A | online_keyframes | 189 | 0.550963 | 0.326808 | 1.040715 | 0.039908 |
| downtown1 | M3D-2A | final_keyframes | 189 | 0.497892 | 0.156462 | 1.043487 | 0.042568 |
| downtown1 | M3D-2A | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.044730 |
| downtown1 | M3D-Final | online_keyframes | 189 | 0.550504 | 0.326097 | 1.040710 | 0.039903 |
| downtown1 | M3D-Final | final_keyframes | 189 | 0.411493 | 0.105742 | 1.036335 | 0.035690 |
| downtown1 | M3D-Final | final_full | 689 | 0.392489 | 0.098765 | 1.037301 | 0.036622 |
| downtown1 | M3D-MaskFinal | online_keyframes | 189 | 0.548126 | 0.329111 | 1.040214 | 0.039426 |
| downtown1 | M3D-MaskFinal | final_keyframes | 189 | 0.410660 | 0.105674 | 1.036255 | 0.035613 |
| downtown1 | M3D-MaskFinal | final_full | 689 | 0.392348 | 0.098502 | 1.037293 | 0.036614 |
| downtown1 | DA3-2A | online_keyframes | 188 | 0.591797 | 0.304321 | 0.957055 | 0.043894 |
| downtown1 | DA3-2A | final_keyframes | 188 | 0.491837 | 0.069442 | 0.958743 | 0.042132 |
| downtown1 | DA3-2A | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 0.041246 |
| downtown1 | DA3-MaskFinal | online_keyframes | 188 | 0.596560 | 0.309238 | 0.956844 | 0.044115 |
| downtown1 | DA3-MaskFinal | final_keyframes | 188 | 0.574546 | 0.062544 | 0.951950 | 0.049242 |
| downtown1 | DA3-MaskFinal | final_full | 689 | 0.539223 | 0.068013 | 0.951804 | 0.049396 |
| downtown3 | M3D-2A | online_keyframes | 188 | 0.311871 | 0.164513 | 1.034043 | 0.033476 |
| downtown3 | M3D-2A | final_keyframes | 188 | 0.304886 | 0.118512 | 1.036164 | 0.035525 |
| downtown3 | M3D-2A | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.033799 |
| downtown3 | M3D-Final | online_keyframes | 188 | 0.312063 | 0.164466 | 1.034077 | 0.033509 |
| downtown3 | M3D-Final | final_keyframes | 188 | 0.287624 | 0.278368 | 0.991083 | 0.008957 |
| downtown3 | M3D-Final | final_full | 682 | 0.283582 | 0.275489 | 0.992266 | 0.007764 |
| downtown3 | M3D-MaskFinal | online_keyframes | 188 | 0.312330 | 0.161831 | 1.034333 | 0.033757 |
| downtown3 | M3D-MaskFinal | final_keyframes | 188 | 0.271451 | 0.267890 | 0.994583 | 0.005432 |
| downtown3 | M3D-MaskFinal | final_full | 682 | 0.270187 | 0.267636 | 0.995727 | 0.004282 |
| downtown3 | DA3-2A | online_keyframes | 186 | 0.440116 | 0.353188 | 1.034067 | 0.033500 |
| downtown3 | DA3-2A | final_keyframes | 186 | 0.419590 | 0.325135 | 1.034413 | 0.033834 |
| downtown3 | DA3-2A | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.031828 |
| downtown3 | DA3-MaskFinal | online_keyframes | 186 | 0.377040 | 0.248908 | 1.036819 | 0.036158 |
| downtown3 | DA3-MaskFinal | final_keyframes | 186 | 0.228470 | 0.199377 | 0.986205 | 0.013891 |
| downtown3 | DA3-MaskFinal | final_full | 682 | 0.234863 | 0.209851 | 0.987930 | 0.012144 |
| bonn_crowd | M3D-2A | online_keyframes | 112 | 0.023573 | 0.017265 | 0.873028 | 0.135788 |
| bonn_crowd | M3D-2A | final_keyframes | 112 | 0.036387 | 0.014906 | 0.769316 | 0.262254 |
| bonn_crowd | M3D-2A | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 0.238289 |
| bonn_crowd | M3D-Final | online_keyframes | 112 | 0.023495 | 0.017251 | 0.873720 | 0.134995 |
| bonn_crowd | M3D-Final | final_keyframes | 112 | 0.022312 | 0.016333 | 0.879070 | 0.128891 |
| bonn_crowd | M3D-Final | final_full | 928 | 0.017672 | 0.013963 | 0.904698 | 0.100154 |
| bonn_crowd | M3D-MaskFinal | online_keyframes | 112 | 0.023997 | 0.017631 | 0.871392 | 0.137663 |
| bonn_crowd | M3D-MaskFinal | final_keyframes | 112 | 0.021994 | 0.016140 | 0.880914 | 0.126795 |
| bonn_crowd | M3D-MaskFinal | final_full | 928 | 0.017378 | 0.013675 | 0.905604 | 0.099153 |
| bonn_crowd | DA3-2A | online_keyframes | 110 | 0.025607 | 0.021882 | 0.890562 | 0.115903 |
| bonn_crowd | DA3-2A | final_keyframes | 110 | 0.035837 | 0.014635 | 0.769889 | 0.261508 |
| bonn_crowd | DA3-2A | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 0.253529 |
| bonn_crowd | DA3-MaskFinal | online_keyframes | 110 | 0.025416 | 0.021773 | 0.891969 | 0.114324 |
| bonn_crowd | DA3-MaskFinal | final_keyframes | 110 | 0.018445 | 0.013863 | 0.900042 | 0.105314 |
| bonn_crowd | DA3-MaskFinal | final_full | 928 | 0.016535 | 0.012811 | 0.907833 | 0.096694 |
| walking_xyz | M3D-2A | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.033983 |
| walking_xyz | M3D-2A | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.067257 |
| walking_xyz | M3D-2A | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 0.063354 |
| walking_xyz | M3D-Final | online_keyframes | 100 | 0.023013 | 0.021154 | 1.030908 | 0.030440 |
| walking_xyz | M3D-Final | final_keyframes | 100 | 0.012982 | 0.012356 | 1.013332 | 0.013244 |
| walking_xyz | M3D-Final | final_full | 858 | 0.012625 | 0.012288 | 1.009738 | 0.009691 |
| walking_xyz | M3D-MaskFinal | online_keyframes | 100 | 0.023466 | 0.021503 | 1.032078 | 0.031575 |
| walking_xyz | M3D-MaskFinal | final_keyframes | 100 | 0.012472 | 0.012245 | 1.007892 | 0.007861 |
| walking_xyz | M3D-MaskFinal | final_full | 858 | 0.012237 | 0.012173 | 1.004174 | 0.004165 |
| walking_xyz | DA3-2A | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.035372 |
| walking_xyz | DA3-2A | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.086640 |
| walking_xyz | DA3-2A | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 0.082773 |
| walking_xyz | DA3-MaskFinal | online_keyframes | 100 | 0.023797 | 0.021213 | 1.037002 | 0.036334 |
| walking_xyz | DA3-MaskFinal | final_keyframes | 100 | 0.013567 | 0.012109 | 1.020631 | 0.020421 |
| walking_xyz | DA3-MaskFinal | final_full | 858 | 0.012990 | 0.012010 | 1.016754 | 0.016616 |
| Day004 | M3D-2A | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.066620 |
| Day004 | M3D-2A | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.066898 |
| Day004 | M3D-2A | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.067239 |
| Day004 | M3D-Final | online_keyframes | 52 | 1.813493 | 0.703266 | 1.068897 | 0.066627 |
| Day004 | M3D-Final | final_keyframes | 52 | 1.513005 | 0.234951 | 1.061137 | 0.059341 |
| Day004 | M3D-Final | final_full | 64 | 1.419804 | 0.226030 | 1.061544 | 0.059725 |
| Day004 | M3D-MaskFinal | online_keyframes | 52 | 2.092018 | 0.807915 | 1.080402 | 0.077333 |
| Day004 | M3D-MaskFinal | final_keyframes | 52 | 1.702941 | 0.250713 | 1.069438 | 0.067133 |
| Day004 | M3D-MaskFinal | final_full | 64 | 1.599578 | 0.243663 | 1.069964 | 0.067625 |
| Day004 | DA3-2A | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.094040 |
| Day004 | DA3-2A | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.159544 |
| Day004 | DA3-2A | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.155820 |
| Day004 | DA3-MaskFinal | online_keyframes | 52 | 2.966863 | 1.520858 | 1.109091 | 0.103541 |
| Day004 | DA3-MaskFinal | final_keyframes | 52 | 4.170208 | 0.383370 | 1.190591 | 0.174450 |
| Day004 | DA3-MaskFinal | final_full | 64 | 3.874552 | 0.377756 | 1.189777 | 0.173765 |
| Night010 | M3D-2A | online_keyframes | 28 | 25.844016 | 20.824746 | 19.167414 | 2.953212 |
| Night010 | M3D-2A | final_keyframes | 28 | 25.892059 | 14.474779 | 39.882124 | 3.685928 |
| Night010 | M3D-2A | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 4.043852 |
| Night010 | M3D-Final | online_keyframes | 28 | 26.426294 | 21.994896 | 18.466294 | 2.915947 |
| Night010 | M3D-Final | final_keyframes | 28 | 25.007996 | 14.360572 | 10.008899 | 2.303475 |
| Night010 | M3D-Final | final_full | 64 | 33.631629 | 21.941553 | 13.057614 | 2.569371 |
| Night010 | M3D-MaskFinal | online_keyframes | 28 | 26.485739 | 22.048176 | 20.953826 | 3.042321 |
| Night010 | M3D-MaskFinal | final_keyframes | 28 | 25.754091 | 16.502890 | 14.437599 | 2.669836 |
| Night010 | M3D-MaskFinal | final_full | 64 | 34.275509 | 26.266889 | 15.639412 | 2.749794 |
| Night010 | DA3-2A | online_keyframes | 28 | 25.666948 | 20.905969 | 13.932040 | 2.634191 |
| Night010 | DA3-2A | final_keyframes | 28 | 25.755701 | 11.006535 | 36.413727 | 3.594946 |
| Night010 | DA3-2A | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 3.582598 |
| Night010 | DA3-MaskFinal | online_keyframes | 28 | 25.723658 | 20.954508 | 15.097043 | 2.714499 |
| Night010 | DA3-MaskFinal | final_keyframes | 28 | 25.374769 | 20.893073 | 9.679920 | 2.270054 |
| Night010 | DA3-MaskFinal | final_full | 64 | 34.391919 | 29.159311 | 12.470435 | 2.523361 |
| Rain031 | M3D-2A | online_keyframes | 36 | 3.225671 | 2.556349 | 1.216783 | 0.196210 |
| Rain031 | M3D-2A | final_keyframes | 36 | 3.875871 | 1.126428 | 1.489949 | 0.398742 |
| Rain031 | M3D-2A | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.396572 |
| Rain031 | M3D-Final | online_keyframes | 35 | 3.645031 | 2.605927 | 1.305593 | 0.266657 |
| Rain031 | M3D-Final | final_keyframes | 35 | 3.329609 | 0.491857 | 1.417263 | 0.348728 |
| Rain031 | M3D-Final | final_full | 64 | 3.829662 | 0.505929 | 1.418837 | 0.349838 |
| Rain031 | M3D-MaskFinal | online_keyframes | 34 | 5.334301 | 2.365914 | 1.757181 | 0.563711 |
| Rain031 | M3D-MaskFinal | final_keyframes | 34 | 5.349709 | 0.263912 | 1.890797 | 0.636998 |
| Rain031 | M3D-MaskFinal | final_full | 64 | 6.072979 | 0.266539 | 1.892281 | 0.637783 |
| Rain031 | DA3-2A | online_keyframes | 33 | 6.169802 | 2.452679 | 2.017570 | 0.701894 |
| Rain031 | DA3-2A | final_keyframes | 33 | 7.181517 | 0.488879 | 2.660643 | 0.978568 |
| Rain031 | DA3-2A | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.976294 |
| Rain031 | DA3-MaskFinal | online_keyframes | 30 | 8.304223 | 2.022937 | 4.458025 | 1.494706 |
| Rain031 | DA3-MaskFinal | final_keyframes | 30 | 6.325058 | 0.571911 | 2.477370 | 0.907198 |
| Rain031 | DA3-MaskFinal | final_full | 64 | 7.692449 | 0.603421 | 2.478580 | 0.907686 |
| Snow034 | M3D-2A | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.309409 |
| Snow034 | M3D-2A | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.348291 |
| Snow034 | M3D-2A | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.348504 |
| Snow034 | M3D-Final | online_keyframes | 20 | 2.646915 | 0.035819 | 1.362632 | 0.309418 |
| Snow034 | M3D-Final | final_keyframes | 20 | 2.119445 | 0.012130 | 1.270822 | 0.239664 |
| Snow034 | M3D-Final | final_full | 64 | 2.103366 | 0.011852 | 1.270961 | 0.239773 |
| Snow034 | M3D-MaskFinal | online_keyframes | 20 | 2.648564 | 0.034892 | 1.362942 | 0.309646 |
| Snow034 | M3D-MaskFinal | final_keyframes | 20 | 2.124284 | 0.011786 | 1.271609 | 0.240283 |
| Snow034 | M3D-MaskFinal | final_full | 64 | 2.108200 | 0.011512 | 1.271753 | 0.240396 |
| Snow034 | DA3-2A | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.313655 |
| Snow034 | DA3-2A | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.337616 |
| Snow034 | DA3-2A | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.337827 |
| Snow034 | DA3-MaskFinal | online_keyframes | 20 | 2.680327 | 0.032864 | 1.368906 | 0.314012 |
| Snow034 | DA3-MaskFinal | final_keyframes | 20 | 2.111106 | 0.009081 | 1.269472 | 0.238601 |
| Snow034 | DA3-MaskFinal | final_full | 64 | 2.094815 | 0.009240 | 1.269564 | 0.238674 |


### INTERSECTION_OF_ALL_FIVE_METHODS

| 序列 | 方法 | 阶段 | GT配对 | SE3 ATE | Sim3 ATE | 对齐尺度 | abs(log尺度) |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D-2A | online_keyframes | 186 | 0.551491 | 0.326273 | 1.040792 | 0.039982 |
| downtown1 | M3D-2A | final_keyframes | 186 | 0.496342 | 0.156721 | 1.043298 | 0.042386 |
| downtown1 | M3D-2A | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.044730 |
| downtown1 | M3D-Final | online_keyframes | 186 | 0.551030 | 0.325555 | 1.040787 | 0.039978 |
| downtown1 | M3D-Final | final_keyframes | 186 | 0.411123 | 0.105649 | 1.036280 | 0.035638 |
| downtown1 | M3D-Final | final_full | 689 | 0.392489 | 0.098765 | 1.037301 | 0.036622 |
| downtown1 | M3D-MaskFinal | online_keyframes | 186 | 0.548651 | 0.328632 | 1.040288 | 0.039497 |
| downtown1 | M3D-MaskFinal | final_keyframes | 186 | 0.410245 | 0.105632 | 1.036195 | 0.035555 |
| downtown1 | M3D-MaskFinal | final_full | 689 | 0.392348 | 0.098502 | 1.037293 | 0.036614 |
| downtown1 | DA3-2A | online_keyframes | 186 | 0.590139 | 0.303125 | 0.957276 | 0.043664 |
| downtown1 | DA3-2A | final_keyframes | 186 | 0.493595 | 0.069616 | 0.958719 | 0.042157 |
| downtown1 | DA3-2A | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 0.041246 |
| downtown1 | DA3-MaskFinal | online_keyframes | 186 | 0.594882 | 0.308040 | 0.957067 | 0.043881 |
| downtown1 | DA3-MaskFinal | final_keyframes | 186 | 0.575192 | 0.061239 | 0.952023 | 0.049166 |
| downtown1 | DA3-MaskFinal | final_full | 689 | 0.539223 | 0.068013 | 0.951804 | 0.049396 |
| downtown3 | M3D-2A | online_keyframes | 170 | 0.311648 | 0.164045 | 1.034188 | 0.033617 |
| downtown3 | M3D-2A | final_keyframes | 170 | 0.304060 | 0.117502 | 1.036251 | 0.035610 |
| downtown3 | M3D-2A | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.033799 |
| downtown3 | M3D-Final | online_keyframes | 170 | 0.311838 | 0.164007 | 1.034221 | 0.033649 |
| downtown3 | M3D-Final | final_keyframes | 170 | 0.285832 | 0.277115 | 0.991333 | 0.008705 |
| downtown3 | M3D-Final | final_full | 682 | 0.283582 | 0.275489 | 0.992266 | 0.007764 |
| downtown3 | M3D-MaskFinal | online_keyframes | 170 | 0.311588 | 0.161489 | 1.034387 | 0.033809 |
| downtown3 | M3D-MaskFinal | final_keyframes | 170 | 0.270153 | 0.266855 | 0.994775 | 0.005239 |
| downtown3 | M3D-MaskFinal | final_full | 682 | 0.270187 | 0.267636 | 0.995727 | 0.004282 |
| downtown3 | DA3-2A | online_keyframes | 170 | 0.445339 | 0.357585 | 1.034278 | 0.033703 |
| downtown3 | DA3-2A | final_keyframes | 170 | 0.415457 | 0.325109 | 1.033368 | 0.032823 |
| downtown3 | DA3-2A | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.031828 |
| downtown3 | DA3-MaskFinal | online_keyframes | 170 | 0.379948 | 0.251974 | 1.036794 | 0.036133 |
| downtown3 | DA3-MaskFinal | final_keyframes | 170 | 0.229734 | 0.200408 | 0.986180 | 0.013916 |
| downtown3 | DA3-MaskFinal | final_full | 682 | 0.234863 | 0.209851 | 0.987930 | 0.012144 |
| bonn_crowd | M3D-2A | online_keyframes | 79 | 0.023322 | 0.016809 | 0.874517 | 0.134083 |
| bonn_crowd | M3D-2A | final_keyframes | 79 | 0.034479 | 0.013997 | 0.782048 | 0.245839 |
| bonn_crowd | M3D-2A | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 0.238289 |
| bonn_crowd | M3D-Final | online_keyframes | 79 | 0.023215 | 0.016791 | 0.875448 | 0.133019 |
| bonn_crowd | M3D-Final | final_keyframes | 79 | 0.018803 | 0.014386 | 0.903229 | 0.101779 |
| bonn_crowd | M3D-Final | final_full | 928 | 0.017672 | 0.013963 | 0.904698 | 0.100154 |
| bonn_crowd | M3D-MaskFinal | online_keyframes | 79 | 0.023994 | 0.017404 | 0.872064 | 0.136892 |
| bonn_crowd | M3D-MaskFinal | final_keyframes | 79 | 0.021189 | 0.016143 | 0.891507 | 0.114842 |
| bonn_crowd | M3D-MaskFinal | final_full | 928 | 0.017378 | 0.013675 | 0.905604 | 0.099153 |
| bonn_crowd | DA3-2A | online_keyframes | 79 | 0.026075 | 0.022513 | 0.894607 | 0.111371 |
| bonn_crowd | DA3-2A | final_keyframes | 79 | 0.034467 | 0.012036 | 0.778155 | 0.250830 |
| bonn_crowd | DA3-2A | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 0.253529 |
| bonn_crowd | DA3-MaskFinal | online_keyframes | 79 | 0.025916 | 0.022407 | 0.895590 | 0.110272 |
| bonn_crowd | DA3-MaskFinal | final_keyframes | 79 | 0.016167 | 0.011632 | 0.909855 | 0.094470 |
| bonn_crowd | DA3-MaskFinal | final_full | 928 | 0.016535 | 0.012811 | 0.907833 | 0.096694 |
| walking_xyz | M3D-2A | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.033983 |
| walking_xyz | M3D-2A | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.067257 |
| walking_xyz | M3D-2A | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 0.063354 |
| walking_xyz | M3D-Final | online_keyframes | 100 | 0.023013 | 0.021154 | 1.030908 | 0.030440 |
| walking_xyz | M3D-Final | final_keyframes | 100 | 0.012982 | 0.012356 | 1.013332 | 0.013244 |
| walking_xyz | M3D-Final | final_full | 858 | 0.012625 | 0.012288 | 1.009738 | 0.009691 |
| walking_xyz | M3D-MaskFinal | online_keyframes | 100 | 0.023466 | 0.021503 | 1.032078 | 0.031575 |
| walking_xyz | M3D-MaskFinal | final_keyframes | 100 | 0.012472 | 0.012245 | 1.007892 | 0.007861 |
| walking_xyz | M3D-MaskFinal | final_full | 858 | 0.012237 | 0.012173 | 1.004174 | 0.004165 |
| walking_xyz | DA3-2A | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.035372 |
| walking_xyz | DA3-2A | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.086640 |
| walking_xyz | DA3-2A | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 0.082773 |
| walking_xyz | DA3-MaskFinal | online_keyframes | 100 | 0.023797 | 0.021213 | 1.037002 | 0.036334 |
| walking_xyz | DA3-MaskFinal | final_keyframes | 100 | 0.013567 | 0.012109 | 1.020631 | 0.020421 |
| walking_xyz | DA3-MaskFinal | final_full | 858 | 0.012990 | 0.012010 | 1.016754 | 0.016616 |
| Day004 | M3D-2A | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.066620 |
| Day004 | M3D-2A | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.066898 |
| Day004 | M3D-2A | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.067239 |
| Day004 | M3D-Final | online_keyframes | 52 | 1.813493 | 0.703266 | 1.068897 | 0.066627 |
| Day004 | M3D-Final | final_keyframes | 52 | 1.513005 | 0.234951 | 1.061137 | 0.059341 |
| Day004 | M3D-Final | final_full | 64 | 1.419804 | 0.226030 | 1.061544 | 0.059725 |
| Day004 | M3D-MaskFinal | online_keyframes | 52 | 2.092018 | 0.807915 | 1.080402 | 0.077333 |
| Day004 | M3D-MaskFinal | final_keyframes | 52 | 1.702941 | 0.250713 | 1.069438 | 0.067133 |
| Day004 | M3D-MaskFinal | final_full | 64 | 1.599578 | 0.243663 | 1.069964 | 0.067625 |
| Day004 | DA3-2A | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.094040 |
| Day004 | DA3-2A | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.159544 |
| Day004 | DA3-2A | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.155820 |
| Day004 | DA3-MaskFinal | online_keyframes | 52 | 2.966863 | 1.520858 | 1.109091 | 0.103541 |
| Day004 | DA3-MaskFinal | final_keyframes | 52 | 4.170208 | 0.383370 | 1.190591 | 0.174450 |
| Day004 | DA3-MaskFinal | final_full | 64 | 3.874552 | 0.377756 | 1.189777 | 0.173765 |
| Night010 | M3D-2A | online_keyframes | 27 | 23.276804 | 15.106786 | 21.904262 | 3.086681 |
| Night010 | M3D-2A | final_keyframes | 27 | 23.443654 | 11.671943 | 37.555744 | 3.625826 |
| Night010 | M3D-2A | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 4.043852 |
| Night010 | M3D-Final | online_keyframes | 27 | 23.279447 | 14.961485 | 22.280178 | 3.103697 |
| Night010 | M3D-Final | final_keyframes | 27 | 21.894587 | 10.431668 | 9.427434 | 2.243624 |
| Night010 | M3D-Final | final_full | 64 | 33.631629 | 21.941553 | 13.057614 | 2.569371 |
| Night010 | M3D-MaskFinal | online_keyframes | 27 | 23.359484 | 14.984052 | 25.398202 | 3.234678 |
| Night010 | M3D-MaskFinal | final_keyframes | 27 | 22.625085 | 11.449404 | 14.041986 | 2.642052 |
| Night010 | M3D-MaskFinal | final_full | 64 | 34.275509 | 26.266889 | 15.639412 | 2.749794 |
| Night010 | DA3-2A | online_keyframes | 27 | 23.047158 | 15.250423 | 15.923129 | 2.767773 |
| Night010 | DA3-2A | final_keyframes | 27 | 23.350975 | 10.028392 | 34.116524 | 3.529782 |
| Night010 | DA3-2A | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 3.582598 |
| Night010 | DA3-MaskFinal | online_keyframes | 27 | 23.124278 | 15.437381 | 17.169428 | 2.843130 |
| Night010 | DA3-MaskFinal | final_keyframes | 27 | 22.882772 | 18.261949 | 9.245966 | 2.224187 |
| Night010 | DA3-MaskFinal | final_full | 64 | 34.391919 | 29.159311 | 12.470435 | 2.523361 |
| Rain031 | M3D-2A | online_keyframes | 29 | 3.123582 | 2.615782 | 1.200442 | 0.182689 |
| Rain031 | M3D-2A | final_keyframes | 29 | 3.809245 | 1.067033 | 1.534398 | 0.428138 |
| Rain031 | M3D-2A | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.396572 |
| Rain031 | M3D-Final | online_keyframes | 29 | 3.509810 | 2.638153 | 1.292897 | 0.256886 |
| Rain031 | M3D-Final | final_keyframes | 29 | 3.212411 | 0.490685 | 1.430912 | 0.358312 |
| Rain031 | M3D-Final | final_full | 64 | 3.829662 | 0.505929 | 1.418837 | 0.349838 |
| Rain031 | M3D-MaskFinal | online_keyframes | 29 | 5.060416 | 2.444271 | 1.759291 | 0.564911 |
| Rain031 | M3D-MaskFinal | final_keyframes | 29 | 5.011808 | 0.245796 | 1.902769 | 0.643310 |
| Rain031 | M3D-MaskFinal | final_full | 64 | 6.072979 | 0.266539 | 1.892281 | 0.637783 |
| Rain031 | DA3-2A | online_keyframes | 29 | 5.803269 | 2.547973 | 2.037124 | 0.711539 |
| Rain031 | DA3-2A | final_keyframes | 29 | 6.642861 | 0.438308 | 2.692613 | 0.990512 |
| Rain031 | DA3-2A | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.976294 |
| Rain031 | DA3-MaskFinal | online_keyframes | 29 | 8.297092 | 2.046429 | 4.477111 | 1.498978 |
| Rain031 | DA3-MaskFinal | final_keyframes | 29 | 6.309714 | 0.581457 | 2.476701 | 0.906928 |
| Rain031 | DA3-MaskFinal | final_full | 64 | 7.692449 | 0.603421 | 2.478580 | 0.907686 |
| Snow034 | M3D-2A | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.309409 |
| Snow034 | M3D-2A | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.348291 |
| Snow034 | M3D-2A | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.348504 |
| Snow034 | M3D-Final | online_keyframes | 20 | 2.646915 | 0.035819 | 1.362632 | 0.309418 |
| Snow034 | M3D-Final | final_keyframes | 20 | 2.119445 | 0.012130 | 1.270822 | 0.239664 |
| Snow034 | M3D-Final | final_full | 64 | 2.103366 | 0.011852 | 1.270961 | 0.239773 |
| Snow034 | M3D-MaskFinal | online_keyframes | 20 | 2.648564 | 0.034892 | 1.362942 | 0.309646 |
| Snow034 | M3D-MaskFinal | final_keyframes | 20 | 2.124284 | 0.011786 | 1.271609 | 0.240283 |
| Snow034 | M3D-MaskFinal | final_full | 64 | 2.108200 | 0.011512 | 1.271753 | 0.240396 |
| Snow034 | DA3-2A | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.313655 |
| Snow034 | DA3-2A | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.337616 |
| Snow034 | DA3-2A | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.337827 |
| Snow034 | DA3-MaskFinal | online_keyframes | 20 | 2.680327 | 0.032864 | 1.368906 | 0.314012 |
| Snow034 | DA3-MaskFinal | final_keyframes | 20 | 2.111106 | 0.009081 | 1.269472 | 0.238601 |
| Snow034 | DA3-MaskFinal | final_full | 64 | 2.094815 | 0.009240 | 1.269564 | 0.238674 |


## 资源、掩码和数值遥测

24次的初始化冲突比例严格为0，初始化计数严格为0，新帧保护期冲突像素严格为0，Final实际gamma实参与两轮次数全部通过逐调用检查。M3D Snow冒烟前端最大屏蔽4.1645%，Final最大9.5528%，Final/pre视差比0.988508；预期的<10%仅是该预注册冒烟闸门，未扩展为所有序列通用门限。DA3 Snow的Final最大12.5833%；Night/Rain可更高，均如实保留。

| 序列 | 方法 | 耗时s | 峰值MiB | 前端最大屏蔽% | Final最大屏蔽% | Final/pre视差比 |
|---|---|---|---|---|---|---|
| bonn_crowd | DA3-MaskFinal | 158.31 | 12091 | 0.8338 | 1.3699 | 0.999711 |
| bonn_crowd | M3D-Final | 185.45 | 12873 | 0.0387 | 0.0023 | 0.999687 |
| bonn_crowd | M3D-MaskFinal | 185.53 | 13005 | 0.1860 | 1.1539 | 0.999725 |
| downtown1 | DA3-MaskFinal | 298.02 | 10663 | 10.0199 | 8.5183 | 0.993476 |
| downtown1 | M3D-Final | 381.09 | 11789 | 0.0171 | 0.0011 | 0.996689 |
| downtown1 | M3D-MaskFinal | 381.10 | 11789 | 6.0997 | 7.9622 | 0.997567 |
| downtown3 | DA3-MaskFinal | 299.72 | 10733 | 17.2346 | 13.6611 | 0.978368 |
| downtown3 | M3D-Final | 372.99 | 11711 | 0.0655 | 0.0173 | 0.977383 |
| downtown3 | M3D-MaskFinal | 374.58 | 11595 | 12.2908 | 12.7882 | 0.981128 |
| Day004 | DA3-MaskFinal | 45.75 | 9418 | 18.7413 | 16.2564 | 1.064360 |
| Day004 | M3D-Final | 54.29 | 9692 | 0.0122 | 0.0043 | 1.013921 |
| Day004 | M3D-MaskFinal | 54.13 | 7463 | 17.8038 | 15.1426 | 1.015183 |
| Night010 | DA3-MaskFinal | 41.77 | 10497 | 8.7150 | 30.2669 | 1.168081 |
| Night010 | M3D-Final | 45.70 | 10924 | 0.0000 | 0.0000 | 1.001151 |
| Night010 | M3D-MaskFinal | 47.97 | 10588 | 8.0366 | 29.3373 | 1.100497 |
| Rain031 | DA3-MaskFinal | 35.33 | 9014 | 34.3611 | 42.9630 | 0.916391 |
| Rain031 | M3D-Final | 43.74 | 10520 | 0.0000 | 0.0000 | 1.081521 |
| Rain031 | M3D-MaskFinal | 43.67 | 10496 | 22.7936 | 29.1258 | 1.069254 |
| Snow034 | DA3-MaskFinal | 27.09 | 7666 | 5.9340 | 12.5833 | 0.977550 |
| Snow034 | M3D-Final | 31.19 | 7025 | 0.0000 | 0.0000 | 0.986778 |
| Snow034 | M3D-MaskFinal | 31.19 | 7026 | 4.1645 | 9.5528 | 0.988508 |
| walking_xyz | DA3-MaskFinal | 142.03 | 12072 | 16.9399 | 13.0508 | 0.999989 |
| walking_xyz | M3D-Final | 158.32 | 13266 | 0.0708 | 0.0130 | 0.999916 |
| walking_xyz | M3D-MaskFinal | 158.22 | 13082 | 18.0583 | 14.0840 | 0.999996 |


耗时包含加载、跟踪、遥测、Final BA、保存和Filler，不含传输；采样显存来自每2秒nvidia-smi，可能漏掉瞬时峰值。遥测较重，本轮耗时不能当成原版实时速度。FinalOnly仍可能有非零屏蔽比例，来自物理极值清洗，其conflict始终严格为0。视差比为逐像素final/pre的中位数，不等同于两个中位数之比或轨迹尺度比。

## 结论与后续边界

1. **保留M3D-Final的实现与证据。** 完整SE3在8/8下降，Day/Rain/Snow的Sim3也下降；但Bonn和Downtown3的形状门禁失败，当前仅适合作为进一步检查Final尺度锚定副作用的研究线索。
2. **后初始化掩码不作为默认增强。** 四条真实数据仅有小幅附加改善，VIPER四条完整SE3全部比FinalOnly更差，Rain最明显。本轮结果不支持直接扩大该掩码配置。
3. **DA3-MaskFinal不晋级。** Bonn/Walking/Downtown3/Snow有改善，但Downtown1完整SE3从0.449769升到0.539223 m；Night的Sim3从14.308213升到29.159311 game units，Final/pre=1.168081超出1.15上界。
4. **两项Bug修复验证的是实现正确性。** 初始化与退火实参完全通过，仍不足以保证轨迹质量或尺度观测可靠。
5. FinalOnly相对Stage2A还包含物理清洗，不能严格把所有差值归因于Final锚定；本轮能单独比较的是MaskFinal与FinalOnly的掩码开关。DA3没有FinalOnly臂，不能分离DA3内掩码与锚定的各自贡献。
6. seed43、八条开发序列和复用父基线只支持本Canary范围内的结论。小差值、显存采样和事后SE3/Sim3尺度拟合均有限制；没有进行统计显著性或多种子稳健性验证。
7. 三臂均未通过全部预注册数值门禁，Stage2C未启动。按照最新指令保留远端实例在线。

完整与共同支持原始指标（含RPE）见`scoring/ALL_TRAJECTORY_METRICS.csv`及`COMMON_SUPPORT_METRICS.csv`；240行派生尺度表、144行父基线对照、48行掩码归因分别见`SUPPORT_SUMMARY_METRICS.csv`、`BASELINE_COMPARISONS.csv`、`MASK_ATTRIBUTION.csv`。
