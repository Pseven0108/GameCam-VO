# 两个深度先验候选：配对重复验证阶段报告

2026-11-29，Asia/Shanghai。

**本轮未完成三种子验证：12次计划中，4次完整成功，1次CUDA驱动错误中断，7次未启动。没有自动重试，重复性准入尚不可判断。**

## 四组已完成的Seed43结果

| 方案 | Sim3 ATE↓ | SE3 ATE↓ | 原始路径/GT | 关键帧 |
| --- | ---: | ---: | ---: | ---: |
| 原版DROID-W | 1.111696 | 4.587568 | 1.170346 | 52 |
| A5 | 0.772425 | 1.826182 | 1.055411 | 52 |
| 原版＋联合尺度/偏移 | 0.368938 | 1.263874 | 0.937439 | 52 |
| A5＋网格尺度 | 0.628874 | 0.959000 | 1.017306 | 52 |

以上四条全部是本轮新运行的完整64帧轨迹；历史筛选轨迹没有混入，也没有用旧结果填补Seed44/45。
- 原版＋联合尺度/偏移对原版DROID-W：本次Seed43的Sim3 ATE变化-66.813%，SE3差-3.323694，绝对对数路径尺度误差差-0.092696；只是一组配对观察。
- A5＋网格尺度对A5：本次Seed43的Sim3 ATE变化-18.584%，SE3差-0.867182，绝对对数路径尺度误差差-0.036773；只是一组配对观察。

## 失败与停止

第5个计划槽位A5_HI_GRID_JDSA_seed44_001发生`RuntimeError: CUDA driver error: device not ready`，位置为原生FactorGraph.add_factors → CorrBlock.cat → torch.cat。没有OOM、算法失效或根本驱动原因已定位的证据。完整堆栈与部分74条BA收据、辅助NPZ、配置和种子状态均保留。
最后MotionFilter收据为index29/RGB1687，关键帧计数23；最后成功BA收据对应输入index27。MotionFilter收据不代表RGB1687的前端优化已完整完成。该次没有最终轨迹、不计算ATE/RPE。
按运行前PROTOCOL的首错停止规则，整个调度已经退出；没有跳过失败组，没有重试，没有启动剩余7个槽位，没有重启WSL、修改驱动、降分辨率或改算法。SCHEDULE_TERMINAL.json是终态记录；SCHEDULE_PROGRESS.json保留异常前快照，不能据其RUNNING字段认定实验仍在跑。

## 原方案与实际实现

冻结四组BASE、A5、SPLAT_JDSA、A5_HI_GRID_JDSA，Seed43/44/45，共12个计划槽位；顺序在configs/PROTOCOL.json中评分前冻结。现在只完成Seed43一个完整区组，不能给三种子均值、SD、置信区间或重复性PASS。
原协议VIPER Train Day004 RGB1658–1721，Camera=RGB−1，640×360、stride1、buffer96、gamma_depth=0.01、DROID-W c3414af6047d06bafc1a6645d09f23247f3b2cdc保持；原内参、权重、缓存深度/FiT3D、U/UBA、初始化、Final BA的7＋12轮和Filler不变。原始数学控制器与源码逐字节复制，仅改独立runner种子、路径和收据，不改算法。
使用本地既有WSL PyTorch2.7.1+cu128环境及RTX5060，单进程Tracker。没有安装依赖，没有编译CUDA。使用封存A5和几何扩展；原droid_backends.so哈希由每个runner实际验证为de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc。该协议与服务器buffer500正式实验分开。
原生setup_seed实际控制Python/NumPy/Torch CPU/CUDA，保留原cudnn deterministic=True与benchmark=False。Seed43四组初始RNG哈希一致，失败组收据确认Seed44。缓存先验跨种子不重推理，atomicAdd不保证逐位重复，因此不能把换seed描述为严格确定性或场景独立性。
48项CPU测试真实通过，测试中未初始化CUDA。另有28项独立指标复算通过，覆盖独立ATE重建、原始路径长度及RPE1/15。801个旧资产及442个冻结输入大小/SHA256核验保持一致。未连接服务器，未操作TASK011E或原始生产工作区。

## 解释与下一步边界

本轮四组成绩可与历史探索结果逐项观察，但不作为预先设计的三种子重复结论。原始路径比、SE3与全局Sim3同时报告；RPE1/15沿用完整轨迹唯一全局尺度，16/32帧原始位移比例单独输出。平移为VIPER游戏单位，没有像素深度准确率或独立物理米制结论。
下一步需要先查明本地CUDA运行稳定性，并另行批准如何处置失败槽位、保留剩余运行预算；本包没有执行GPU诊断或重试，不自动进入固定状态重放、新窗口、3090长序列验证。

![四组完成结果](candidate/evaluation/PARTIAL_COMPARISON.png)

![四组轨迹](candidate/evaluation/PARTIAL_TRAJECTORIES.png)

原始日志、成功轨迹、失败现场、所有辅助NPZ、配置、种子收据、源码、CPU测试与SHA清单包含在完整评审包；大型数组在Release ZIP内，展开Git文件另附范围说明。

最终状态：STOPPED_AT_FIFTH_ATTEMPT_CUDA_DRIVER_ERROR；4 COMPLETE / 1 FAILED / 7 NOT STARTED / 0 RETRY。
