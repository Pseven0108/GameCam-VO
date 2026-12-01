本包提供完整任务代码、冻结相关上游源码、配置、日志、逐事件尺度观测、紧凑轨迹、独立评分、图表与SHA证据。
完整RGB/GT、权重、原始关键帧深度与大张量保留本地，见RAW_EVIDENCE_SHA256_INDEX.csv，不公开上传。
先在原任务目录运行verify_cpu.py；真实结果使用run_serial.py（仅获批四次，不自动重跑），run_scale_diagnostics.py等待缓存并先封存后评分。report_results.py要求全部终态通过。
运行与重现依赖被冻结的原生Linux CUDA扩展，本轮没有重编译或证明跨构建数值等价。
