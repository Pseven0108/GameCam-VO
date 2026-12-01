# Stage 2A — 深度先验内部替换实验

已完成8序列 × 2臂共16次有效完整运行。第三臂 `DA3_ConflictGate` 按用户决定暂停，未启动。Native与E1为历史参考，本轮没有重跑，也未进入Stage 2B。

两新臂均保留原生W/U、初始化、Final Global BA与Trajectory Filler。Final BA按原版关闭深度先验。GPU进程使用无GT的RGB_NoPose适配器；全部输出封存并回传逐文件核验后，独立本地CPU进程执行正式GT评分。评分前曾有GT资产结构检查，见下述流程偏差披露。

## 判别结论

**保留M3D_FocalFix作为后续基线修正候选；DA3_Direct只作为有场景优势的候选保留，现有证据不支持统一替换原版。第三臂仍暂停，不启动Stage 2B。**

1. **Downtown收益首先来自先验焦距换算。** 原版完整轨迹SE3 ATE为8.529915/7.250399 m，焦距修复后为0.484803/0.315046 m，降幅94.32%/95.65%。修复臂对应Sim3形状误差0.146704/0.130085 m，与原版0.149557/0.154121 m接近或更低，说明大部分收益来自系统尺度恢复，而非全新的轨迹形状能力。修复臂在线ATE为0.550963/0.311871 m，收益已在前端出现。
2. **DA3并未全面胜过焦距修复。** Downtown1 DA3完整ATE0.449769 m、Sim3 ATE0.066531 m优于修复臂0.484803/0.146704 m；但Downtown3 DA3为0.435902/0.341982 m，差于修复臂0.315046/0.130085 m。两个新臂相比，焦距修复在8条中5条完整SE3 ATE更低，DA3为3条；其中Night/Snow的细小胜出仍不改变两者尺度失效或退化的结论。
3. **室内收益有取舍。** walking原版0.081830 m，焦距修复0.022091 m，DA3为0.026784 m；三者Sim3 ATE均约0.01217 m，主要仍是尺度变化。Bonn原版0.013795 m，修复0.030549 m，DA3为0.032715 m；DA3未达到Stage1所采用的完整ATE<3 cm目标。Bonn两新臂在线分别约2.36/2.56 cm，而终态为3.05/3.27 cm；其终态尺度比在线更偏，表明Final BA/Filler阶段仍值得单独分析，但本轮未验证具体原因。
4. **VIPER不能宣称打通。** Day完整ATE原版4.578774，焦距修复1.679653，DA3为3.584450。Night三者均约34–35，DA3对齐尺度35.97、修复57.05，仍严重失效。Rain原版3.165698，修复4.369376，DA3为8.031592；DA3的Sim3形状误差虽降至0.515295，原始尺度偏差使其SE3变差。Snow原版1.902233，修复2.903173，DA3为2.828451；三者形状误差均约0.023，退化主要表现为尺度。以上VIPER数值仅为游戏坐标单位。
5. **进入下一阶段的判断。** 本轮不支持按原计划把DA3当作已经过关的通用替换。应保留焦距修复证据与DA3在Downtown1的局部优势，同时将Bonn终态尺度偏移、VIPER Night/Rain失效作为下一方案的具体问题；任何追加实验仍需新授权。

## 主要结果：Final full SE3 ATE

真实序列单位为米；VIPER仅为游戏坐标单位。表中没有输出端全局缩放。Sim3仅用于单独分析形状与尺度，不作为度量精度证明。

### 真实序列（m）

| 序列 | Native | M3D_FocalFix | DA3_Direct | E1 |
|---|---|---|---|---|
| downtown1 | 8.529915 | 0.484803 | 0.449769 | 7.621222 |
| downtown3 | 7.250399 | 0.315046 | 0.435902 | 4.736164 |
| bonn_crowd | 0.013795 | 0.030549 | 0.032715 | 0.020099 |
| walking_xyz | 0.081830 | 0.022091 | 0.026784 | 0.276307 |


### VIPER（game units）

| 序列 | Native | M3D_FocalFix | DA3_Direct | E1 |
|---|---|---|---|---|
| train_004_01658-01721 | 4.578774 | 1.679653 | 3.584450 | 11.401650 |
| train_010_00245-00308 | 34.850708 | 34.861374 | 34.443631 | 33.056763 |
| train_031_00042-00105 | 3.165698 | 4.369376 | 8.031592 | 8.501448 |
| train_034_00956-01019 | 1.902233 | 2.903173 | 2.828451 | 2.179714 |


## 在线与终态三种口径

`online_keyframes` 是初始化完成后前端BA首次释放的姿态，后续优化不得覆盖；`final_keyframes` 来自Final BA后的video；`final_full` 来自Filler后的完整轨迹。真实Native没有历史因果输出，在线列为N/A。不同方法的关键帧集合可能不同，另提供所有可用方法共同时间戳交集表。

| 序列 | 方法 | 口径 | 有效GT配对 | SE3 ATE | Sim3 ATE | Sim3尺度 | 路程比 |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D_FocalFix | online_keyframes | 189 | 0.550963 | 0.326808 | 1.040715 | 0.963745 |
| downtown1 | DA3_Direct | online_keyframes | 188 | 0.591797 | 0.304321 | 0.957055 | 1.050183 |
| downtown1 | E1 | online_keyframes | 193 | 8.008514 | 0.398962 | 0.582976 | 1.745961 |
| downtown1 | Native | final_keyframes | 189 | 9.166275 | 0.161056 | 0.551908 | 1.801834 |
| downtown1 | M3D_FocalFix | final_keyframes | 189 | 0.497892 | 0.156462 | 1.043487 | 0.953776 |
| downtown1 | DA3_Direct | final_keyframes | 188 | 0.491837 | 0.069442 | 0.958743 | 1.040798 |
| downtown1 | E1 | final_keyframes | 193 | 8.004546 | 0.270473 | 0.583017 | 1.723391 |
| downtown1 | Native | final_full | 689 | 8.529915 | 0.149557 | 0.553280 | 1.794751 |
| downtown1 | M3D_FocalFix | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.950100 |
| downtown1 | DA3_Direct | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 1.036596 |
| downtown1 | E1 | final_full | 689 | 7.621222 | 0.271047 | 0.580986 | 1.715732 |
| downtown3 | M3D_FocalFix | online_keyframes | 188 | 0.311871 | 0.164513 | 1.034043 | 0.979053 |
| downtown3 | DA3_Direct | online_keyframes | 186 | 0.440116 | 0.353188 | 1.034067 | 0.962644 |
| downtown3 | E1 | online_keyframes | 197 | 4.449312 | 0.479118 | 0.643747 | 1.549785 |
| downtown3 | Native | final_keyframes | 188 | 6.749366 | 0.142291 | 0.543941 | 1.859460 |
| downtown3 | M3D_FocalFix | final_keyframes | 188 | 0.304886 | 0.118512 | 1.036164 | 0.976981 |
| downtown3 | DA3_Direct | final_keyframes | 186 | 0.419590 | 0.325135 | 1.034413 | 0.966478 |
| downtown3 | E1 | final_keyframes | 197 | 4.427019 | 0.502358 | 0.645005 | 1.556571 |
| downtown3 | Native | final_full | 682 | 7.250399 | 0.154121 | 0.543592 | 1.836161 |
| downtown3 | M3D_FocalFix | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.964802 |
| downtown3 | DA3_Direct | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.954159 |
| downtown3 | E1 | final_full | 682 | 4.736164 | 0.544613 | 0.646854 | 1.537753 |
| bonn_crowd | M3D_FocalFix | online_keyframes | 112 | 0.023573 | 0.017265 | 0.873028 | 1.276435 |
| bonn_crowd | DA3_Direct | online_keyframes | 110 | 0.025607 | 0.021882 | 0.890562 | 1.305637 |
| bonn_crowd | E1 | online_keyframes | 110 | 0.049656 | 0.048464 | 0.900638 | 1.379556 |
| bonn_crowd | Native | final_keyframes | 112 | 0.014985 | 0.014687 | 1.027604 | 1.051878 |
| bonn_crowd | M3D_FocalFix | final_keyframes | 112 | 0.036387 | 0.014906 | 0.769316 | 1.408365 |
| bonn_crowd | DA3_Direct | final_keyframes | 110 | 0.035837 | 0.014635 | 0.769889 | 1.454397 |
| bonn_crowd | E1 | final_keyframes | 110 | 0.020789 | 0.015214 | 1.150503 | 0.946186 |
| bonn_crowd | Native | final_full | 928 | 0.013795 | 0.012872 | 1.050623 | 1.602688 |
| bonn_crowd | M3D_FocalFix | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 2.124783 |
| bonn_crowd | DA3_Direct | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 2.230355 |
| bonn_crowd | E1 | final_full | 928 | 0.020099 | 0.014424 | 1.157677 | 1.433084 |
| walking_xyz | M3D_FocalFix | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.980217 |
| walking_xyz | DA3_Direct | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.976048 |
| walking_xyz | E1 | online_keyframes | 100 | 0.259902 | 0.234183 | 2.412626 | 0.217334 |
| walking_xyz | Native | final_keyframes | 100 | 0.083316 | 0.012257 | 1.374042 | 0.746983 |
| walking_xyz | M3D_FocalFix | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.959122 |
| walking_xyz | DA3_Direct | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.941085 |
| walking_xyz | E1 | final_keyframes | 100 | 0.278654 | 0.012086 | 12.348981 | 0.083002 |
| walking_xyz | Native | final_full | 858 | 0.081830 | 0.012167 | 1.368725 | 1.086291 |
| walking_xyz | M3D_FocalFix | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 1.393931 |
| walking_xyz | DA3_Direct | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 1.366862 |
| walking_xyz | E1 | final_full | 858 | 0.276307 | 0.012131 | 12.339834 | 0.119716 |
| train_004_01658-01721 | Native | online_keyframes | 52 | 5.859946 | 1.810940 | 0.822811 | 1.238111 |
| train_004_01658-01721 | M3D_FocalFix | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.954842 |
| train_004_01658-01721 | DA3_Direct | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.885589 |
| train_004_01658-01721 | E1 | online_keyframes | 52 | 12.521958 | 3.239946 | 1.886479 | 0.578311 |
| train_004_01658-01721 | Native | final_keyframes | 52 | 4.763467 | 1.073545 | 0.848147 | 1.170358 |
| train_004_01658-01721 | M3D_FocalFix | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.923680 |
| train_004_01658-01721 | DA3_Direct | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.838605 |
| train_004_01658-01721 | E1 | final_keyframes | 52 | 12.164610 | 1.932413 | 1.866475 | 0.528061 |
| train_004_01658-01721 | Native | final_full | 64 | 4.578774 | 1.110578 | 0.844655 | 1.170362 |
| train_004_01658-01721 | M3D_FocalFix | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.923683 |
| train_004_01658-01721 | DA3_Direct | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.838608 |
| train_004_01658-01721 | E1 | final_full | 64 | 11.401650 | 1.917266 | 1.873787 | 0.528045 |
| train_010_00245-00308 | Native | online_keyframes | 28 | 25.757932 | 21.095972 | 8.732349 | 0.117461 |
| train_010_00245-00308 | M3D_FocalFix | online_keyframes | 28 | 25.844016 | 20.824746 | 19.167414 | 0.057714 |
| train_010_00245-00308 | DA3_Direct | online_keyframes | 28 | 25.666948 | 20.905969 | 13.932040 | 0.076260 |
| train_010_00245-00308 | E1 | online_keyframes | 23 | 24.459979 | 12.991385 | 6.312541 | 0.160898 |
| train_010_00245-00308 | Native | final_keyframes | 28 | 26.273446 | 19.461640 | 20.182362 | 0.088393 |
| train_010_00245-00308 | M3D_FocalFix | final_keyframes | 28 | 25.892059 | 14.474779 | 39.882124 | 0.026372 |
| train_010_00245-00308 | DA3_Direct | final_keyframes | 28 | 25.755701 | 11.006535 | 36.413727 | 0.027196 |
| train_010_00245-00308 | E1 | final_keyframes | 23 | 25.433280 | 10.153092 | 9.946339 | 0.096969 |
| train_010_00245-00308 | Native | final_full | 64 | 34.850708 | 30.957531 | 19.314784 | 0.154713 |
| train_010_00245-00308 | M3D_FocalFix | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 0.039782 |
| train_010_00245-00308 | DA3_Direct | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 0.105038 |
| train_010_00245-00308 | E1 | final_full | 64 | 33.056763 | 17.647935 | 11.856310 | 0.130844 |
| train_031_00042-00105 | Native | online_keyframes | 35 | 3.582709 | 3.533187 | 1.056993 | 0.770711 |
| train_031_00042-00105 | M3D_FocalFix | online_keyframes | 36 | 3.225671 | 2.556349 | 1.216783 | 0.615498 |
| train_031_00042-00105 | DA3_Direct | online_keyframes | 33 | 6.169802 | 2.452679 | 2.017570 | 0.406813 |
| train_031_00042-00105 | E1 | online_keyframes | 34 | 7.210989 | 2.495794 | 2.535878 | 0.385078 |
| train_031_00042-00105 | Native | final_keyframes | 35 | 2.939018 | 1.708997 | 1.264363 | 0.760561 |
| train_031_00042-00105 | M3D_FocalFix | final_keyframes | 36 | 3.875871 | 1.126428 | 1.489949 | 0.660494 |
| train_031_00042-00105 | DA3_Direct | final_keyframes | 33 | 7.181517 | 0.488879 | 2.660643 | 0.375169 |
| train_031_00042-00105 | E1 | final_keyframes | 34 | 7.600644 | 1.577949 | 2.905814 | 0.342275 |
| train_031_00042-00105 | Native | final_full | 64 | 3.165698 | 1.817409 | 1.255412 | 0.773206 |
| train_031_00042-00105 | M3D_FocalFix | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.663074 |
| train_031_00042-00105 | DA3_Direct | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.376165 |
| train_031_00042-00105 | E1 | final_full | 64 | 8.501448 | 1.569084 | 2.891193 | 0.353009 |
| train_034_00956-01019 | Native | online_keyframes | 20 | 1.844423 | 0.102427 | 1.227267 | 0.817764 |
| train_034_00956-01019 | M3D_FocalFix | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.735227 |
| train_034_00956-01019 | DA3_Direct | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.732224 |
| train_034_00956-01019 | E1 | online_keyframes | 20 | 2.085825 | 0.104969 | 1.264985 | 0.786816 |
| train_034_00956-01019 | Native | final_keyframes | 20 | 1.915903 | 0.022143 | 1.238594 | 0.807143 |
| train_034_00956-01019 | M3D_FocalFix | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.705709 |
| train_034_00956-01019 | DA3_Direct | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.713340 |
| train_034_00956-01019 | E1 | final_keyframes | 20 | 2.195865 | 0.023146 | 1.283341 | 0.779213 |
| train_034_00956-01019 | Native | final_full | 64 | 1.902233 | 0.022855 | 1.238845 | 0.806569 |
| train_034_00956-01019 | M3D_FocalFix | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.705243 |
| train_034_00956-01019 | DA3_Direct | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.712837 |
| train_034_00956-01019 | E1 | final_full | 64 | 2.179714 | 0.023088 | 1.283571 | 0.778781 |


完整指标见 `scoring/ALL_TRAJECTORY_METRICS.csv`；共同时间戳指标见 `scoring/COMMON_SUPPORT_METRICS.csv`。RPE@1/15主口径指原始输入RGB帧索引严格间隔1/15，使用原始运动，不拟合每段尺度。关键帧稀疏时可用配对数会减少；配对数为零时为N/A。真实域另保留associated_gt间隔的历史兼容字段。Downtown相机GT局部方向基准仍有历史限制，因此不靠raw RPE单项下定论。

## 资源与执行

| 序列 | 方法 | 最终KF | 首发KF | 总耗时(s) | 全流程FPS | GPU峰值MiB |
|---|---|---|---|---|---|---|
| downtown1 | M3D_FocalFix | 391 | 391 | 375.45 | 3.80 | 11514 |
| downtown1 | DA3_Direct | 389 | 389 | 293.80 | 4.86 | 10601 |
| downtown3 | M3D_FocalFix | 369 | 369 | 364.74 | 3.94 | 11457 |
| downtown3 | DA3_Direct | 383 | 383 | 291.57 | 4.93 | 10625 |
| bonn_crowd | M3D_FocalFix | 112 | 112 | 181.84 | 5.10 | 13339 |
| bonn_crowd | DA3_Direct | 110 | 110 | 154.43 | 6.01 | 12095 |
| walking_xyz | M3D_FocalFix | 100 | 100 | 160.16 | 5.36 | 12824 |
| walking_xyz | DA3_Direct | 100 | 100 | 139.38 | 6.16 | 13340 |
| train_004_01658-01721 | M3D_FocalFix | 52 | 52 | 58.26 | 1.10 | 8776 |
| train_004_01658-01721 | DA3_Direct | 52 | 52 | 45.94 | 1.39 | 9122 |
| train_010_00245-00308 | M3D_FocalFix | 28 | 28 | 45.72 | 1.40 | 9820 |
| train_010_00245-00308 | DA3_Direct | 28 | 28 | 39.59 | 1.62 | 9784 |
| train_031_00042-00105 | M3D_FocalFix | 36 | 36 | 43.71 | 1.46 | 10450 |
| train_031_00042-00105 | DA3_Direct | 33 | 33 | 37.52 | 1.71 | 9012 |
| train_034_00956-01019 | M3D_FocalFix | 20 | 20 | 31.22 | 2.05 | 7017 |
| train_034_00956-01019 | DA3_Direct | 20 | 20 | 27.03 | 2.37 | 6832 |


耗时包含模型加载、跟踪、遥测、Final BA、压缩保存和Filler，未含上传下载；显存峰值为每2秒nvidia-smi采样，不是单模型张量分配峰值。

## 工程核验与边界

- 冻结Wild环境：PyTorch 2.1.0+cu118；复用原版BA与lietorch二进制，未重新编译或改全局环境。
- Metric3D只将canonical到real换算改为 `K_out.fx × min(616/H_out,1064/W_out) / 1000`，保留原版图像变换、bicubic与[0,300]截断。零深度沿用原版缺失观测处理。
- DA3使用官方BF16、process_res=504、upper_bound_resize、processed平均焦距/300，按每条序列真实H/W恢复float32正有限深度。
- CUDA源码核实gamma_depth是深度先验残差权重，gamma_prior是U正则；本轮两者始终为原值。
- Day与Snow的历史Stage1缓存fy比原生BaseDataset大一个float32 ULP；首次SLAM推理前已改为原生精确值，原清单与更正记录保留。
- Day首条运行前有3次工程失败/拦截，未参与评分；原因与修复保留在ENGINEERING_NOTES.json及engineering_evidence。所有成功运行的具体代码哈希与资源采样都随attempt.json封存。
- **GT读取流程偏差：** 在16次预测全部封存前，独立本地诊断打开四个既有VIPER offline_gt.npz，解压数组以查看字段名、形状和dtype；未打印/解释GT数值，未评分、改参、筛选运行或反馈跟踪/BA。因此GPU因果实验未受GT影响，但“封存前完全未读GT数组”的严格声明不成立。正式CPU评分仍在完整封存核验后才执行。详见GT_ACCESS_DEVIATION.json。
- 第三臂历史固定公式错误压低Snow而未充分抑制Night，故按用户决定暂停；这不是门控因果实验结果。
- 本轮是seed43的8序列开发性对照，不提供多种子统计稳健性结论；未做训练或Stage 2B扩跑。
