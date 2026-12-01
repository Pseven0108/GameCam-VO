# 真实世界 7 序列金丝雀：RTX 3090 双组对照

状态：ALL_14_COMPLETE_AND_INDEPENDENTLY_SCORED。日期：2026-12-01（Asia/Shanghai）。

7 条原生 DROID-W 与 7 条纯几何对照均已完成 Final BA、Filler 和完整轨迹导出。
除这 14 次成功运行外，另保留 1 次在最终保存前退出的 GPU 工程尝试，以及 1 次未进入 GPU 的解释器启动失败。没有将失败尝试伪装成完整结果。
原生组在 5/7 条序列上 Sim3 ATE 更低，在 5/7 条序列上 SE3 ATE 更低。
这是 seed=43 的小规模金丝雀，不能据此宣称跨域普遍改善或复现整篇论文。

| Sequence | Native SE3 / Sim3 ATE | Geometry SE3 / Sim3 ATE | Native / geometry fitted scale |
|---|---:|---:|---:|
| downtown1 | 8.52992 / 0.14956 | 6.42208 / 0.29301 | 0.55328 / 2.54789 |
| downtown3 | 7.25040 / 0.15412 | 4.02345 / 0.46357 | 0.54359 / 0.68328 |
| walking_xyz | 0.08183 / 0.01217 | 0.29311 / 0.01192 | 1.36873 / 39.91094 |
| walking_halfsphere | 0.12862 / 0.01573 | 0.28078 / 0.01734 | 1.35647 / 2.36387 |
| bonn_crowd | 0.01379 / 0.01287 | 0.07038 / 0.06784 | 1.05062 / 1.31356 |
| bonn_balloon | 0.06321 / 0.02641 | 0.17898 / 0.06456 | 1.24509 / 0.63123 |
| sitting_static | 0.01590 / 0.00477 | 0.03314 / 0.00475 | 1.66323 / 7.25185 |


## 执行合同

- 仅七条已授权本地数据，未下载新数据。原始归档、生产源码和权重不变。
- RTX 3090，buffer=560，seed=43，stride=1，严格串行。
- downtown 输入 480×360；TUM/Bonn 输入 512×384，均沿用序列原始相机配置和裁剪。
- mapping、GUI、droidvis、U 大图可视化关闭；保留原始 Final BA 与 Filler。
- 复用本地已核验 commit 43c1425b7ea02633f87d70ed0d5fdf420b89a59e 源码；在独立任务目录执行。
- 复用现有 PyTorch 2.1.0+cu118 环境和冻结 CUDA 扩展，未重新编译。此前本地 WSL 的 PyTorch/CUDA 不同，不能将两个硬件环境解释为数值等价证明。
- 原生 BA 的 droid.cpp/droid_kernels.cu 与已核验源码相符；本地新版 ATen 的 correlation/altcorr 兼容包装与旧服务器源码存在差异。本轮运行的是现有冻结服务器二进制，未将本地 CUDA 源码重新编译，也不声称该旧二进制由本轮所有源码逐一重建。两组使用同一份二进制及依赖。
- 采用已有单 tracking worker 兼容入口；相同协议用于两组。未启动 GUI、多进程可视化或在线 GT 反馈。
- 首个工程 Attempt 因虚拟环境 Python 符号链接被解析为基础解释器，在导入 NumPy 前退出、未占用 GPU；修复启动路径后以独立 Attempt 运行，失败现场保留。另有本地续跑控制器的 Windows stdout 编码修复，不改变远端模型进程。
- 第二个 Attempt 已完成 1427 帧 Tracking 与 Final BA，但任务包装器错误地按未压缩体积预留磁盘，保存 video.npz 前停止，Filler 未执行，未留下可恢复的位姿文件。该工程失败和显存记录单独保留，不计作科学成功。核验后仅修复独立 I/O 包装器，在新 a03 重跑；BA、buffer、seed 和模型配置未变。
- 修复后的输出先在 CPU RAM 生成标准无损压缩 NPZ，按实际压缩字节数验收，再检查每块写入和全数组 SHA 回读。原生室内关键帧评价追加 scale 元数据时只新增一个 ZIP member，已有 image/depth/pose 数组字节保持不变；这项元数据写入不影响跟踪或 BA。
- 后续室内数据会同时占用输入 staging 空间；因此任务 I/O 包装器另备标准 ZIP-LZMA NPZ 容量后备，仅当默认 Deflate 无法维持安全余量时才尝试。该后备经 10 项本地 CPU 测试及服务器现有 Python/NumPy 的读取、CRC、逐数组哈希和混合压缩 scale 追加验证。每次保存实际使用的 codec 与体积写入 storage 收据，所有算法输入与输出数组值不变。候选 I/O 文件仅在两个模型运行之间部署，没有改写活动模型进程。
- 原生组为 D=1/W=1/U=1。几何组通过独立运行包装器跳过 Metric3D/FiT3D 并关闭全部局部、全局及 Filler BA 的 enable_udba/enable_update_uncer。
- 几何组保留 uncertainty_params.activate=True 作为原生 Tensor/binding 分配管线，实际 U 更新与 UBA 均关闭。不能把它称为独立安装的原始 DROID-SLAM。

## 评价口径

- SE3 与 Sim3 分开；每条轨迹只拟合一个全局 Sim3。原始全帧轨迹在官方对齐前保存。
- RPE 使用原始未缩放估计位姿；报告 matched-GT sample lag 1/15，并额外报告固定输入 RGB lag 1/15 及有效配对数量。
- downtown GT 稀疏，分别只有 689/1427 和 682/1438 个 RGB 位姿可与 GT 直接配对。固定 RGB lag1 很少，不能将其当成充分稳定的统计量；关联样本 lag1 也不等于一个 RGB 帧间隔。
- downtown 官方评价程序读取发布的 xyzw 并只计算平移 ATE，没有建立旋转 RPE 所需的相机与 GT 传感器局部坐标一致性。原始 RPE 按发布姿态约定完整保留；若其值很大，不可直接归因为相机旋转跟踪失败。补充 POSE_CONVENTION_DIAGNOSTICS.json 报告对局部坐标共轭不变的相对转角幅度差，以及位置对齐后隐含局部基变换的变化。后者仅为坐标约定疑点诊断，没有反向拟合或应用外参；该转角幅度指标也不是完整旋转 RPE 的替代品。相同局部坐标疑点还会影响平移 RPE 的向量方向解释，SE3/Sim3 的位置 ATE 不依赖四元数分量。
- TUM/Bonn 使用官方 RGB/Depth/GT 关联与 60Hz 选择；Bonn 保留官方 T_ROS/Tm 相机变换与首帧归一化。独立重建与真实保存的 GT 逐项核对。
- Bonn 官方 Tm 的三个奇异值约为 1.05935、1.05929、1.05924，含近似相似尺度，首帧求逆会将该因素带入平移坐标约定。Bonn 表中 m 按官方变换后 GT 的约定报告，不与未经处理的原始 mocap 米制分数无条件等同。未擅自修正 Tm 或重定义两组 GT；详见 OFFICIAL_BONN_TRANSFORM_AUDIT.json。
- raw_path_ratio 只在同一 GT 配对时间支持上计算。纯几何的原生单目尺度自由度保留，原生尺度 RPE/SE3 并不消除这种自由度。
- raw_path_ratio 同时受逐帧位姿抖动与 GT 采样噪声影响，不能单独作为全局尺度准确性证明。它与拟合尺度不一致时，保留两项并结合轨迹形状和误差阅读，没有额外平滑或调参。
- 显存为 1Hz nvidia-smi 采样最大值，可能漏掉短暂尖峰；不能冒称逐 kernel 精确峰值。
- 首条原生运行的只读资源记录显示容器 CPU 配额为 20 核、进程可见 256 核并有 534 个线程。它可能影响端到端耗时，尚未通过 profiling 建立精确归因；本轮未据此调整 CPU 线程或数值配置。报告的耗时包括原生图像读取、跟踪、Final BA、无损输出校验和 Filler，不是单独的 GPU kernel 推理时间。
- 同时关掉 D/W/U 的比较不能单独证明 Metric3D 的因果作用；尺度拉偏的机制归因还需独立单因素实验，本轮没有启动。
- sitting_static 的真实运动极小，路径长度和全局拟合尺度可能受 GT 噪声影响；应结合绝对位移和 ATE 阅读，不能将该序列的路径比例单独解释为尺度准确性。

## 结果与保存

完整逐组指标见 ALL_14_RUNS.csv，逐序列配对见 PAIRED_COMPARISON.csv；真实室外、动态室内和近静态场景的逐条研究解释见 RESEARCH_FINDINGS.md。
官方 TUM/Bonn 的原生评价日志与独立 SE3/Sim3 结果分别保留。
完整原始 video.npz、包含 RGB 的大文件及原始 GT 留在本地证据目录；公开包提供逐文件 SHA-256、尺寸及接收验证收据。
只在回传验证成功、进程退出且无打开/映射引用后回收本轮远端临时 NPZ 与 staging 副本，历史结果和原始数据均未删除。
数据盘硬性保留 10 GiB，接收完整性、NPZ 无损压缩 round-trip 和 GT 重建核验均有独立证据。

本轮完成后停止，没有扩大数据集、修改算法或自动关闭这次实例。
