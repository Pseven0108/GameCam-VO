# 复核入口

这是一次已完成的本地开发实验，全部原始输出和工程预检失败均已保留。不要直接覆盖已有输出或删除 SCHEDULE_START.json 来续跑。

CPU 复核先阅读 PROTOCOL.json、INPUT_LOCK.json、EXECUTION_CODE_LOCK.json，再核验 SHA256_MANIFEST.csv。scores.csv 是本轮四组完整轨迹的主表，单位为 VIPER 游戏单位。source_reference/frozen_metrics 中提供冻结评估器源代码。

模型/跟踪使用的原始 RGB、GT、深度/特征缓存、预训练权重和环境二进制不分发；身份和缓存收据随包提供。任何新的复现应在新目录恢复这些只读资产后，按自己的执行授权另建计划，不能复用本包的已开始调度标记或向原服务器发起任务。

LEAP 的原始派生预测在 predictions/leap。Pi3 前32张复用图在 predictions/pi3_reused，后32张在 predictions/pi3；保留的收据仍记录实际运行时的原始绝对路径。重新定位资产需要更新新运行目录的路径和锁，不能冒充原始运行。

candidate/outputs 每组的 trajectory.npz 是64帧相机到世界变换；frontend_state/keyframe_state 是关键帧状态，U 在原生优化中会反馈变化。BA_CALLS.jsonl 记录精确干预阶段。gate_samples 是预先固定调用时刻的输入快照，非按GT挑选。

CPU 24项合同检查和 GPU 9项合成公式检查不等于三种子轨迹验证。单窗口、单种子与离线未来上下文限制见 FINAL_REVIEW.md。
