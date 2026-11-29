# 复核入口

本包是四个既有开发窗口、三种子、两组，共24条完整轨迹的已完成本地实验。先阅读FINAL_REVIEW.md、PROTOCOL.json和各锁文件；SHA256_MANIFEST.csv列出完整交付文件的身份。不能删除已开始标记、覆盖已有输出或把本包当作新实验授权。

candidate/outputs包含全部轨迹、关键帧U/深度/仿射状态和逐次BA日志；feature_cache保留全部256帧AnyUp派生特征，FP32、384×45×80。第一帧smoke复用为缓存第一帧，缓存推理共256帧。两个研究组同批重跑，12对初始仿射参数相同。

原始RGB/GT、原始深度和FiT3D先验缓存、模型权重、环境二进制不分发；身份清单和缓存收据随包保存。AnyUp官方权重来源和SHA在results/ANYUP_SOURCE.json。恢复资产或新复现应在新目录建立自己的协议与锁，不改写本批已封存输出，也不向远端服务器启动任务。

CPU指标在24条GPU轨迹全部完成后计算。results/scoring内含逐种子/逐环境CSV、RPE1/15/60、UBA诊断、门槛结果与冻结评分器交叉校验。翻译单位是VIPER游戏单位，不宣称米。本批不含像素级风险校准或反馈因果消融。

公开Git树展开报告、脚本、统计、日志、源代码参考与图表。大型派生NPZ/NPY在完整Release ZIP中保留，EXPANDED_CONTENTS.json逐项列出Git树省略项及SHA，避免把Git文本视图误当作完整数值数据。
