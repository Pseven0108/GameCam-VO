# GameCam-VO：本地模块迁移评审总索引

发布日期：2026-11-29（Asia/Shanghai）。这是独立本地开发筛选的交付索引，不声明或更改服务器正式实验的进度。

| 评审 | 报告 | 完整包 |
| --- | --- | --- |
| DROID-Splat scale-only 尺度校正 | [最终报告](https://github.com/Pseven0108/GameCam-VO/blob/0955afd64e1fcc9e7fa1ec35c4e2ea14f9592eb1/reviews/local-droid-splat-scale-pilot-20261128/FINAL_REVIEW.md) | [原始ZIP](https://github.com/Pseven0108/GameCam-VO/raw/0955afd64e1fcc9e7fa1ec35c4e2ea14f9592eb1/review-packages/GAMECAM_LOCAL_DROID_SPLAT_SCALE_PILOT_REVIEW.zip) |
| MP-SfM Cauchy 鲁棒约束 | [最终报告](https://github.com/Pseven0108/GameCam-VO/blob/ff06ae1aaac4664cc853cb708d99b79b31885606/reviews/local-mpsfm-robust-depth-pilot-20261128/FINAL_REVIEW.md) | [原始ZIP](https://github.com/Pseven0108/GameCam-VO/raw/ff06ae1aaac4664cc853cb708d99b79b31885606/review-packages/GAMECAM_LOCAL_MPSFM_ROBUST_PILOT_REVIEW.zip) |
| MP-SfM cross-view consistency | [最终报告](reviews/local-mpsfm-consistency-pilot-20261128/FINAL_REVIEW.md) | [原始ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-depth-module-reviews-20261129/GAMECAM_LOCAL_MPSFM_CONSISTENCY_PILOT_REVIEW.zip) |
| UniDepthV2 / joint disparity-scale-shift / HI-SLAM2 grid / VDA | [最终报告](reviews/local-depth-module-sweep-20261128/FINAL_REVIEW.md) | [原始ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-depth-module-reviews-20261129/GAMECAM_LOCAL_MODULE_SWEEP_REVIEW.zip) |

## 最新总评审覆盖范围

- UniDepthV2：原版＋深度替换、自身误差排名加权、等总强度均匀加权。
- DROID-Splat 概念：联合 disparity/尺度/偏移；原版＋模块、A5＋模块。这与早期 scale-only 是不同候选。
- HI-SLAM2 概念：5×5 网格尺度；原版＋模块、A5＋模块。
- Video Depth Anything：逐帧完整运行；因果时序 Tracker 中断；其余两组依赖对照未启动。
- Scalix：仅来源/权重准入受阻，未计为完成迁移。

最新一轮共10组64帧轨迹完成，1组运行中断，2组未启动。所有单窗口、单种子结果只用于开发筛选，不能混入服务器 TASK011E，不构成完整作者系统复现或跨环境改进证书。

每个新评审目录的 PUBLICATION_NOTE.md 说明展开文件与完整包的区别。未改写任何历史报告。原始 ZIP、内部清单、失败现场和最终评分均保留；最终多模块成绩以 evaluation_v2 为准。


## 2026-11-29：A5＋网格尺度＋整帧偏移

[完整评审](reviews/local-a5-grid-shift-pilot-20261129/candidate/FINAL_REVIEW.md) · [完整原始ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-a5-grid-shift-pilot-20261129/GAMECAM_LOCAL_A5_GRID_SHIFT_PILOT_REVIEW.zip)

新增一次64帧本地运行，历史对照复用。Sim3 ATE=0.470898，SE3 ATE=3.124910，路径/GT=0.860981。相对A5＋网格，形状改善但尺度收缩，暂不推广；未操作服务器实验。


## 2026-11-29：两个候选的12次配对重复验证

[完整报告](reviews/local-depth-candidate-repeats-20261129/FINAL_REVIEW.md) · [完整原始ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-depth-candidate-repeats-20261129/GAMECAM_LOCAL_DEPTH_CANDIDATE_REPEATS_REVIEW.zip)

计划四组×Seed43/44/45。实际4次完整成功、1次CUDA错误停止、7次未启动，0次重试。三种子重复性尚未建立；历史成绩不填补缺失。一项Train开发窗口，不接触服务器实验。


## 2026-11-29：深度先验重复实验故障诊断与恢复

[固定阶段报告](reviews/local-depth-candidate-recovery-20261129/FINAL_REVIEW.md) · [完整原始评审ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-depth-candidate-recovery-20261129/GAMECAM_LOCAL_DEPTH_CANDIDATE_RECOVERY_REVIEW.zip)

保留之前4条成功轨迹，补齐8个条件：12/12条件完成，15次总尝试，3次失败现场保留。WSL显存映射/驻留问题通过进程级缓存管理绕行。算法参数未变；资源策略差异如实列出，不能据此宣称统一运行环境的严格重复性。


## 2026-11-29：冻结深度先验候选三环境新窗口验证

[固定阶段报告](reviews/local-depth-cross-window-20261129/FINAL_REVIEW.md) · [完整原始评审ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-depth-cross-window-20261129/GAMECAM_LOCAL_DEPTH_CROSS_WINDOW_REVIEW.zip)

Night/Rain/Snow三个Train新窗口，四方案×三种子，36/36完整完成；同一有界显存策略。两个候选均未通过形状＋尺度联合筛选，不晋升Baseline。全部逐种子配对结果保留，不称最终盲测。


## 2026-11-29：A5＋固定Pose JDSA，2×2尺度网格验证

[固定阶段报告](reviews/local-jdsa-grid2x2-20261129/FINAL_REVIEW.md) · [完整原始评审ZIP](https://github.com/Pseven0108/GameCam-VO/releases/download/local-jdsa-grid2x2-20261129/GAMECAM_LOCAL_JDSA_GRID2X2_REVIEW.zip)

仅将5×5网格改为2×2；四个既有64帧窗口×三个种子，12/12新增完成，复用36条原版/A5/5×5对照。不作为通用改进晋升Baseline；保留全部正负结果，按窗口判断网格缩减的作用。
