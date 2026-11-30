# 复核入口

这是CPU审查，不是新的SLAM运行。先读FINAL_REVIEW.md、PROTOCOL.json和NEXT_BA_REPLAY_CONTRACT.md。

results/CASES.csv和POLICY_ACTIONS.csv只含派生运动充分统计A=v.v、B=v.g、C=g.g、建议尺度及标量评分；可直接复算E(s)=A*s*s-2*B*s+C。replay_checks.py不需要原始图像、GT相机文件、模型权重或GPU，即可核对1726个动作。GT依赖的上界和初始校准策略均有DIAGNOSTIC标签。

完整原始前缀重建需要INPUT_LOCK.json所列的既有本地只读资产，数据和缓存不随包分发。source_reference包含实际复用的观测、状态和指标源代码。复现应使用新目录，不覆盖封存结果。

NEXT_RETAINED_OUTPUT仅检验过去观测对原版下一次输出残差的标量指导能力；s*v不等同于真实UBA更新。本审查未执行原生同初态反事实BA，也未选定可部署门控或步长。
