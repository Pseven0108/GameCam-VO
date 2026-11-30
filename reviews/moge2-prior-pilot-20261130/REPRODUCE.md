# 复核说明

先读 FINAL_REVIEW.md 和 PROTOCOL.json。BASE 是完整原生 Metric3D；BASE_COMMON 与 MOGE_COMMON 使用逐像素完全相同的共同有效区域。MoGe 的 mask 只是有效几何掩码。

原始未掩码深度、官方掩码深度、掩码和派生输入，以及完整地图/U 状态保留本地，身份见 LOCAL_DENSE_EVIDENCE_MANIFEST.json。原始 ZIP 包含所有轨迹、在线前缀、BASE 前端地图、其他地图的位姿派生文件、代码、逐 BA 日志、评分与审计。Git 树展开文本；二进制证据包含在 ZIP。

原始 RGB、GT 相机文件、模型权重、环境与 CUDA 二进制不分发。原件不覆写。复算需要 INPUT_LOCK 中的只读资产与单独 CPU GT 评分。复现必须新目录和新锁，不能删除 one-shot 标记重跑。

CAUSAL_EMITTED_COMMON_KF 是在线主指标；OFFLINE_FINAL64 包含 Final BA/Filler，必须单独解释。深度预测与跟踪分开运行，缓存辅助耗时不是端到端实时速度。仅本地单种子开发实验。
