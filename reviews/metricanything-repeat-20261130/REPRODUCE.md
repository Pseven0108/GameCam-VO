# 复核入口

先读FINAL_REVIEW.md和PROTOCOL.json。四个既有VIPER窗口，BASE/MA，seed44/45/46，共24条件；历史seed43不参与新增门槛。

run_schedule_repeat.py先执行首组并暂停；resource_audit/check_first_cpu.py核验首组完整轨迹与资源。--continue-after-first继续23组。第一组保护器原件和代码锁保留，RESOURCE_WAIT_REVISION记录仅在后续启动前加入资源恢复等待。科学配置和协议一致。

24条件全部封存后才运行score_repeat_cpu.py，再运行diagnose_cpu.py；resource_audit/review_all_cpu.py独立核验结果、门槛和源码锁继承链。resource_audit/report_repeat_cpu.py生成表与图。

原始ZIP包含所有成功的最终64帧轨迹、真实在线输出、完整在线前缀、地图位姿、48份轨迹CSV（若24组全成功）、BA日志、资源采样、源码与两次旧资源中断。稠密原件保留本地并有哈希清单。

不得删除one-shot标记覆盖重跑。复现需要新目录、既有只读模型/输入以及单独的CPU GT评分。缓存辅助耗时不代表端到端实时速度。没有新训练、接受/回退实现、新窗口阶段或远端研究任务。
