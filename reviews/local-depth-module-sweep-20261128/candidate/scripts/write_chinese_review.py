"""Generate the Chinese final report from observed results, not selected outcomes."""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
TASK = ROOT / 'candidate'


def main():
    result = json.loads((TASK / 'evaluation_v2/RESULTS.json').read_text())
    by = {r['arm']: r for r in result['results'] if r['status'] == 'COMPLETE'}
    protect = json.loads((TASK / 'reports/PROTECTION_AFTER.json').read_text())
    labels = {
        'BASE': '原版 DROID-W（本地共同执行协议）',
        'A5': 'A5（Metric3D 原生分数＋有效 Flip 加权）',
        'UNIDEPTH': '原版＋UniDepthV2 深度替换',
        'UNIDEPTH_RANK': 'UniDepthV2＋自身预测误差排名加权',
        'UNIDEPTH_UNIFORM': 'UniDepthV2＋等总强度均匀加权',
        'SPLAT_JDSA': '原版＋联合 disparity/尺度/偏移模块',
        'A5_SPLAT_JDSA': 'A5＋联合 disparity/尺度/偏移模块',
        'HI_GRID_JDSA': '原版＋5×5 网格尺度模块',
        'A5_HI_GRID_JDSA': 'A5＋5×5 网格尺度模块',
        'VDA_SINGLE': '原版＋VDA 同权重逐帧深度',
        'VDA_STREAM': '原版＋VDA 因果时序深度',
        'VDA_TTA': 'VDA 因果时序＋自身 Flip 空间加权',
        'VDA_UNIFORM': 'VDA 因果时序＋等总强度均匀加权',
    }
    text = '''# 本地深度先验模块逐项迁移：最终评审

本轮已完成10组64帧完整轨迹，1组因本机CUDA驱动错误中断，2组依赖对照未启动；Scalix单独停在源码/权重准入。没有把所有模块堆在一起，也没有将失败项计为成功。

按用户要求，原版＋模块与A5＋模块分别保留。更换深度网络时使用新网络自己的可靠性信号，没有将Metric3D置信度冒充UniDepth/VDA的置信度，因此这两类记录为“自身可靠性变体”，不能称为原A5的严格复用。

## 共同协议与保护

数据为VIPER Train Day004，RGB1658–1721共64帧，Camera ID=RGB ID−1；640×360，stride=1，seed=43，原始K。基线提交为c3414af6047d06bafc1a6645d09f23247f3b2cdc。

本地统一采用buffer=96、单进程Tracker、预先缓存深度/FiT3D，保留原生U/UBA、初始化、最终BA及Filler；没有容量淘汰。它与服务器正式buffer=500、多进程、模型同驻运行条件不同。所有成绩仅用于本地开发筛选，不能并入TASK011E。

未连接服务器，未操作主实验，未替换生产源码、共享权重、安装的原始扩展或历史结果。新几何导出扩展独立编译，原始projective kernel正文保持不变。共享环境没有安装或替换依赖；新增模型依赖位于本任务独立目录。

## 全部运行结果

ATE单位为VIPER游戏坐标单位，不解释为米。Sim3 ATE衡量一次全局相似对齐后的轨迹形状；SE3 ATE不拟合尺度。原始路径比接近1表示总路程接近GT，但不能独立证明深度或物理尺度准确。

| 实验 | Sim3 ATE↓ | SE3 ATE↓ | 原始路径/GT | 终态 |
| --- | ---: | ---: | ---: | --- |
'''
    for r in result['results']:
        if r['status'] == 'COMPLETE':
            text += f"| {labels[r['arm']]} | {r['ate_sim3_rmse']:.6f} | {r['ate_se3_rmse']:.6f} | {r['raw_path_ratio']:.6f} | 64/64完成 |\n"
        else:
            status = 'CUDA device not ready，中断' if r['arm'] == 'VDA_STREAM' else '因上游失败未启动'
            text += f"| {labels[r['arm']]} | — | — | — | {status} |\n"
    splat_improvement = 100 * (1 - by['SPLAT_JDSA']['ate_sim3_rmse'] / by['BASE']['ate_sim3_rmse'])
    grid_improvement = 100 * (1 - by['A5_HI_GRID_JDSA']['ate_sim3_rmse'] / by['A5']['ate_sim3_rmse'])
    text += f'''
## 结果判断

1. **联合尺度/偏移是值得保留的原版增强候选。** 原版＋该模块的Sim3 ATE由{by['BASE']['ate_sim3_rmse']:.6f}降至{by['SPLAT_JDSA']['ate_sim3_rmse']:.6f}（本窗口下降{splat_improvement:.2f}%），SE3和RPE也下降。它与之前“只调尺度”的负结果属于不同方案，不能混同。
2. **与A5组合存在取舍。** A5＋尺度/偏移的Sim3 ATE改善，但SE3 ATE由{by['A5']['ate_se3_rmse']:.6f}升至{by['A5_SPLAT_JDSA']['ate_se3_rmse']:.6f}，原始路径比仅{by['A5_SPLAT_JDSA']['raw_path_ratio']:.6f}。不能将轨迹形状改善写成尺度也改善。
3. **A5＋网格尺度更均衡。** Sim3 ATE相对A5下降{grid_improvement:.2f}%，SE3也下降，原始路径比为{by['A5_HI_GRID_JDSA']['raw_path_ratio']:.6f}。该结果值得独立重复验证，尚未设为新默认。
4. **UniDepth单独替换有开发价值，自身误差排名加权没有额外收益证据。** 单独替换的Sim3 ATE为{by['UNIDEPTH']['ate_sim3_rmse']:.6f}；空间排名加权为{by['UNIDEPTH_RANK']['ate_sim3_rmse']:.6f}，均匀减弱为{by['UNIDEPTH_UNIFORM']['ate_sim3_rmse']:.6f}。两种减弱都较单独替换差，微小空间/均匀差值不足以证明空间选择有效。其predicted error是相对预测误差信号，不是已经校准的方差。
5. **VDA逐帧模式可运行，时序收益未获得评价。** 逐帧ATE为{by['VDA_SINGLE']['ate_sim3_rmse']:.6f}。因果时序版在原生相关体拼接时出现`CUDA driver error: device not ready`；最后MotionFilter收据为RGB1687/index29，不代表该帧前端已完整完成。没有完整时序轨迹，不报告时序ATE，也不认定是模型算法失败或OOM。后续两组依赖对照按合同未启动，没有自动重试、重启或修改驱动。
6. **Scalix未计为已迁移。** 本轮没有取得可核验的官方已训练预测头和权重，没有随机头替代、训练或伪造结果。详见SCALIX_ADMISSION.md。

成功组最终均保留52个关键帧；`KEYFRAME_IDS.json`及配对表显示本轮成功组关键帧ID集合相同。因此，本窗口的差异不能简单归因为“新增了更多关键帧”，也不能据此断言内部图、权重和状态完全一致。

## 迁移含义与独立性

DROID-Splat/HI-SLAM2只迁移了固定Pose下联合优化disparity与尺度参数的数学概念：每个当前RGB最多一次辅助JDSA，再进入原生DROID-W联合BA。前者估计每源帧尺度＋偏移，后者估计5×5双线性尺度网格。作者完整系统的交替调度、映射等没有复现；本轮不能称为复现作者整套系统。A5仅作用于已冻结的先验权重路径。

UniDepth和VDA替换了初始化及跟踪中的深度来源，因此估计对象是整体替换效果，不是相同BA输入下的纯直接效应。原生置信度、误差排名和Flip一致性均未通过VIPER逐像素GT校准，本轮没有像素深度准确率结论。

离线轨迹GT只在所有GPU尝试结束后用于统一评分；没有依据ATE反复调整参数或重算成功组。

## 检查与失败记录

- CPU：19项可靠性/阶段合同、13项JDSA数学、8项离线指标已知答案检查通过。
- GPU：12项几何导出数值比较、一个真实前端状态上的21项原始/全1端点比较通过原容差；不构成全部状态或Native U严格等价性证书。
- 已再次核验256份原始模型预测的身份、哈希、形状、有限正深度；模型严格加载官方参数。
- 共享受保护文件{protect['passed']}/{protect['total']}保持大小及SHA-256一致。
- BASE_001只因导入命名冲突在模型构造前失败；独立BASE_002是首个实际Tracker控制。原现场保留。
- 第一次离线评分因审计值float64与原生float32(1e−5)比较方式错误停止。4个事件仅涉及正确保持不变的被拒绝源；未发现接受的辅助更新违反下限。新评分器分别检查原生浮点下限、辅助提案下限及拒绝前后逐位一致；原评分器、失败日志和部分评分保留在`evaluation/`，最终评分在`evaluation_v2/`。没有改变算法或重跑GPU。

## 资源与开销

Tracker运行时间从tracker.run开始，包含最终BA、Filler及证据写入，但不包含预缓存深度/FiT3D推理或模型加载；不能当成完整在线系统速度。各模型原始推理独立测量，时间含数组转换、压缩和哈希，不能当成纯网络延迟。模型与BA缓冲区没有同时驻留；各进程显存峰值不能当成在线整套系统峰值。

详见MODEL_RESOURCE_SUMMARY.csv、ALL_ARM_METRICS.csv和原始运行收据。辅助JDSA记录的条件数只属于小型尺度/网格约化系统，不是完整原生Pose–Depth BA的条件数。

## 交付与停止

最终成绩：evaluation_v2/RESULTS.json和ALL_ARM_METRICS.csv；配对比较：PAIRED_COMPARISONS.csv；阶段保护：BA_STAGE_CHECKS.csv；辅助更新接受/拒绝与下限计数：JDSA_TIMELINE.csv及JDSA_ACCEPTANCE_SUMMARY.csv。完整轨迹、逐BA日志、输入配置、原始预测、源码身份、失败现场和独立实现均保留。

本轮交付本地ZIP，排除原始JPEG、权重、环境和二进制文件；源位置及哈希保留。没有GitHub发布、远端操作或自动后续实验。后续如批准，优先对“原版＋尺度/偏移”和“A5＋网格尺度”做固定协议重复，再做未参与开发的VIPER窗口验证。先修复/核验本地CUDA驱动链路后，方可另起独立Attempt补做VDA时序比较。

**最终状态：LOCAL_SCREEN_COMPLETED_WITH_BLOCKED_ARMS。** 以上收益仅来自单个Train开发窗口、单种子，不能宣称跨环境泛化、显著改进、可信物理米制尺度或正式Baseline升级。
'''
    with (TASK / 'reports/FINAL_REVIEW.md').open('x', encoding='utf-8') as file:
        file.write(text)
    print('CHINESE_REVIEW_WRITTEN', len(by), 'complete arms')


if __name__ == '__main__':
    main()
