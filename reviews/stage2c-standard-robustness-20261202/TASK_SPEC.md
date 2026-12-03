请在 DROID-W / GameCam-VO 工程上启动 **Stage 2C Standard Robustness Evaluation（标准稳健档 16 序列 × 3 种子）**。当前远端 RTX 3090（24GB）处于 `KEEP_REMOTE_ONLINE` 待命状态。

### 0. 强制纪律（继承 Stage 2B-v4，不可松动）
- **电源策略**：全程保持 `KEEP_REMOTE_ONLINE`，任何情况下不得关机、重启或销毁实例，结束后核验并写入 `POWER_POLICY_FINAL_CHECK.json`。
- **零 CUDA / 在线 / U/W 改动**：完全冻结 `STAGE2B_V4_ROUTE2_CANARY_20261202` 的唯一晋级方案 **`R2v4_M3D_SafeP1_Free12Gauge`** 与父基线 **`M3D_FocalFix`**，纯 Python 仅替换 `SLAM.backend`（Pass 1: 7 步 `metric_depth_reg=True, gamma=min(orig, 0.005)`, `CleanStatic(agree_log_thresh=1.25)`; Pass 2: 12 步 `metric_depth_reg=False, gamma=0.0`; 相似尺度恢复 `clamp(0.05, 20.0)`；`finally` 完整恢复），绝不替换在线 `DepthVideo.ba` 或 `droid_backends.ba`，仅在 Final BA 内保留只读 `sys.setprofile` 审计并恢复。`111` 个冻结源码与两枚 CUDA 扩展前后 SHA256 必须全等，保持 `GAMECAM_SINGLE_PROCESS_TRACKING=1`。
- **严格流式回传防爆盘 + 先封存后评分**：远端 `/root` 空闲仅约 3.5 GB，必须 **“跑完 1 次 -> 立即回传本地 D 盘 -> 逐文件校验 `DELIVERY_VERIFIED.json` -> 删除远端该次 scratch 输出”**，启动前确认本地目标盘剩余 `>= 40 GB`、远端数据盘与 `/root` 安全余量充足。全部运行完成并执行总 `PRE_GT_SEAL` 前，严禁任何进程读取 GT 轨迹或提前查看/适配评分脚本。

### 1. Stage 2C 精确实验矩阵（16 序列 × 3 种子 [43, 44, 45] = 48 对匹配）
对比两方法（严格同序列同种子同配置同 RGB 配对）：
- **Parent**: `M3D_FocalFix`
- **Candidate**: `R2v4_M3D_SafeP1_Free12Gauge`

精确 16 序列清单与来源（本地已知路径先做只读入场核验 `DATA_ADMISSION` & `INPUTS_FROZEN`，不读 GT 位姿数值）：
1. **Realworld 7 序列**（`tracking.buffer = 560`；`gamma_depth` 按各自原生配置：`downtown1/3 = 0.01`，TUM/Bonn `= 0.001`）：
   - 原 Canary 已跑（4）：`downtown1`、`downtown3`、`bonn_crowd`、`walking_xyz`
   - 新增 Realworld（3）：`bonn_balloon`（`rgbd_bonn_balloon.zip`，config `bonn_balloon.yaml` + `buffer=560`）、`sitting_static`（`rgbd_dataset_freiburg3_sitting_static.tgz`，对齐 `REALWORLD_7SEQ` 所用配置 + `buffer=560`）、`walking_halfsphere`（`rgbd_dataset_freiburg3_walking_halfsphere.tgz`，`freiburg3_walking_halfsphere.yaml` + `buffer=560`）
2. **其余 5 条 DROID-W 样本外长序列**（`D:\aaa\GameCam-VO\datasets\DROID-W\archives\DROID-W.zip` 内，原生 config `downtown2/4/5/6/7.yaml`，`gamma_depth = 0.01`）：
   - `downtown2`（2200 帧）、`downtown4`（1794 帧）、`downtown5`（2157 帧）、`downtown6`（1900 帧）、`downtown7`（1900 帧）
   - **关键工程防崩溃设置**：因 `downtown2/5` 超过 2,100 帧，按照固定 `560` 缓冲区 + 16 槽位 Filler 极易触发 `IndexError`，对 `downtown2/4/5/6/7` **两臂均统一设置 `tracking.buffer = 900`**（先用单次 smoke 验证 `peak_gpu_used_mib` 远小于 24 GB），保证两臂设置完全一致且不修改 `downtown1/3` 的历史 `560` 一致性。
3. **原 4 条 VIPER**（`buffer = 96`, `gamma_depth = 0.01`）：
   - `train_004_01658-01721` (Day004), `train_010_00245-00308` (Night010), `train_031_00042-00105` (Rain031), `train_034_00956-01019` (Snow034)

**资产复用与实际执行次数（共 80 次新运行 + 16 次复用验证 = 96 条全矩阵）**：
- **复用（`seed = 43` 的原 8 条 Canary，共 16 次）**：按文件字节/SHA256 严格验证并引用 `STAGE2A_BA_PRIOR_CANARY_20261202/received/*__M3D_FocalFix__s43*`（8 次 Parent）与 `STAGE2B_V4_ROUTE2_CANARY_20261202/received/*__R2v4_M3D_SafeP1_Free12Gauge__s43*`（8 次 Candidate）。（若任何历史引用哈希不完整则自动补跑，不允许缺项）。
- **新跑 GPU 运行（共 80 次）**：
  - 新增 8 序列（`bonn_balloon`, `sitting_static`, `walking_halfsphere`, `downtown2/4/5/6/7`）× `[43, 44, 45]` × `2 arms` = **48 次**
  - 原 8 Canary × `[44, 45]` × `2 arms` = **32 次**
- **种子隔离**：每次运行必须将 `cfg['setup_seed'] = seed` 与环境变量 `PYTHONHASHSEED = str(seed)` 及运行名 `{seq}__{arm}__s{seed}_{attempt}` 严格写入配置与审计；若发现 Stage 2B-v4 代码中存在硬编码 `43`（如 `run_one_remote.py` / `PREREGISTRATION.json`），必须参数化并在 CPU 测试中验证 `seed ∈ {43,44,45}` 正确传递。
- **执行顺序与中断安全**：支持从已回传并验证 `DELIVERY_VERIFIED.json` 的运行目录断点续跑（`resume`），建议按 **Smoke（先跑 `downtown2` `s43` 双臂各 1 次验证 `buffer=900` 显存/时间正常 + `sitting_static` 1 次） -> 新增 8 序列 `s43` -> 全部 `s44` -> 全部 `s45`** 推进，防止长序列尾部报错浪费整轮时间。

### 2. GPU 前检查与预注册门禁（写入 `PREREGISTRATION.json`）
- 冻结所有输入包到远端后做本地 + 远端 CPU 全套检查（包含 `SafeP1_Free12Gauge` v4 原有 16/17 项、多 seed 参数传递、以及 `downtown2/4/5/6/7` 干跑配置检查，不初始化 CUDA，不读 GT）并生成 `PRE_GPU_CODE_SEAL.json`。
- **预注册 Stage 2C 评判口径**（分 3 层汇报，真实序列单位 `m`，VIPER 单位 `game units`，绝不跨单位混合平均）：
  - **统计层级**：分别统计 **(A) Canary 8 序列 × 3 种子 (24 对)**、**(B) 未见样本外 Real 8 序列 × 3 种子 (24 对)**、**(C) 全量 16 序列 × 3 种子 (48 对)**；报告每条序列的 `3-seed mean / std / median / worst` 及相对配对 `M3D_FocalFix(同 seed)` 的配对变化。
  - **Real 12 序列主门禁（3 种子稳健判定）**：
    1. 全部实景 36 对跑通、100% 帧覆盖、硬件/调用遥测全过；
    2. 12 条实景序列的 **3-seed 均值** `SE3 ATE` 均不大于配对 `M3D_FocalFix`（即 `12/12` 实景均值胜出或持平），且所有 36 次单次配对无 `> 5%` `SE3` 退化；原 4 条 Canary 在 3-seed 均值与最坏种子均守住绝对上限（`bonn_crowd <= 0.024`, `walking_xyz <= 0.024`, `downtown1 <= 0.45`, `downtown3 <= 0.32`）；
    3. 12 条实景序列的 **3-seed 均值** `Sim3 / Parent <= 1.05`，且所有 36 次单次配对 `Sim3 / Parent <= 1.10`。
  - **VIPER 4 序列锚定门槛**：
    - `Snow034` 与 `Night010` 全部 `6/6` 运行（3 种子）的 `final_pre_disp_ratio ∈ [0.85, 1.15]`；`Day004`/`Rain031`/`Snow034` 3-seed 均值与单次 `SE3` 退化 `<= 5%`；`Night010` 明确单列汇报（`SE3/Sim3/alignment_scale/raw_path_ratio`），保持“夜景几何能力未解”的诚实边界。

### 3. 全量封存、独立评分与交付物
1. 全部 80 次新运行完成后检查 96 条完整审计与 SHA256，执行全矩阵 **`PRE_GT_SEAL`**（封存全部 96 条运行产物与遥测）。
2. 封存后再加载 GT 评分（注意正确匹配 `DROID-W` 的 `traj_gt_fastlivo.txt` (`downtown1/2`) 与 `traj_gt.txt` (`downtown3/4/5/6/7`)，以及 TUM/Bonn/VIPER 各自 GT，复用历史评分器 AST 不放宽门槛），生成三阶段（`online_keyframes`, `final_keyframes`, `final_full`）、两支持（`OWN_OUTPUT_SUPPORT`, `PAIRWISE_INTERSECTION`）、全 RPE、多种子统计表（mean/std/min/max/胜率）及对比图表。
3. 确认 `POWER_POLICY_FINAL_CHECK.json` 保持远端在线，最后输出完整评审目录（`FINAL_REVIEW.md`、精简 `review-package.zip` 及 GitHub 评审链接；注意 96 次输出体积较大，`review-package.zip` 只需打包报告、表格、图表、遥测、门禁与代码审计文件，无需打入笨重 `.npz`）。