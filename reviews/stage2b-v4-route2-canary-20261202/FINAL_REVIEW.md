# Stage 2B-v4 Focused Route-2：16次完整轨迹实验

**结论：SafeP1+Free12Gauge通过全部14/14数值门禁；WarmP1+DualFreeGauge通过12/14。两臂最终完整SE3 ATE均在8/8序列下降。**

**SafeP1具备进入Stage 2C的预注册数值资格；本轮先完整封存、出包并汇报，Stage2C_started=false。** WarmP1未通过Bonn和Downtown3的Sim3退化门禁。

SafeP1在5/8条最终完整SE3优于WarmP1。夜景仍是实质限制：SafeP1的Night010 SE3为34.605978 game units，Sim3相对父基线反而上升36.65%，对齐尺度仍为18.116562。14项门禁检查的是实景精度与夜景/雪景锚定稳定性，并未给Night的GT形状误差设上限；通过门禁不能解释为夜景跟踪已经可靠。

唯一科学父基线是Stage 2A M3D_FocalFix。DA3_Direct只作为复用参考，没有DA3新运行。8条冻结序列×2臂、seed43，共16次新运行；复用16条M3D/DA3参考，共32条运行、每条三种输出。没有训练、父基线重跑、多种子扩跑或Stage2C执行。

**电源策略：始终KEEP_REMOTE_ONLINE，未关机、销毁、重启或重新分配实例。** 最终检查见POWER_POLICY_FINAL_CHECK.json。

## 精确实现与冻结纪律

- 唯一算法替换是SLAM.backend。未替换DepthVideo.ba或droid_backends.ba，包括只读日志层也不包装这两个入口；启动前和运行结束均验证原函数对象身份。
- Final BA内临时使用sys.setprofile记录实际C调用；冻结DepthVideo.ba的AST将CUDA参数20直接绑定到cfg.gamma_depth，并由metric_depth_reg选择zeros/mono_disps。CPU真实实参绑定检查与远端真实pybind参数拒绝探针共同验证该记录方式。finally恢复原profiler，在线和Filler期间不安装此观察器。
- 沿用父协议的只读RGB/K、首次释放与无损存储采集。首次释放依据冻结Frontend.__call__的精确更新条件self.is_initialized and self.t1 < counter，而非BA拦截计数。
- 共享CleanStatic只在pre-Final快照计算一次：mono范围[0.020,5]、原生U权重>=0.5、有限几何>0.020、abs(log(m/d_pre))<=1.25；nonsky计数>=64时静态比例>=0.45。少于3帧通过只关闭帧门控；全序列不足64像素时回退到nonsky静态候选。
- SafeP1：隔离克隆先验，7次锚定BA、gamma=min(base,0.005)；随后metric=False、gamma=0，12次Free BA。WarmP1：4次相同锚定BA；随后metric=False、gamma=0，分别重构图执行7次和12次Free BA。
- Bonn/Walking原始base gamma为0.001，故Pass1保持0.001；两条Downtown及VIPER为0.01，故Pass1使用0.005。两臂均以d_p1为锚，单一尺度median(d_final/d_p1)夹紧至[0.05,20]，同步变换低/高分辨率视差及w2c平移并set_dirty。
- finally完整恢复原始mono_disps storage/values、cfg gamma、metric标志、profiler及临时上下文；Gauge在backend返回、视频保存与Filler之前完成。没有在线清洗、初始化改写、ConflictMask、ScaleTether、MicroTail、额外clamp或U/W修改。
- 本地CPU16组、远端CPU17组全部通过，均不初始化CUDA、不读取GT。远端额外一组为真实Linux pybind零参数拒绝探针，不执行内核。GPU前PRE_GPU_CODE_SEAL封存代码；16次实际C调用审计全部通过。
- 使用已部署RTX3090 24GB、torch2.1.0+cu118及GAMECAM_SINGLE_PROCESS_TRACKING=1。111个冻结文件及两枚CUDA扩展前后哈希一致；零CUDA/C++修改和重编译。

## 封存与评分顺序

- 16/16成功并回传后，PRE_GT_SEAL覆盖428文件，SHA256：`2f7432596d1d4b341a74559ea9fec14645a0b3f2a05b36a3815917031be7effa`。随后逐文件复核、GPU前代码核验、80个父基线引用文件核验全部通过。
- 首次v4评分源码适配时间unix=1796207742.7214363，晚于输出封存时间unix=1796207660.7742674。封存前未读GT、未读取或拟合已评分轨迹，也未改变或新增评分逻辑。
- 独立评分只适配两臂名称、428文件封存状态及模块标签。度量函数和嵌套score函数AST完全相同；14项门禁循环AST与v3完全相同，没有事后新增或放宽门禁。
- 48条复用参考输出的SE3/Sim3/尺度/路程比精确复现v3原值，最大差0.0。全指标与RPE均保留：96行完整支持、96行共同支持、192行尺度补充、96行唯一父基线对照、48行两策略对照。

## 方法与最终完整轨迹

| 表内名称 | 实际名称 |
|---|---|
| M3D-2A | M3D_FocalFix |
| SafeP1+Free12 | R2v4_M3D_SafeP1_Free12Gauge |
| WarmP1+DualFree | R2v4_M3D_WarmP1_DualFreeGauge |
| DA3-ref | DA3_Direct |


ATE越低越好。真实序列单位m，VIPER为game units，不能与真实米制数据混合平均。SE3消除整体刚体坐标系差异；Sim3另拟合一个全局尺度，其ATE反映去除整体尺度后的轨迹形状残差，并非深度图误差。

全部final_full均覆盖100%输入帧；完整与四方法交集最终完整指标相同：True。Downtown1的GT关联支持为689/1427，Downtown3为682/1438，这是GT时间戳匹配限制，不是预测缺帧。在线与终态关键帧集合可不同，另列完整与交集两套表。

### OWN_OUTPUT_SUPPORT — 真实序列（m）

| 序列 | M3D-2A | SafeP1+Free12 | WarmP1+DualFree | DA3-ref |
|---|---|---|---|---|
| downtown1 | 0.484803 | 0.419708 | 0.422323 | 0.449769 |
| downtown3 | 0.315046 | 0.276188 | 0.267178 | 0.435902 |
| bonn_crowd | 0.030549 | 0.015355 | 0.016018 | 0.032715 |
| walking_xyz | 0.022091 | 0.015607 | 0.014754 | 0.026784 |


### OWN_OUTPUT_SUPPORT — VIPER（game units）

| 序列 | M3D-2A | SafeP1+Free12 | WarmP1+DualFree | DA3-ref |
|---|---|---|---|---|
| Day004 | 1.679653 | 0.500168 | 0.846688 | 3.584450 |
| Night010 | 34.861374 | 34.605978 | 33.167282 | 34.443631 |
| Rain031 | 4.369376 | 2.409581 | 2.639284 | 8.031592 |
| Snow034 | 2.903173 | 2.119490 | 2.464320 | 2.828451 |


### INTERSECTION_OF_ALL_FOUR_METHODS — 真实序列（m）

| 序列 | M3D-2A | SafeP1+Free12 | WarmP1+DualFree | DA3-ref |
|---|---|---|---|---|
| downtown1 | 0.484803 | 0.419708 | 0.422323 | 0.449769 |
| downtown3 | 0.315046 | 0.276188 | 0.267178 | 0.435902 |
| bonn_crowd | 0.030549 | 0.015355 | 0.016018 | 0.032715 |
| walking_xyz | 0.022091 | 0.015607 | 0.014754 | 0.026784 |


### INTERSECTION_OF_ALL_FOUR_METHODS — VIPER（game units）

| 序列 | M3D-2A | SafeP1+Free12 | WarmP1+DualFree | DA3-ref |
|---|---|---|---|---|
| Day004 | 1.679653 | 0.500168 | 0.846688 | 3.584450 |
| Night010 | 34.861374 | 34.605978 | 33.167282 | 34.443631 |
| Rain031 | 4.369376 | 2.409581 | 2.639284 | 8.031592 |
| Snow034 | 2.903173 | 2.119490 | 2.464320 | 2.828451 |


## 唯一父基线对照

百分比为新值/父基线−1，负数表示ATE下降；abs(log尺度)差为新值减父基线，负数表示对齐尺度更接近1。

| 序列 | 方法 | SE3变化% | Sim3变化% | 对齐尺度 | abs(log尺度)差 |
|---|---|---|---|---|---|
| downtown1 | SafeP1+Free12 | -13.43 | -24.36 | 1.039845 | -0.005659 |
| downtown3 | SafeP1+Free12 | -12.33 | +1.68 | 1.028893 | -0.005315 |
| bonn_crowd | SafeP1+Free12 | -49.73 | +0.60 | 0.925712 | -0.161096 |
| walking_xyz | SafeP1+Free12 | -29.35 | +0.02 | 1.033635 | -0.030272 |
| Day004 | SafeP1+Free12 | -70.22 | -42.02 | 1.015272 | -0.052082 |
| Night010 | SafeP1+Free12 | -0.73 | +36.65 | 18.116562 | -1.147025 |
| Rain031 | SafeP1+Free12 | -44.85 | -10.57 | 1.200999 | -0.213418 |
| Snow034 | SafeP1+Free12 | -26.99 | -9.66 | 1.273596 | -0.106660 |
| downtown1 | WarmP1+DualFree | -12.89 | -23.26 | 1.040077 | -0.005435 |
| downtown3 | WarmP1+DualFree | -15.19 | +8.36 | 1.026998 | -0.007159 |
| bonn_crowd | WarmP1+DualFree | -47.57 | +7.05 | 0.926336 | -0.161770 |
| walking_xyz | WarmP1+DualFree | -33.21 | +0.32 | 1.028392 | -0.035358 |
| Day004 | WarmP1+DualFree | -49.59 | +3.38 | 1.024796 | -0.042745 |
| Night010 | WarmP1+DualFree | -4.86 | -16.41 | 12.568875 | -1.512628 |
| Rain031 | WarmP1+DualFree | -39.60 | -41.81 | 1.246510 | -0.176224 |
| Snow034 | WarmP1+DualFree | -15.12 | +5.14 | 1.332928 | -0.061126 |


### SafeP1+Free12

完整SE3下降8/8；数值门禁14/14，**PASS**。

| 序列 | 门禁 | 实测 | 阈值 | 通过 |
|---|---|---|---|---|
| bonn_crowd | SE3_ABSOLUTE_MAX | 0.015355 | 0.024 | True |
| bonn_crowd | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.502655 | 1.05 | True |
| bonn_crowd | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.006014 | 1.05 | True |
| walking_xyz | SE3_ABSOLUTE_MAX | 0.015607 | 0.024 | True |
| walking_xyz | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.706494 | 1.05 | True |
| walking_xyz | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.000212 | 1.05 | True |
| downtown1 | SE3_ABSOLUTE_MAX | 0.419708 | 0.45 | True |
| downtown1 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.865729 | 1.05 | True |
| downtown1 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 0.756445 | 1.05 | True |
| downtown3 | SE3_ABSOLUTE_MAX | 0.276188 | 0.32 | True |
| downtown3 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.876659 | 1.05 | True |
| downtown3 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.016794 | 1.05 | True |
| Snow034 | FINAL_OVER_PRE_DISPARITY_RANGE | 0.939751 | [0.85, 1.15] | True |
| Night010 | FINAL_OVER_PRE_DISPARITY_RANGE | 0.991330 | [0.85, 1.15] | True |


### WarmP1+DualFree

完整SE3下降8/8；数值门禁12/14，**FAIL**。

| 序列 | 门禁 | 实测 | 阈值 | 通过 |
|---|---|---|---|---|
| bonn_crowd | SE3_ABSOLUTE_MAX | 0.016018 | 0.024 | True |
| bonn_crowd | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.524334 | 1.05 | True |
| bonn_crowd | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.070462 | 1.05 | False |
| walking_xyz | SE3_ABSOLUTE_MAX | 0.014754 | 0.024 | True |
| walking_xyz | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.667883 | 1.05 | True |
| walking_xyz | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.003164 | 1.05 | True |
| downtown1 | SE3_ABSOLUTE_MAX | 0.422323 | 0.45 | True |
| downtown1 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.871123 | 1.05 | True |
| downtown1 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 0.767447 | 1.05 | True |
| downtown3 | SE3_ABSOLUTE_MAX | 0.267178 | 0.32 | True |
| downtown3 | se3_ate_rmse_MAX_REGRESSION_RATIO | 0.848061 | 1.05 | True |
| downtown3 | sim3_ate_rmse_MAX_REGRESSION_RATIO | 1.083642 | 1.05 | False |
| Snow034 | FINAL_OVER_PRE_DISPARITY_RANGE | 0.984020 | [0.85, 1.15] | True |
| Night010 | FINAL_OVER_PRE_DISPARITY_RANGE | 1.065598 | [0.85, 1.15] | True |


## Final Sim3与尺度

| 序列 | 方法 | SE3 | Sim3 | 对齐尺度 |
|---|---|---|---|---|
| downtown1 | M3D-2A | 0.484803 | 0.146704 | 1.045745 |
| downtown1 | SafeP1+Free12 | 0.419708 | 0.110974 | 1.039845 |
| downtown1 | WarmP1+DualFree | 0.422323 | 0.112588 | 1.040077 |
| downtown1 | DA3-ref | 0.449769 | 0.066531 | 0.959593 |
| downtown3 | M3D-2A | 0.315046 | 0.130085 | 1.034376 |
| downtown3 | SafeP1+Free12 | 0.276188 | 0.132270 | 1.028893 |
| downtown3 | WarmP1+DualFree | 0.267178 | 0.140966 | 1.026998 |
| downtown3 | DA3-ref | 0.435902 | 0.341982 | 1.032340 |
| bonn_crowd | M3D-2A | 0.030549 | 0.012865 | 0.787975 |
| bonn_crowd | SafeP1+Free12 | 0.015355 | 0.012943 | 0.925712 |
| bonn_crowd | WarmP1+DualFree | 0.016018 | 0.013772 | 0.926336 |
| bonn_crowd | DA3-ref | 0.032715 | 0.013759 | 0.776057 |
| walking_xyz | M3D-2A | 0.022091 | 0.012165 | 1.065404 |
| walking_xyz | SafeP1+Free12 | 0.015607 | 0.012167 | 1.033635 |
| walking_xyz | WarmP1+DualFree | 0.014754 | 0.012203 | 1.028392 |
| walking_xyz | DA3-ref | 0.026784 | 0.012165 | 1.086295 |
| Day004 | M3D-2A | 1.679653 | 0.592225 | 1.069551 |
| Day004 | SafeP1+Free12 | 0.500168 | 0.343394 | 1.015272 |
| Day004 | WarmP1+DualFree | 0.846688 | 0.612258 | 1.024796 |
| Day004 | DA3-ref | 3.584450 | 0.832166 | 1.168615 |
| Night010 | M3D-2A | 34.861374 | 20.920543 | 57.045646 |
| Night010 | SafeP1+Free12 | 34.605978 | 28.587256 | 18.116562 |
| Night010 | WarmP1+DualFree | 33.167282 | 17.487301 | 12.568875 |
| Night010 | DA3-ref | 34.443631 | 14.308213 | 35.966844 |
| Rain031 | M3D-2A | 4.369376 | 1.225364 | 1.486719 |
| Rain031 | SafeP1+Free12 | 2.409581 | 1.095784 | 1.200999 |
| Rain031 | WarmP1+DualFree | 2.639284 | 0.712995 | 1.246510 |
| Rain031 | DA3-ref | 8.031592 | 0.515295 | 2.654601 |
| Snow034 | M3D-2A | 2.903173 | 0.023020 | 1.416946 |
| Snow034 | SafeP1+Free12 | 2.119490 | 0.020797 | 1.273596 |
| Snow034 | WarmP1+DualFree | 2.464320 | 0.024204 | 1.332928 |
| Snow034 | DA3-ref | 2.828451 | 0.024729 | 1.401898 |


## 两种Final策略对照

下表WarmP1减SafeP1。两者共享1.25阈值和0.005上限；同时改变锚定步数及后续Free BA构图/迭代预算，属于两个策略的联合对照，不能把差异单独归因于某一个因素。单次GPU数值波动仍需后续重复验证。

| 序列 | SE3绝对差 | SE3变化% | Sim3变化% |
|---|---|---|---|
| downtown1 | +0.002615 | +0.62 | +1.45 |
| downtown3 | -0.009010 | -3.26 | +6.57 |
| bonn_crowd | +0.000662 | +4.31 | +6.41 |
| walking_xyz | -0.000853 | -5.47 | +0.30 |
| Day004 | +0.346520 | +69.28 | +78.30 |
| Night010 | -1.438696 | -4.16 | -38.83 |
| Rain031 | +0.229703 | +9.53 | -34.93 |
| Snow034 | +0.344830 | +16.27 | +16.38 |


## 筛选覆盖反事实

封存后在同一份本轮pre-Final张量快照上，分别调用冻结v3阈值0.50函数与v4阈值1.25函数。未向分析提供GT，未运行新的SLAM或改变任何实验参数；该比较只隔离像素分类覆盖，不能证明轨迹收益的单独因果来源。

| 序列 | 方法 | 0.50保留 | 1.25保留 | 恢复像素 | 静态候选保留% | CPU−GPU计数 |
|---|---|---|---|---|---|---|
| bonn_crowd | SafeP1+Free12 | 233371 | 233440 | 69 | 92.830 | 0 |
| bonn_crowd | WarmP1+DualFree | 233384 | 233454 | 70 | 92.820 | 0 |
| downtown1 | SafeP1+Free12 | 1010647 | 1023714 | 13067 | 99.593 | 0 |
| downtown1 | WarmP1+DualFree | 1010636 | 1023708 | 13072 | 99.592 | 0 |
| downtown3 | SafeP1+Free12 | 735513 | 749991 | 14478 | 96.593 | 0 |
| downtown3 | WarmP1+DualFree | 735498 | 750017 | 14519 | 96.596 | 0 |
| Day004 | SafeP1+Free12 | 83967 | 84880 | 913 | 94.021 | 0 |
| Day004 | WarmP1+DualFree | 83961 | 84875 | 914 | 94.015 | 0 |
| Night010 | SafeP1+Free12 | 89912 | 97369 | 7457 | 99.597 | 0 |
| Night010 | WarmP1+DualFree | 89544 | 97173 | 7629 | 99.389 | 0 |
| Rain031 | SafeP1+Free12 | 75234 | 78583 | 3349 | 89.613 | 0 |
| Rain031 | WarmP1+DualFree | 75249 | 78588 | 3339 | 89.619 | 0 |
| Snow034 | SafeP1+Free12 | 38293 | 38829 | 536 | 98.120 | 0 |
| Snow034 | WarmP1+DualFree | 38291 | 38825 | 534 | 98.120 | 0 |
| walking_xyz | SafeP1+Free12 | 222722 | 252737 | 30015 | 99.379 | 0 |
| walking_xyz | WarmP1+DualFree | 222722 | 252737 | 30015 | 99.379 | 0 |


本轮Bonn两臂分别恢复69/70个像素；Night分别恢复7,457/7,629个，静态候选保留率约99.60%/99.39%。这些是本轮快照上的实测值，不能直接沿用执行前的3像素、7,903像素或96.4%估计。全部CPU重算保留数与实际GPU记录一致。静态候选由原生U阈值定义，不是语义或GT动态标签。

## 三阶段与两套支持详细指标

online_keyframes为前端首次释放；final_keyframes为Final后的关键帧；final_full为Filler完整输出。在线算法未改；在线指标的数值差异不应归因于尚未执行的Final适配器。共同支持控制时间戳集合差异，不能消除GPU浮点非确定性。

### OWN_OUTPUT_SUPPORT

| 序列 | 方法 | 阶段 | GT配对 | SE3 | Sim3 | 对齐尺度 | abs(log尺度) |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D-2A | online_keyframes | 189 | 0.550963 | 0.326808 | 1.040715 | 0.039908 |
| downtown1 | M3D-2A | final_keyframes | 189 | 0.497892 | 0.156462 | 1.043487 | 0.042568 |
| downtown1 | M3D-2A | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.044730 |
| downtown1 | SafeP1+Free12 | online_keyframes | 189 | 0.551236 | 0.327252 | 1.040716 | 0.039909 |
| downtown1 | SafeP1+Free12 | final_keyframes | 189 | 0.436960 | 0.120446 | 1.038456 | 0.037735 |
| downtown1 | SafeP1+Free12 | final_full | 689 | 0.419708 | 0.110974 | 1.039845 | 0.039071 |
| downtown1 | WarmP1+DualFree | online_keyframes | 189 | 0.550772 | 0.326521 | 1.040712 | 0.039905 |
| downtown1 | WarmP1+DualFree | final_keyframes | 189 | 0.436543 | 0.120782 | 1.038406 | 0.037687 |
| downtown1 | WarmP1+DualFree | final_full | 689 | 0.422323 | 0.112588 | 1.040077 | 0.039295 |
| downtown1 | DA3-ref | online_keyframes | 188 | 0.591797 | 0.304321 | 0.957055 | 0.043894 |
| downtown1 | DA3-ref | final_keyframes | 188 | 0.491837 | 0.069442 | 0.958743 | 0.042132 |
| downtown1 | DA3-ref | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 0.041246 |
| downtown3 | M3D-2A | online_keyframes | 188 | 0.311871 | 0.164513 | 1.034043 | 0.033476 |
| downtown3 | M3D-2A | final_keyframes | 188 | 0.304886 | 0.118512 | 1.036164 | 0.035525 |
| downtown3 | M3D-2A | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.033799 |
| downtown3 | SafeP1+Free12 | online_keyframes | 188 | 0.312031 | 0.164591 | 1.034062 | 0.033494 |
| downtown3 | SafeP1+Free12 | final_keyframes | 188 | 0.263183 | 0.122447 | 1.029808 | 0.029372 |
| downtown3 | SafeP1+Free12 | final_full | 682 | 0.276188 | 0.132270 | 1.028893 | 0.028484 |
| downtown3 | WarmP1+DualFree | online_keyframes | 188 | 0.311881 | 0.165114 | 1.033995 | 0.033430 |
| downtown3 | WarmP1+DualFree | final_keyframes | 188 | 0.256005 | 0.127325 | 1.028378 | 0.027983 |
| downtown3 | WarmP1+DualFree | final_full | 682 | 0.267178 | 0.140966 | 1.026998 | 0.026640 |
| downtown3 | DA3-ref | online_keyframes | 186 | 0.440116 | 0.353188 | 1.034067 | 0.033500 |
| downtown3 | DA3-ref | final_keyframes | 186 | 0.419590 | 0.325135 | 1.034413 | 0.033834 |
| downtown3 | DA3-ref | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.031828 |
| bonn_crowd | M3D-2A | online_keyframes | 112 | 0.023573 | 0.017265 | 0.873028 | 0.135788 |
| bonn_crowd | M3D-2A | final_keyframes | 112 | 0.036387 | 0.014906 | 0.769316 | 0.262254 |
| bonn_crowd | M3D-2A | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 0.238289 |
| bonn_crowd | SafeP1+Free12 | online_keyframes | 112 | 0.023545 | 0.017269 | 0.873343 | 0.135426 |
| bonn_crowd | SafeP1+Free12 | final_keyframes | 112 | 0.019261 | 0.015065 | 0.902166 | 0.102957 |
| bonn_crowd | SafeP1+Free12 | final_full | 928 | 0.015355 | 0.012943 | 0.925712 | 0.077193 |
| bonn_crowd | WarmP1+DualFree | online_keyframes | 112 | 0.023687 | 0.017276 | 0.871958 | 0.137014 |
| bonn_crowd | WarmP1+DualFree | final_keyframes | 112 | 0.019467 | 0.015592 | 0.904660 | 0.100196 |
| bonn_crowd | WarmP1+DualFree | final_full | 928 | 0.016018 | 0.013772 | 0.926336 | 0.076518 |
| bonn_crowd | DA3-ref | online_keyframes | 110 | 0.025607 | 0.021882 | 0.890562 | 0.115903 |
| bonn_crowd | DA3-ref | final_keyframes | 110 | 0.035837 | 0.014635 | 0.769889 | 0.261508 |
| bonn_crowd | DA3-ref | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 0.253529 |
| walking_xyz | M3D-2A | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.033983 |
| walking_xyz | M3D-2A | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.067257 |
| walking_xyz | M3D-2A | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 0.063354 |
| walking_xyz | SafeP1+Free12 | online_keyframes | 100 | 0.022904 | 0.020558 | 1.034564 | 0.033980 |
| walking_xyz | SafeP1+Free12 | final_keyframes | 100 | 0.016424 | 0.012190 | 1.037732 | 0.037038 |
| walking_xyz | SafeP1+Free12 | final_full | 858 | 0.015607 | 0.012167 | 1.033635 | 0.033082 |
| walking_xyz | WarmP1+DualFree | online_keyframes | 100 | 0.022906 | 0.020557 | 1.034581 | 0.033997 |
| walking_xyz | WarmP1+DualFree | final_keyframes | 100 | 0.015509 | 0.012261 | 1.032384 | 0.031871 |
| walking_xyz | WarmP1+DualFree | final_full | 858 | 0.014754 | 0.012203 | 1.028392 | 0.027996 |
| walking_xyz | DA3-ref | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.035372 |
| walking_xyz | DA3-ref | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.086640 |
| walking_xyz | DA3-ref | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 0.082773 |
| Day004 | M3D-2A | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.066620 |
| Day004 | M3D-2A | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.066898 |
| Day004 | M3D-2A | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.067239 |
| Day004 | SafeP1+Free12 | online_keyframes | 52 | 1.813475 | 0.703214 | 1.068897 | 0.066627 |
| Day004 | SafeP1+Free12 | final_keyframes | 52 | 0.532653 | 0.364913 | 1.015185 | 0.015071 |
| Day004 | SafeP1+Free12 | final_full | 64 | 0.500168 | 0.343394 | 1.015272 | 0.015157 |
| Day004 | WarmP1+DualFree | online_keyframes | 52 | 1.813327 | 0.703050 | 1.068893 | 0.066624 |
| Day004 | WarmP1+DualFree | final_keyframes | 52 | 0.896133 | 0.648220 | 1.024441 | 0.024147 |
| Day004 | WarmP1+DualFree | final_full | 64 | 0.846688 | 0.612258 | 1.024796 | 0.024493 |
| Day004 | DA3-ref | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.094040 |
| Day004 | DA3-ref | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.159544 |
| Day004 | DA3-ref | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.155820 |
| Night010 | M3D-2A | online_keyframes | 28 | 25.844016 | 20.824746 | 19.167414 | 2.953212 |
| Night010 | M3D-2A | final_keyframes | 28 | 25.892059 | 14.474779 | 39.882124 | 3.685928 |
| Night010 | M3D-2A | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 4.043852 |
| Night010 | SafeP1+Free12 | online_keyframes | 28 | 26.426388 | 22.103076 | 18.092143 | 2.895478 |
| Night010 | SafeP1+Free12 | final_keyframes | 28 | 26.141787 | 19.251220 | 17.034900 | 2.835264 |
| Night010 | SafeP1+Free12 | final_full | 64 | 34.605978 | 28.587256 | 18.116562 | 2.896827 |
| Night010 | WarmP1+DualFree | online_keyframes | 28 | 25.847122 | 20.933650 | 18.941871 | 2.941375 |
| Night010 | WarmP1+DualFree | final_keyframes | 28 | 24.568911 | 13.012393 | 11.044818 | 2.401961 |
| Night010 | WarmP1+DualFree | final_full | 64 | 33.167282 | 17.487301 | 12.568875 | 2.531223 |
| Night010 | DA3-ref | online_keyframes | 28 | 25.666948 | 20.905969 | 13.932040 | 2.634191 |
| Night010 | DA3-ref | final_keyframes | 28 | 25.755701 | 11.006535 | 36.413727 | 3.594946 |
| Night010 | DA3-ref | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 3.582598 |
| Rain031 | M3D-2A | online_keyframes | 36 | 3.225671 | 2.556349 | 1.216783 | 0.196210 |
| Rain031 | M3D-2A | final_keyframes | 36 | 3.875871 | 1.126428 | 1.489949 | 0.398742 |
| Rain031 | M3D-2A | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.396572 |
| Rain031 | SafeP1+Free12 | online_keyframes | 36 | 3.225547 | 2.556925 | 1.216658 | 0.196108 |
| Rain031 | SafeP1+Free12 | final_keyframes | 36 | 2.158248 | 1.006992 | 1.203505 | 0.185238 |
| Rain031 | SafeP1+Free12 | final_full | 64 | 2.409581 | 1.095784 | 1.200999 | 0.183153 |
| Rain031 | WarmP1+DualFree | online_keyframes | 36 | 3.226568 | 2.556304 | 1.216987 | 0.196378 |
| Rain031 | WarmP1+DualFree | final_keyframes | 36 | 2.359501 | 0.674094 | 1.249775 | 0.222964 |
| Rain031 | WarmP1+DualFree | final_full | 64 | 2.639284 | 0.712995 | 1.246510 | 0.220347 |
| Rain031 | DA3-ref | online_keyframes | 33 | 6.169802 | 2.452679 | 2.017570 | 0.701894 |
| Rain031 | DA3-ref | final_keyframes | 33 | 7.181517 | 0.488879 | 2.660643 | 0.978568 |
| Rain031 | DA3-ref | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.976294 |
| Snow034 | M3D-2A | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.309409 |
| Snow034 | M3D-2A | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.348291 |
| Snow034 | M3D-2A | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.348504 |
| Snow034 | SafeP1+Free12 | online_keyframes | 20 | 2.646828 | 0.035750 | 1.362616 | 0.309406 |
| Snow034 | SafeP1+Free12 | final_keyframes | 20 | 2.134893 | 0.020576 | 1.273326 | 0.241632 |
| Snow034 | SafeP1+Free12 | final_full | 64 | 2.119490 | 0.020797 | 1.273596 | 0.241844 |
| Snow034 | WarmP1+DualFree | online_keyframes | 20 | 2.646807 | 0.035746 | 1.362612 | 0.309403 |
| Snow034 | WarmP1+DualFree | final_keyframes | 20 | 2.482540 | 0.023788 | 1.332640 | 0.287162 |
| Snow034 | WarmP1+DualFree | final_full | 64 | 2.464320 | 0.024204 | 1.332928 | 0.287378 |
| Snow034 | DA3-ref | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.313655 |
| Snow034 | DA3-ref | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.337616 |
| Snow034 | DA3-ref | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.337827 |


### INTERSECTION_OF_ALL_FOUR_METHODS

| 序列 | 方法 | 阶段 | GT配对 | SE3 | Sim3 | 对齐尺度 | abs(log尺度) |
|---|---|---|---|---|---|---|---|
| downtown1 | M3D-2A | online_keyframes | 186 | 0.551491 | 0.326273 | 1.040792 | 0.039982 |
| downtown1 | M3D-2A | final_keyframes | 186 | 0.496342 | 0.156721 | 1.043298 | 0.042386 |
| downtown1 | M3D-2A | final_full | 689 | 0.484803 | 0.146704 | 1.045745 | 0.044730 |
| downtown1 | SafeP1+Free12 | online_keyframes | 186 | 0.551764 | 0.326713 | 1.040793 | 0.039983 |
| downtown1 | SafeP1+Free12 | final_keyframes | 186 | 0.435977 | 0.120572 | 1.038334 | 0.037618 |
| downtown1 | SafeP1+Free12 | final_full | 689 | 0.419708 | 0.110974 | 1.039845 | 0.039071 |
| downtown1 | WarmP1+DualFree | online_keyframes | 186 | 0.551300 | 0.325985 | 1.040789 | 0.039979 |
| downtown1 | WarmP1+DualFree | final_keyframes | 186 | 0.435315 | 0.120979 | 1.038258 | 0.037544 |
| downtown1 | WarmP1+DualFree | final_full | 689 | 0.422323 | 0.112588 | 1.040077 | 0.039295 |
| downtown1 | DA3-ref | online_keyframes | 186 | 0.590139 | 0.303125 | 0.957276 | 0.043664 |
| downtown1 | DA3-ref | final_keyframes | 186 | 0.493595 | 0.069616 | 0.958719 | 0.042157 |
| downtown1 | DA3-ref | final_full | 689 | 0.449769 | 0.066531 | 0.959593 | 0.041246 |
| downtown3 | M3D-2A | online_keyframes | 170 | 0.311648 | 0.164045 | 1.034188 | 0.033617 |
| downtown3 | M3D-2A | final_keyframes | 170 | 0.304060 | 0.117502 | 1.036251 | 0.035610 |
| downtown3 | M3D-2A | final_full | 682 | 0.315046 | 0.130085 | 1.034376 | 0.033799 |
| downtown3 | SafeP1+Free12 | online_keyframes | 170 | 0.311793 | 0.164089 | 1.034207 | 0.033635 |
| downtown3 | SafeP1+Free12 | final_keyframes | 170 | 0.262272 | 0.121572 | 1.029855 | 0.029419 |
| downtown3 | SafeP1+Free12 | final_full | 682 | 0.276188 | 0.132270 | 1.028893 | 0.028484 |
| downtown3 | WarmP1+DualFree | online_keyframes | 170 | 0.311666 | 0.164628 | 1.034143 | 0.033573 |
| downtown3 | WarmP1+DualFree | final_keyframes | 170 | 0.255038 | 0.126392 | 1.028419 | 0.028022 |
| downtown3 | WarmP1+DualFree | final_full | 682 | 0.267178 | 0.140966 | 1.026998 | 0.026640 |
| downtown3 | DA3-ref | online_keyframes | 170 | 0.445339 | 0.357585 | 1.034278 | 0.033703 |
| downtown3 | DA3-ref | final_keyframes | 170 | 0.415457 | 0.325109 | 1.033368 | 0.032823 |
| downtown3 | DA3-ref | final_full | 682 | 0.435902 | 0.341982 | 1.032340 | 0.031828 |
| bonn_crowd | M3D-2A | online_keyframes | 79 | 0.023322 | 0.016809 | 0.874517 | 0.134083 |
| bonn_crowd | M3D-2A | final_keyframes | 79 | 0.034479 | 0.013997 | 0.782048 | 0.245839 |
| bonn_crowd | M3D-2A | final_full | 928 | 0.030549 | 0.012865 | 0.787975 | 0.238289 |
| bonn_crowd | SafeP1+Free12 | online_keyframes | 79 | 0.023291 | 0.016812 | 0.874848 | 0.133705 |
| bonn_crowd | SafeP1+Free12 | final_keyframes | 79 | 0.017704 | 0.014186 | 0.914321 | 0.089573 |
| bonn_crowd | SafeP1+Free12 | final_full | 928 | 0.015355 | 0.012943 | 0.925712 | 0.077193 |
| bonn_crowd | WarmP1+DualFree | online_keyframes | 79 | 0.023505 | 0.016878 | 0.873211 | 0.135578 |
| bonn_crowd | WarmP1+DualFree | final_keyframes | 79 | 0.017232 | 0.014249 | 0.921039 | 0.082253 |
| bonn_crowd | WarmP1+DualFree | final_full | 928 | 0.016018 | 0.013772 | 0.926336 | 0.076518 |
| bonn_crowd | DA3-ref | online_keyframes | 79 | 0.026075 | 0.022513 | 0.894607 | 0.111371 |
| bonn_crowd | DA3-ref | final_keyframes | 79 | 0.034467 | 0.012036 | 0.778155 | 0.250830 |
| bonn_crowd | DA3-ref | final_full | 928 | 0.032715 | 0.013759 | 0.776057 | 0.253529 |
| walking_xyz | M3D-2A | online_keyframes | 100 | 0.022903 | 0.020556 | 1.034567 | 0.033983 |
| walking_xyz | M3D-2A | final_keyframes | 100 | 0.023170 | 0.012211 | 1.069570 | 0.067257 |
| walking_xyz | M3D-2A | final_full | 858 | 0.022091 | 0.012165 | 1.065404 | 0.063354 |
| walking_xyz | SafeP1+Free12 | online_keyframes | 100 | 0.022904 | 0.020558 | 1.034564 | 0.033980 |
| walking_xyz | SafeP1+Free12 | final_keyframes | 100 | 0.016424 | 0.012190 | 1.037732 | 0.037038 |
| walking_xyz | SafeP1+Free12 | final_full | 858 | 0.015607 | 0.012167 | 1.033635 | 0.033082 |
| walking_xyz | WarmP1+DualFree | online_keyframes | 100 | 0.022906 | 0.020557 | 1.034581 | 0.033997 |
| walking_xyz | WarmP1+DualFree | final_keyframes | 100 | 0.015509 | 0.012261 | 1.032384 | 0.031871 |
| walking_xyz | WarmP1+DualFree | final_full | 858 | 0.014754 | 0.012203 | 1.028392 | 0.027996 |
| walking_xyz | DA3-ref | online_keyframes | 100 | 0.023211 | 0.020697 | 1.036005 | 0.035372 |
| walking_xyz | DA3-ref | final_keyframes | 100 | 0.027950 | 0.012247 | 1.090504 | 0.086640 |
| walking_xyz | DA3-ref | final_full | 858 | 0.026784 | 0.012165 | 1.086295 | 0.082773 |
| Day004 | M3D-2A | online_keyframes | 52 | 1.813294 | 0.703154 | 1.068889 | 0.066620 |
| Day004 | M3D-2A | final_keyframes | 52 | 1.791294 | 0.626223 | 1.069186 | 0.066898 |
| Day004 | M3D-2A | final_full | 64 | 1.679653 | 0.592225 | 1.069551 | 0.067239 |
| Day004 | SafeP1+Free12 | online_keyframes | 52 | 1.813475 | 0.703214 | 1.068897 | 0.066627 |
| Day004 | SafeP1+Free12 | final_keyframes | 52 | 0.532653 | 0.364913 | 1.015185 | 0.015071 |
| Day004 | SafeP1+Free12 | final_full | 64 | 0.500168 | 0.343394 | 1.015272 | 0.015157 |
| Day004 | WarmP1+DualFree | online_keyframes | 52 | 1.813327 | 0.703050 | 1.068893 | 0.066624 |
| Day004 | WarmP1+DualFree | final_keyframes | 52 | 0.896133 | 0.648220 | 1.024441 | 0.024147 |
| Day004 | WarmP1+DualFree | final_full | 64 | 0.846688 | 0.612258 | 1.024796 | 0.024493 |
| Day004 | DA3-ref | online_keyframes | 52 | 2.774922 | 1.515516 | 1.098604 | 0.094040 |
| Day004 | DA3-ref | final_keyframes | 52 | 3.900076 | 0.766104 | 1.172975 | 0.159544 |
| Day004 | DA3-ref | final_full | 64 | 3.584450 | 0.832166 | 1.168615 | 0.155820 |
| Night010 | M3D-2A | online_keyframes | 27 | 23.276804 | 15.106786 | 21.904262 | 3.086681 |
| Night010 | M3D-2A | final_keyframes | 27 | 23.443654 | 11.671943 | 37.555744 | 3.625826 |
| Night010 | M3D-2A | final_full | 64 | 34.861374 | 20.920543 | 57.045646 | 4.043852 |
| Night010 | SafeP1+Free12 | online_keyframes | 27 | 23.277888 | 15.132106 | 21.891203 | 3.086085 |
| Night010 | SafeP1+Free12 | final_keyframes | 27 | 23.006453 | 13.386424 | 17.681333 | 2.872509 |
| Night010 | SafeP1+Free12 | final_full | 64 | 34.605978 | 28.587256 | 18.116562 | 2.896827 |
| Night010 | WarmP1+DualFree | online_keyframes | 27 | 23.277768 | 15.188296 | 21.775994 | 3.080808 |
| Night010 | WarmP1+DualFree | final_keyframes | 27 | 22.198868 | 11.829047 | 10.324858 | 2.334554 |
| Night010 | WarmP1+DualFree | final_full | 64 | 33.167282 | 17.487301 | 12.568875 | 2.531223 |
| Night010 | DA3-ref | online_keyframes | 27 | 23.047158 | 15.250423 | 15.923129 | 2.767773 |
| Night010 | DA3-ref | final_keyframes | 27 | 23.350975 | 10.028392 | 34.116524 | 3.529782 |
| Night010 | DA3-ref | final_full | 64 | 34.443631 | 14.308213 | 35.966844 | 3.582598 |
| Rain031 | M3D-2A | online_keyframes | 33 | 3.327050 | 2.646381 | 1.220026 | 0.198872 |
| Rain031 | M3D-2A | final_keyframes | 33 | 3.944989 | 1.150893 | 1.492698 | 0.400585 |
| Rain031 | M3D-2A | final_full | 64 | 4.369376 | 1.225364 | 1.486719 | 0.396572 |
| Rain031 | SafeP1+Free12 | online_keyframes | 33 | 3.326970 | 2.647029 | 1.219899 | 0.198768 |
| Rain031 | SafeP1+Free12 | final_keyframes | 33 | 2.205735 | 1.028566 | 1.205558 | 0.186942 |
| Rain031 | SafeP1+Free12 | final_full | 64 | 2.409581 | 1.095784 | 1.200999 | 0.183153 |
| Rain031 | WarmP1+DualFree | online_keyframes | 33 | 3.327969 | 2.646273 | 1.220246 | 0.199052 |
| Rain031 | WarmP1+DualFree | final_keyframes | 33 | 2.403580 | 0.688607 | 1.251228 | 0.224125 |
| Rain031 | WarmP1+DualFree | final_full | 64 | 2.639284 | 0.712995 | 1.246510 | 0.220347 |
| Rain031 | DA3-ref | online_keyframes | 33 | 6.169802 | 2.452679 | 2.017570 | 0.701894 |
| Rain031 | DA3-ref | final_keyframes | 33 | 7.181517 | 0.488879 | 2.660643 | 0.978568 |
| Rain031 | DA3-ref | final_full | 64 | 8.031592 | 0.515295 | 2.654601 | 0.976294 |
| Snow034 | M3D-2A | online_keyframes | 20 | 2.646849 | 0.035747 | 1.362620 | 0.309409 |
| Snow034 | M3D-2A | final_keyframes | 20 | 2.925044 | 0.022515 | 1.416645 | 0.348291 |
| Snow034 | M3D-2A | final_full | 64 | 2.903173 | 0.023020 | 1.416946 | 0.348504 |
| Snow034 | SafeP1+Free12 | online_keyframes | 20 | 2.646828 | 0.035750 | 1.362616 | 0.309406 |
| Snow034 | SafeP1+Free12 | final_keyframes | 20 | 2.134893 | 0.020576 | 1.273326 | 0.241632 |
| Snow034 | SafeP1+Free12 | final_full | 64 | 2.119490 | 0.020797 | 1.273596 | 0.241844 |
| Snow034 | WarmP1+DualFree | online_keyframes | 20 | 2.646807 | 0.035746 | 1.362612 | 0.309403 |
| Snow034 | WarmP1+DualFree | final_keyframes | 20 | 2.482540 | 0.023788 | 1.332640 | 0.287162 |
| Snow034 | WarmP1+DualFree | final_full | 64 | 2.464320 | 0.024204 | 1.332928 | 0.287378 |
| Snow034 | DA3-ref | online_keyframes | 20 | 2.677755 | 0.034565 | 1.368417 | 0.313655 |
| Snow034 | DA3-ref | final_keyframes | 20 | 2.849714 | 0.024251 | 1.401602 | 0.337616 |
| Snow034 | DA3-ref | final_full | 64 | 2.828451 | 0.024729 | 1.401898 | 0.337827 |


## 调度、Gauge与资源

| 序列 | 方法 | P1步数 | Free调用 | P1gamma | P1像素 | s_restore | Final/pre | 耗时s | 采样峰值MiB |
|---|---|---|---|---|---|---|---|---|---|
| bonn_crowd | SafeP1+Free12 | 7 | 12 | 0.001 | 233440 | 0.872077 | 0.996828 | 194.95 | 13107 |
| bonn_crowd | WarmP1+DualFree | 4 | 7|12 | 0.001 | 233454 | 0.857433 | 0.997795 | 192.74 | 13287 |
| downtown1 | SafeP1+Free12 | 7 | 12 | 0.005 | 1023714 | 0.996896 | 0.998763 | 388.18 | 11551 |
| downtown1 | WarmP1+DualFree | 4 | 7|12 | 0.005 | 1023708 | 0.997396 | 0.999105 | 398.70 | 11665 |
| downtown3 | SafeP1+Free12 | 7 | 12 | 0.005 | 749991 | 0.993623 | 0.992583 | 382.23 | 11593 |
| downtown3 | WarmP1+DualFree | 4 | 7|12 | 0.005 | 750017 | 0.992660 | 0.986812 | 386.23 | 11683 |
| Day004 | SafeP1+Free12 | 7 | 12 | 0.005 | 84880 | 1.041489 | 0.979519 | 56.52 | 9851 |
| Day004 | WarmP1+DualFree | 4 | 7|12 | 0.005 | 84875 | 1.040463 | 0.981957 | 58.66 | 9353 |
| Night010 | SafeP1+Free12 | 7 | 12 | 0.005 | 97369 | 1.212734 | 0.991330 | 50.42 | 10925 |
| Night010 | WarmP1+DualFree | 4 | 7|12 | 0.005 | 97173 | 2.114112 | 1.065598 | 52.60 | 10903 |
| Rain031 | SafeP1+Free12 | 7 | 12 | 0.005 | 78583 | 1.291556 | 0.951352 | 48.14 | 10565 |
| Rain031 | WarmP1+DualFree | 4 | 7|12 | 0.005 | 78588 | 1.367079 | 0.959007 | 50.27 | 11035 |
| Snow034 | SafeP1+Free12 | 7 | 12 | 0.005 | 38829 | 1.015738 | 0.939751 | 33.63 | 7383 |
| Snow034 | WarmP1+DualFree | 4 | 7|12 | 0.005 | 38825 | 1.015909 | 0.984020 | 35.42 | 8201 |
| walking_xyz | SafeP1+Free12 | 7 | 12 | 0.001 | 252737 | 0.989927 | 0.986573 | 165.94 | 13063 |
| walking_xyz | WarmP1+DualFree | 4 | 7|12 | 0.001 | 252737 | 0.972741 | 0.983045 | 169.99 | 13075 |


耗时包含加载、跟踪、采集、Final BA、保存与Filler，不含传输。nvidia-smi每2秒采样可能漏掉瞬时峰值，不能据此宣称原版实时速度。Final/pre是逐像素视差比的中位数，不等于两个中位数之比或GT轨迹尺度比。

## 判断与阶段边界

1. **SafeP1+Free12Gauge作为Stage2C候选保留。** 它满足全部预注册14项数值门禁，包含四条真实序列的SE3绝对上限、SE3/Sim3最大5%退化限制，以及Night/Snow锚定范围。Downtown3 Sim3为0.132270 m，相对0.130085 m父基线约+1.68%，已在限制内。
2. **WarmP1+DualFreeGauge不晋级。** Bonn Sim3约+7.05%、Downtown3约+8.36%，均超过5%；多一轮Free BA和更少锚定步数没有在本轮产生统一优势。
3. **Night的内部锚定稳定性改进得到本轮支持，夜景精度仍有限。** Safe/Warm的Final/pre分别约0.9913/1.0656，均通过；Safe Night的SE3仅小幅下降，Sim3反而约+36.65%，对齐尺度仍约18.12。Warm夜景SE3/Sim3更低，但其真实场景门禁失败。
4. **源码机制与轨迹根因分开解释。** 冻结CUDA公式C=Cii+m*gamma+(1−m)*eta已只读确认。m=1时eta仍不参与，提高gamma是增加条件阻尼系数，未改变CUDA结构。筛选阈值、gamma和Gauge夹紧范围在v4共同改变，当前不能把轨迹改善严格归于单一根因。
5. 本轮只改变结束后的Final BA，没有新增在线尺度状态或在线运动修正，不能宣称在线漂移抑制已验证。八条开发序列和单seed43尚不足以证明多种子稳定性或域外泛化。
6. 按用户要求先完整出包封存并报告资格。SafeP1为数值合格候选；Stage2C_started=false，未训练、扩跑或启动下一阶段；服务器保持在线。

完整指标及RPE：scoring/ALL_TRAJECTORY_METRICS.csv、COMMON_SUPPORT_METRICS.csv。尺度补充：SUPPORT_SUMMARY_METRICS.csv；父基线对照：BASELINE_COMPARISONS.csv；两策略对照：ARM_COMPARISON.csv；14项门禁：ROUTE2_GATE_ASSESSMENT.json；资格：STAGE2C_ELIGIBILITY.json。
