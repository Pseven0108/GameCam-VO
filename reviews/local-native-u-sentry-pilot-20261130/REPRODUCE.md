# 证据复核入口

先阅读FINAL_REVIEW.md和PROTOCOL.json。该包记录有限授权的本地可信历史试验，不授权重跑、扩展模块或启动远端任务。停止标记和所有已开始输出须保留。

INPUT_LOCK保护共享资产身份；INFERENCE_CODE_LOCK记录掩码生成代码；EXECUTION_CODE_LOCK记录科学轨迹执行代码与实际共享对象缓存。results含CPU/GPU准入、覆盖门槛与评分，candidate/outputs含所有已运行轨迹、原生状态、入口改权快照与逐次BA记录。predictions含同批共享对象分割、逐帧因果回溯诊断与明确可信标记。

原始RGB/GT、基础深度与FiT3D缓存、模型权重、环境二进制及凭据不分发。原始资产由输入清单和缓存收据确认，权重来源和SHA在results/SOURCE.json。恢复资产须在新目录另行建立协议，不覆盖已封存输出。

SHA256_MANIFEST.csv逐项列出完整ZIP的文件身份。公开Git树展开文本证据；大型派生NPZ/NPY保留在完整Release ZIP，EXPANDED_CONTENTS.json说明Git树省略项。不把文本目录当作全部数值数据。
