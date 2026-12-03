# Stage 2C Standard Robustness Evaluation


实验结论：**未通过预注册稳健门禁**。96/96 条运行完成（80 次新 GPU 运行、16 条 seed43 冻结结果复用），48 对同序列同种子比较。


实景 SE3 三种子均值改善或持平 **9/12**；Walking Halfsphere、Downtown2、Downtown7 出现超过 5% 的配对退化，候选不宜作为统一默认替换。Sim3 形状门禁全部通过，但不等同于每条序列的形状误差均下降。


唯一父基线 `M3D_FocalFix`，候选 `R2v4_M3D_SafeP1_Free12Gauge`。本轮只验证冻结的 Final Global BA 模块；在线跟踪和原生 U/W 沿用父基线。未启动后续研究阶段。


## 实景完整轨迹结果（m）


均值 ± 样本标准差，n=3，seeds=43/44/45。主表为 `PAIRWISE_INTERSECTION`；最终完整轨迹预测覆盖率均为 100%，两支持的最终完整轨迹指标一致。

| 序列 | Parent SE3 | Candidate SE3 | SE3变化 | Sim3均值比 C/P | 最坏单次 SE3比 |
| --- | --- | --- | --- | --- | --- |
| downtown1 | 0.484303 ± 0.000656 | 0.419109 ± 0.000858 | -13.46% | 0.7536 | 0.8657 |
| downtown3 | 0.319506 ± 0.004056 | 0.273771 ± 0.004125 | -14.31% | 1.0160 | 0.8767 |
| bonn_crowd | 0.031591 ± 0.001856 | 0.015647 ± 0.000262 | -50.47% | 1.0032 | 0.5157 |
| walking_xyz | 0.021352 ± 0.003056 | 0.015566 ± 0.000091 | -27.10% | 0.9977 | 0.8593 |
| bonn_balloon | 0.027730 ± 0.000546 | 0.027534 ± 0.000082 | -0.71% | 0.9845 | 1.0095 |
| sitting_static | 0.012939 ± 0.000211 | 0.004876 ± 0.000002 | -62.31% | 0.9980 | 0.3831 |
| walking_halfsphere | 0.019800 ± 0.000346 | 0.027015 ± 0.000165 | +36.44% | 0.9889 | 1.3790 |
| downtown2 | 0.596834 ± 0.001493 | 0.712070 ± 0.002738 | +19.31% | 0.8037 | 1.2017 |
| downtown4 | 0.319392 ± 0.001793 | 0.248478 ± 0.001894 | -22.20% | 0.7840 | 0.7846 |
| downtown5 | 0.750636 ± 0.001082 | 0.649505 ± 0.001831 | -13.47% | 0.9205 | 0.8679 |
| downtown6 | 1.194093 ± 0.010546 | 0.734443 ± 0.002199 | -38.49% | 0.7187 | 0.6218 |
| downtown7 | 0.723236 ± 0.010846 | 0.817957 ± 0.004776 | +13.10% | 0.3171 | 1.1574 |


负百分比表示误差下降。三条主要退化均来自候选规则选择以外的新实景序列；各自三个种子均超过配对 Parent 的 5% 退化线。样本外以本轮候选规则选择所用序列为界。


## VIPER 完整轨迹结果（game units）

| 序列 | Parent SE3均值 | Candidate SE3均值 ± std | SE3变化 | Sim3均值比 C/P |
| --- | --- | --- | --- | --- |
| train_004_01658-01721 | 1.679808 | 0.471076 ± 0.108779 | -71.96% | 0.5634 |
| train_010_00245-00308 | 34.862158 | 34.192711 ± 0.443829 | -1.92% | 1.1714 |
| train_031_00042-00105 | 4.370240 | 2.072085 ± 0.369998 | -52.59% | 0.9317 |
| train_034_00956-01019 | 2.520416 | 1.777560 ± 0.301905 | -29.47% | 0.9928 |


Night010 的内部锚定不代表夜景几何问题解决。必须同时查看 SE3、Sim3、对齐尺度及原始路程比：

| 方法 | 种子 | SE3 | Sim3 | 对齐尺度 GT/预测 | raw path ratio |
| --- | --- | --- | --- | --- | --- |
| M3D_FocalFix | 43 | 34.861374 | 20.920543 | 57.045646 | 0.039782 |
| R2v4_M3D_SafeP1_Free12Gauge | 43 | 34.605978 | 28.587256 | 18.116562 | 0.190435 |
| M3D_FocalFix | 44 | 35.028484 | 21.371371 | 95.899420 | 0.037860 |
| R2v4_M3D_SafeP1_Free12Gauge | 44 | 34.248549 | 21.623061 | 21.542233 | 0.279146 |
| M3D_FocalFix | 45 | 34.696617 | 14.225643 | 52.257056 | 0.051627 |
| R2v4_M3D_SafeP1_Free12Gauge | 45 | 33.723605 | 15.993372 | 18.112766 | 0.255044 |


## 预注册门禁

| 门禁 | 通过/总数 | 判定 | 阈值 |
| --- | --- | --- | --- |
| Real_complete_finite_100pct_prediction_coverage | 72/72 | PASS | 72/72 complete, finite and every frozen RGB index predicted |
| Real_hardware_and_native_call_audit | 72/72 | PASS | frozen binaries, seeds/configs, 19 native Final calls, restoration; approved historical reuse |
| Real_SE3_three_seed_mean_nonregression | 9/12 | FAIL | 12/12 candidate mean <= same-seed parent mean |
| Real_SE3_single_pair_max_5pct_regression | 27/36 | FAIL | 36/36 candidate <= 1.05 parent |
| Canary_real_SE3_mean_absolute_caps | 4/4 | PASS | {"bonn_crowd": 0.024, "walking_xyz": 0.024, "downtown1": 0.45, "downtown3": 0.32} |
| Canary_real_SE3_worst_seed_absolute_caps | 4/4 | PASS | {"bonn_crowd": 0.024, "walking_xyz": 0.024, "downtown1": 0.45, "downtown3": 0.32} |
| Real_Sim3_three_seed_mean_max_5pct_regression | 12/12 | PASS | 12/12 candidate mean <= 1.05 parent mean |
| Real_Sim3_single_pair_max_10pct_regression | 36/36 | PASS | 36/36 candidate <= 1.10 parent |
| VIPER_Night_Snow_internal_final_pre_anchor | 6/6 | PASS | 6/6 within [0.85,1.15] |
| VIPER_Day_Rain_Snow_SE3_mean_max_5pct_regression | 3/3 | PASS | 3/3 mean <=1.05 parent |
| VIPER_Day_Rain_Snow_SE3_pair_max_5pct_regression | 9/9 | PASS | 9/9 pairs <=1.05 parent |


失败条目见 `scoring/REAL_SE3_FAILED_PAIRS.csv` 和 `scoring/STAGE2C_GATE_ASSESSMENT.json`。所有阈值沿用封存的预注册；本轮没有为获得通过而增加实验臂、调整模块或放宽阈值。


## A / B / C 分层汇报

| 层级 | 域/单位 | 序列/配对数 | SE3均值胜出序列 | 单次胜出 | 单次退化>5% |
| --- | --- | --- | --- | --- | --- |
| A_Canary | real/m | 4/12 | 4 | 12 | 0 |
| A_Canary | viper/game_units | 4/12 | 4 | 12 | 0 |
| B_OOD_Real | real/m | 8/24 | 5 | 14 | 9 |
| C_All | real/m | 12/36 | 9 | 26 | 9 |
| C_All | viper/game_units | 4/12 | 4 | 12 | 0 |


实景 m 与 VIPER game units 分表统计，不计算跨单位误差均值。完整三种子 mean/std/median/min/max/worst 及配对变化见 CSV。


## 图表


![Real robustness](figures/real_paired_robustness.png)

![VIPER robustness](figures/viper_paired_robustness.png)

![Internal anchor](figures/viper_internal_anchor.png)


## 评分支持与审计


全部 96 条预测在读取 GT 前完成 SHA256 封存。复核 2,605 个文件全部匹配；封存后才读取 GT 和适配评分入口。576 行指标覆盖三阶段 × 两支持 × 96 条运行。48 条历史阶段指标重算最大差异为 0。


评分直接导入历史 `metric`、`raw_rpe`、SE3/Sim3 对齐和 VIPER 评价函数；核心指标数学实现未改。原版 raw RPE lag=1/15（按输入 RGB 与关联 GT）及 VIPER 的对齐后 RPE 保留，并补齐实景对齐后 RPE。Downtown 原有的相机/GT 局部基底 caveat 继续保留。


新增 Downtown 的 GT 日志时间范围可能超出冻结 RGB 视频。先按该视频实际时间域截取 GT，再以相同 0.1s 严格一对一匹配；不插值、不拟合时钟偏移。规则在首个新增 Downtown 数值评分前锁定，两方法、所有种子共享同一 GT 支持。输出全帧覆盖与 GT 采样支持是不同统计量，GT 支持详情见 `scoring/SCORING_COMPLETE.json` 和 `scoring/GT_TIME_SUPPORT_ADMISSION.json`。


111 个上游冻结文件与两枚 CUDA 扩展前后哈希一致。80 次新运行均通过原生入口身份、Final-only C-call 实参、seed、buffer、恢复及成对配置审计。16 条历史复用按明确复用协议验证；历史 Parent 保留原来的只读追踪格式。没有重编译 CUDA/C++、在线 ConflictMask、ScaleTether 或 U/W 算法变更。


## 结论与边界


保留本候选为研究分支及完整证据，父基线继续作为默认对照。几何形状与度量尺度的收益出现分离：三个新增实景序列的 SE3 退化足以否决通用替换。此比较评估整个冻结模块，不能单独归因于某一个过滤、锚定或尺度恢复组件。Night010 的几何能力仍未解决。


远端保持 SSH 在线。正式 GPU 运行结束时的硬件审计通过；交付检查时容器未暴露 GPU，`nvidia-smi` 为 0 字节。未执行关机、重启或实例分配更改，详见 `POWER_POLICY_FINAL_CHECK.json`。


评审轻量包提供报告、表格、图、遥测、门禁、代码审计与轻量预测轨迹；大型原始 `.npz` 留在本地原始实验目录。


原始证据目录：`D:/aaa/GameCam-VO/operations/STAGE2C_STANDARD_ROBUSTNESS_20261202/`。
