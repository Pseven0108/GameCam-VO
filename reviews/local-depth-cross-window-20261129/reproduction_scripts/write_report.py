"""Report each environment including failures; never select by favorable scores."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"


def main():
    p=json.loads((TASK/"configs/PROTOCOL.json").read_text(encoding="utf-8"))
    r=json.loads((TASK/"evaluation/final/RESULTS.json").read_text(encoding="utf-8"))
    v=json.loads((TASK/"reports/INDEPENDENT_METRIC_VALIDATION.json").read_text(encoding="utf-8"))
    if not v["all_pass"]:raise RuntimeError("Independent validation incomplete")
    summary=list(csv.DictReader((TASK/"evaluation/final/WINDOW_ARM_SUMMARY.csv").open(encoding="utf-8-sig")))
    by={(x["window"],x["arm"]):x for x in summary}
    labels={"BASE":"原版DROID-W","A5":"A5","SPLAT_JDSA":"原版＋联合尺度/偏移","A5_HI_GRID_JDSA":"A5＋网格尺度"}
    lines=["# 冻结深度先验候选：三环境新窗口验证", "", "2026-11-29，Asia/Shanghai。", "",
           "**工程执行通过；两个候选均未通过本轮跨窗口的形状＋尺度联合筛选，不晋升Baseline，不自动叠加或扩展模块。**", "",
           f"计划36项；实际完成轨迹{r['complete']}项，可评分{r['scored']}项，原生初始化失败{r['algorithm_failure']}项，不可评分{r['unscorable']}项。所有36个计划条件均保留在账本中，未更换窗口或调参重跑。", "",
           "本轮只验证已冻结候选的跨窗口表现，不开发新模块，不替换生产Baseline。所有运行都使用同一套有界普通显存缓存策略，修正上一轮缓存策略不一致的限制。", "",
           "## 输入与独立性", "", "| 环境 | Train序列 | 原始RGB范围 | 选择方式 |", "| --- | --- | --- | --- |"]
    for w in p["windows"]:lines.append(f"| {w['environment']} | {w['sequence']} | {w['rgb_start']}–{w['rgb_end']} | 合格序列ID排序＋时间中点 |")
    lines += ["", "这三个窗口均不同于用于候选开发的Train Day004 RGB1658–1721。选择只使用RGB数量、连续性和标定可用性，没有查阅候选误差或GT运动量。排除了已知早期Pilot使用的004/008/009/030/032/033序列。历史Baseline暴露未做穷尽排除，因此称为候选的新窗口验证，不称最终盲测。", "",
              "192张原始JPEG来自本地既有官方ZIP，逐成员CRC及完整解码通过，无网络数据下载。原始1920×1080保留；相同半像素内参缩放至640×360、不裁剪、stride1。Camera=RGB−1与OpenGL→OpenCV转换沿用冻结合同。GT只在CPU离线评分读取，推理代码不读取GT。", "",
              "## 逐环境三种子结果", "", "表中均值仅基于可评分成功轨迹，n同时列出；失败不填写0误差。平移为VIPER游戏坐标单位，没有物理米制结论。", "",
              "| 环境 | 方案 | 可评分/计划 | Sim3 ATE均值 | SE3 ATE均值 | 原始路径/GT | RPE15平移 |", "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for w in p["windows"]:
        for arm in p["arms"]:
            s=by.get((w["window"],arm))
            if s:lines.append(f"| {w['environment']} | {labels[arm]} | {s['n_scored']}/3 | {float(s['ate_sim3_rmse_mean']):.6f} | {float(s['ate_se3_rmse_mean']):.6f} | {float(s['raw_path_ratio_mean']):.6f} | {float(s['rpe15_translation_rmse_mean']):.6f} |")
            else:lines.append(f"| {w['environment']} | {labels[arm]} | 0/3 | 缺失 | 缺失 | 缺失 | 缺失 |")
    lines += ["", "## 配对结果：先种子，再窗口", "", "| 环境 | 候选 / 对照 | 有效配对 | Sim3改善种子 | 平均配对Sim3变化 | SE3差 | 绝对对数尺度误差差 |", "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for s in r["window_comparisons"]:
        pct=f"{s['mean_percent_sim3']:.2f}%" if s["mean_percent_sim3"] is not None else "不可计算"
        lines.append(f"| {s['environment']} | {labels[s['candidate']]} / {labels[s['reference']]} | {s['n_paired']}/3 | {s['shape_wins']} | {pct} | {s['mean_delta_se3']:.6f} | {s['mean_delta_scale_log_error']:.6f} |")
    lines += ["", "误差差值为候选减对照；负值表示改善。百分比为逐种子配对百分比的平均，不是两个总均值相除。RPE使用整条轨迹唯一的全局Sim3尺度，不对区段重新拟合尺度。原始16/32帧位移比另表保存。", "",
              "## 研究判断", ""]
    for candidate,reference in p["pairs"]:
        group=[s for s in r["window_comparisons"] if s["candidate"]==candidate and s["n_paired"]==3]
        wins=sum(s["mean_delta_sim3"]<0 for s in group);both=sum(s["descriptive_shape_scale_screen"] for s in group)
        lines.append(f"- **{labels[candidate]}**：在{len(group)}个完整配对环境中，{wins}个环境平均Sim3下降；{both}个环境同时满足形状改善、SE3不增加和绝对对数路径尺度误差不增加的描述性筛选。只按实际环境报告，不把其他环境失败或退化排除。")
        bad=[s["environment"] for s in group if not s["descriptive_shape_scale_screen"]]
        if bad:lines.append("  需要保留的限制环境："+"、".join(bad)+"。")
    lines += ["", "### 本轮最关键的负向证据", "",
              "- **Night：局部校正没有稳定改善轨迹形状。** A5＋网格相对A5的三个种子Sim3全部变差，逐种子配对平均约+26.35%；RPE15平移也从均值25.5793升至32.7507。总路径比从0.1259升至0.1938、SE3略降，只能说明部分尺度压缩减轻，不能抵消形状退化；输出仍严重短于GT。", 
              "- **Night：联合尺度/偏移不能只看改善种子票数。** 虽有2/3种子Sim3下降，但平均差为正，平均配对相对变化约+8.42%；一个不利重复足以使均值退化。所有种子均保留，不能挑选较好的两次。", 
              "- **Rain：Sim3会掩盖输出尺度进一步压缩。** 联合尺度/偏移的Sim3均值从1.8948微降至1.8808，但SE3从3.3421升至7.6198，原始路径比从0.7577降至0.4230。该结果不支持作为可靠的尺度增强模块。", 
              "- **Snow：形状改善幅度很小，且没有联合尺度收益。** 原版Sim3本已约0.0247；两个候选带来的绝对降幅都小于0.001游戏单位。SE3和绝对对数路径尺度误差均有所增加，不能仅凭约3%的相对Sim3下降宣称综合改进。", "",
              "上述数值是这一批冻结窗口的直接观察，不扩展为对所有VIPER窗口或完整论文系统的普遍否定。它们足以阻止当前候选直接晋升，也说明Day004的正向筛选结果不能外推。", "",
              "### 下一步建议（未执行）", "",
              "封存两个候选为有条件探索版本，保留原版与A5对照。优先利用本轮已保存的Night/Rain阶段状态和16/32帧区段表，区分局部先验校正、原生Final BA和Filler各自产生的尺度/形状变化；先查证失败机制，再决定是否设计受控改进。当前不调参数、不追加GPU重跑、不继续堆模块，也不直接用更多相同窗口重复来包装稳定性。"]
    lines += ["", "三个窗口是三个跨场景单位，种子仅提供每个窗口内重复。没有把9个种子、像素或BA事件当作9个独立场景。跨窗口总结采用ATE/GT路径长度的归一化误差差值，避免直接混合不同运动长度的原始ATE。小样本区间仅描述这三个窗口，不证明跨数据集泛化。", "",
              "需要将本轮与上一轮Day004并列阅读：本轮不重算、不覆盖历史Day004，不将其混入新的独立验证统计。只有全环境形状、尺度、完成率和开销联合支持时，才有依据申请更大验证，不能仅凭最好的一张轨迹图晋升模块。", "",
              "## 统一运行与保护", "", "冻结DROID-W c3414af6047d06bafc1a6645d09f23247f3b2cdc、同一权重、gamma_depth=0.01、buffer96、原生初始化/U/UBA、Final BA 7＋12和Filler均保留。模块数学源码与已封存候选逐字节一致，只调整窗口读取和输出身份。没有重新编译扩展或安装依赖。", "",
              "所有缓存及Tracker进程均使用expandable_segments=False、garbage_collection_threshold=0.7、max_split_size_mb=128与80%分配器缓存预算。该预算不修改深度先验权重。离线缓存保持native autocast、CPU预处理和既有本地SDPA后端，不能等同于远端cu118数值复现。每窗口一份Metric3D Native/Flip和FiT3D缓存，被所有条件共用，真实前向不消耗RNG的检查保留。", "",
              f"58项CPU检查通过；{v['checks']}项独立ATE/路径/RPE复算通过；{r['protected_files_unchanged']}个历史保护文件保持SHA与大小一致，{v['frozen_inputs_unchanged']}个实际运行输入未变。运行时新增驻留警告总数：{r['new_residency_warnings']}，逐项记录没有被省略。没有连接或操作远端服务器。", "",
              "这里的原版对照指项目已冻结的R2配置，包含gamma_depth=0.01；不是将官方公开默认YAML与本轮候选混合比较。两个候选是论文机制的局部迁移版本，不是完整DROID-Splat或HI-SLAM2系统复现。轨迹改善也不等于逐像素Metric3D深度准确性已被证明。", "",
              "## 交付与停止", "", "原始日志、共享缓存收据、每项配置/种子、轨迹、关键帧、辅助JDSA NPZ、所有失败现场和逐项身份核验随完整评审ZIP提供。原始RGB/GT、网络权重、先验缓存文件及编译二进制不公开上传，身份保留在输入清单。", "",
              "本轮完成后停止，不增加种子或窗口，不叠加新模块，不修改生产Baseline。", "", "![跨窗口比较](candidate/evaluation/final/CROSS_WINDOW_COMPARISON.png)", ""]
    with (ROOT/"FINAL_REVIEW.md").open("x",encoding="utf-8") as f:f.write("\n".join(lines))
    decision=dict(status="COMPLETED_CROSS_WINDOW_SCREEN",planned=36,complete=r["complete"],scored=r["scored"],algorithm_failure=r["algorithm_failure"],
                  independent_checks=v["checks"],uniform_memory_policy=True,window_level_evidence=r["scene_level"],
                  research_decision="NEITHER_CANDIDATE_PASSES_JOINT_SHAPE_SCALE_SCREEN_ON_NEW_WINDOWS",
                  baseline_promotion=False,next_stage_authorized=False,server_connections=0)
    with (TASK/"reports/FINAL_DECISION.json").open("x",encoding="utf-8") as f:json.dump(decision,f,ensure_ascii=False,indent=2)
    print(json.dumps(decision,ensure_ascii=False,indent=2))


if __name__=="__main__":main()
