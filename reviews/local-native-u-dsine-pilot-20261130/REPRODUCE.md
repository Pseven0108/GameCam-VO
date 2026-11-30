# 复核入口

先阅读FINAL_REVIEW.md、PROTOCOL.json与锁文件。本包是已批准首阶段的16条本地轨迹证据，不授权后续种子、训练或远端实验。

四组为BASE_U_1、BASE_U_2、NORMAL_U、UNIFORM_U；四环境各64帧，seed43。原生U保留，DSINE法线角度只缩放初始化后的局部BA几何观测权重，系数下限0.5，10°到30°线性下降。等总量对照匹配各自BA入口的有效几何质量。

candidate/cache含全部256帧浮点预测法线及收据；candidate/outputs含轨迹、关键帧/U/仿射状态、BA日志和入口快照。results/scoring含绝对指标、配对比较、冻结评分器复核、独立数值审计与风险代理诊断。风险代理是GT位姿下极线违背，不能当作真实深度误差、动态GT或概率校准。

原始RGB、GT、Metric3D/FiT3D缓存、预训练权重、环境二进制不分发。保留输入身份与先验缓存收据；官方DSINE代码与权重身份见results/DSINE_SOURCE.json。依赖新增仅为任务目录内geffnet1.0.2。新复现需在独立目录准备同一资产和环境后重新锁定。

代码入口：prepare_inputs.py、test_cpu.py、freeze_execution.py、run_experiment.py、post_run_cpu.py、make_review.py。既有路径与输出已封存，不可覆盖。原生CUDA扩展未编译或替换。

完整Release ZIP包含全部派生数值文件。Git树展开报告、代码、统计和日志，二进制派生文件清单由EXPANDED_CONTENTS.json指向完整ZIP。SHA256_MANIFEST.csv记录身份；公开ZIP须校验哈希和CRC。
