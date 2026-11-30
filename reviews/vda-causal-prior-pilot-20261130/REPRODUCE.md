# 复核说明

先读FINAL_REVIEW.md、PROTOCOL.json、REVISION_NOTE.json。完整原始ZIP保留本轮代码、三种评分口径、逐BA日志、全部在线位姿前缀、在线已输出轨迹、离线完整64帧轨迹、BASE前端参考地图和原失败记录。

VDA和其他原始稠密预测、各方法完整地图/U状态保留在本地，LOCAL_DENSE_EVIDENCE_MANIFEST.json给出路径、字节与哈希。VDA两组frontend与所有final地图另提供pose-only派生文件。原始RGB、GT相机文件、模型权重、环境和CUDA二进制不分发。

score_cpu.py的完整重算需要INPUT_LOCK指定资产及既有GT，GT只能由独立CPU评分读取。所有方法的共同时间戳集合与实际配对间隔已导出；在线主表必须取CAUSAL_EMITTED_COMMON_KF，不能用OFFLINE_FINAL64替代。

官方推理源码和实际适配器随source_reference提供。VDA_STREAM逐窗口重置并输入全部过去图像；VDA_SINGLE每帧重置，使用相同权重和FP16预处理。缓存辅助速度不是端到端实时速度。

不要删除原one-shot标记或覆盖已有结果。任何复现使用新目录、重定位只读资产并建立新锁；不操作远程正式实验。
