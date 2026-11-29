# 复核说明

先读 FINAL_REVIEW.md、PROTOCOL.json、revision_note.json，再核验 SHA256_MANIFEST.csv。

四种方案的在线已输出关键帧、所有前缀位姿、前端结束地图、Final BA 地图、完整64帧离线轨迹、逐BA调用及全部标量尺度观测随包提供。每组另提供一个中间事件的完整深度观测快照，可独立重算几何支持和尺度。其余逐事件稠密观测快照保留在原实验目录，LOCAL_DENSE_EVIDENCE_MANIFEST.json 记录原路径、大小和SHA256；它们未被删除，也不在本评审ZIP中。

原始RGB、逐像素/相机GT数据、模型权重、缓存、环境与CUDA二进制不分发。source_reference 提供实际复用源文件和资产收据。新运行必须重定位只读资产、另建输出和锁，不能删除原调度标记后冒充续跑。

GT仅用于 diagnose_cpu.py 与 score_cpu.py，在线主结果必须取 CAUSAL_EMITTED_COMMON_KF，不能用OFFLINE_FINAL64替代。共享尺度/时变尺度均在真实原生跟踪BA调用中接入，深度推理使用已缓存单图结果，端到端实时性未验证。
