# 复核入口

本包是四个既有开发窗口、三种子、三组，共36条完整轨迹的已完成本地实验。先阅读FINAL_REVIEW.md、PROTOCOL.json和各锁文件；SHA256_MANIFEST.csv列出完整交付文件的身份。不能删除已开始标记、覆盖已有输出或把本包当作新实验授权。

candidate/outputs包含全部轨迹、关键帧U/深度/仿射状态和逐次BA日志；feature_cache保留全部256帧DINOv3派生特征，FP32、22×40×384，按原生路径恢复到384×45×80。第一帧smoke复用为缓存第一帧，缓存推理共256帧。三个研究组同批重跑，12组三个初始仿射参数相同。

原始RGB/GT、原始深度和FiT3D先验缓存、模型权重、环境二进制不分发；身份清单和缓存收据随包保存。原始Meta权重的公开再分发渠道和SHA在results/DINOV3_SOURCE.json；许可在source_reference/DINOv3/LICENSE.md。恢复资产或新复现应在新目录建立自己的协议与锁，不改写本批已封存输出，也不向远端服务器启动任务。

CPU指标在36条GPU轨迹全部完成后计算。results/scoring内含逐种子/逐环境CSV、RPE1/15/60、UBA诊断、门槛结果与冻结评分器交叉校验。翻译单位是VIPER游戏单位，不宣称米。本批不含像素级风险校准或反馈因果消融。

公开Git树展开报告、脚本、统计、日志和源代码参考。大型派生NPZ/NPY在完整Release ZIP中保留，EXPANDED_CONTENTS.json逐项列出Git树省略项及SHA，避免把Git文本视图误当作完整数值数据。CPU_PATH_RECOVERY.json记录首次评分导入路径问题的启动环境修复；锁定代码和GPU输出保持原样。
