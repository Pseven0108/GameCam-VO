# 复核入口

先读FINAL_REVIEW.md、PROTOCOL.json和ENGINEERING_REVISION.json。

正式统计8个实验条件：四窗口×BASE/MA×seed43。R1 Day BASE完整封存后原样复用，R2七组完成；R1另有一次在跟踪前触发的缓存登记表KeyError，日志与原代码保留。

运行入口run_remaining_r2.py；官方推理薄适配predict_metricanything.py；评分score_cpu.py；报告与16份CSV导出report_metricanything.py。reference_unexecuted保存继承而未执行的旧模板，不能把其中MoGe描述当作本轮方法。

原始ZIP包含8份64帧最终轨迹、8份真实在线输出、完整在线前缀、各地图全部位姿、16份CSV、逐次BA日志及数据审计。完整稠密地图/U与深度原件保留本地，详见LOCAL_DENSE_EVIDENCE_MANIFEST.json。

GT仅在轨迹全部封存后的CPU评分读取；无GT文件分发。Sim3、SE3与原始RPE分开解释。不得删除one-shot标记覆盖重跑；复现应采用新目录与新锁。

本地单种子64帧窗口开发结果；缓存辅助运行速度不是端到端实时指标。远端A5科研任务未接入本轮流程。
