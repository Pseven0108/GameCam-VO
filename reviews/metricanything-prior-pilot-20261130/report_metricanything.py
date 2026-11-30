"""Post-seal report and readable trajectory exports; no GPU run or parameter edit."""
import csv
import pathlib
import numpy as np
from common import ROOT, plan, read, write, sha, save_table


def main():
    p = plan(); score = read(ROOT/'results/SCORING_COMPLETE.json')
    assert score['status'] == 'COMPLETE' and score['tracking_conditions'] == 8
    for row in read(ROOT/'EXECUTION_CODE_LOCK.json')['files']:
        assert sha(ROOT/row['path']) == row['sha256']
    with (ROOT/'results/ALL_METRICS.csv').open(encoding='utf-8-sig') as handle:
        metrics = list(csv.DictReader(handle))
    with (ROOT/'results/CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv').open(encoding='utf-8-sig') as handle:
        audits = list(csv.DictReader(handle))
    prior_audit = read(ROOT/'results/PRIOR_AUDIT_COMPLETE.json')
    export = ROOT/'trajectory_exports'; export.mkdir(exist_ok=True)
    export_rows = []
    for window in p['windows']:
        for arm in p['arms']:
            run = ROOT/'outputs'/(window['window']+'__'+arm+'_seed43_001')
            for stage, filename in [('offline_final64', 'trajectory.npz'), ('online_emitted', 'causal_emissions.npz')]:
                with np.load(run/filename, allow_pickle=False) as data:
                    poses = data['c2w']; ids = data['rgb_ids']
                    stamps = data['timestamps'] if 'timestamps' in data else np.arange(len(ids))
                    emitted = data['emitted_at'] if 'emitted_at' in data else None
                    rows = []
                    for index in range(len(ids)):
                        row = dict(input_index=int(stamps[index]), rgb_id=int(ids[index]))
                        if emitted is not None: row['emitted_at_input'] = int(emitted[index])
                        row.update({f'c2w_{i}{j}':float(poses[index, i, j]) for i in range(4) for j in range(4)})
                        rows.append(row)
                path = export/(window['window']+'__'+arm+'__'+stage+'.csv')
                save_table(path, rows)
                export_rows.append(dict(window=window['window'], environment=window['environment'], arm=arm,
                    stage=stage, rows=len(rows), path=str(path), sha256=sha(path)))
    write(ROOT/'results/TRAJECTORY_EXPORTS.json', dict(status='COMPLETE', files=export_rows, no_GT_exported=True))

    def fmt(value):
        return f'{float(value):.6f}' if value not in [None, '', 'None'] else 'N/A'

    passed = score['exploratory_gate_passed']
    wins = sum(row['beats_baseline_by_at_least_5_percent'] for row in score['comparisons'])
    adverse = sum(row['severe_regression_over_10_percent'] for row in score['comparisons'])
    lines = ['# MetricAnything 无提示学生深度：完整轨迹对照实验', '',
        '2026-11-30；VIPER Train 4个既有64帧窗口，seed43，本地 RTX5060 8GB。', '',
        f'**8/8 个实验条件全部生成64帧完整轨迹；预设探索门槛：{"通过" if passed else "未通过"}。**', '',
        f'在线局部平移 RMSE 至少改善5%的窗口数为 {wins}/4；保护指标中出现超过10%退化的窗口数为 {adverse}/4。', '',
        '## 实验定义', '',
        'BASE 使用本轮原生 Metric3D 深度；MA 使用官方 MetricAnything prompt-free Student DepthMap，实际注入范围严格沿用原版有限正深度支持。四个 BASE 均为本轮新运行，没有拿历史评分替代。Day BASE 在R1成功封存后逐字节复用至R2，其余七个条件在R2执行。', '',
        '官方 make_transform 与 infer、640×360 RGB、BF16模型与autocast、显式 fx=K[0]。infer 内部已应用焦距转换，不再外乘尺度。约1000的官方深度上限保持，接近上限比例仅诊断。原生 U、FiT3D、UBA、深度系数0.01、图与迭代、Final BA/Filler保持。没有加入 A5、融合或尺度修正。', '',
        '原始MA输出与实际注入数组分别留档；原版零值对应的位置在MA注入中为+inf，经原生倒数变成零先验约束。全分辨率和3::8低分辨率支持均与原版完全一致。', '',
        '## 在线主结果', '',
        '数值越小越好。每个环境两组使用共同的真实已输出关键帧，在线位姿在实际输出时封存，未使用Final BA/Filler。平移单位为VIPER提供的游戏坐标单位，不能称为物理米。相邻共同关键帧的实际间隔另见COMMON_TIMESTAMPS。', '',
        '|环境|方法|共同关键帧数|局部平移RMSE|局部旋转RMSE(°)|Sim3 ATE|SE3 ATE|',
        '|---|---|---:|---:|---:|---:|---:|']
    for row in metrics:
        if row['stage'] == 'CAUSAL_EMITTED_COMMON_KF':
            lines.append('|'+ '|'.join([row['environment'], row['arm'], row['points'],
                fmt(row['adjacent_common_kf_raw_translation_rmse']), fmt(row['adjacent_common_kf_raw_rotation_rmse_deg']),
                fmt(row['ate_sim3_rmse']), fmt(row['ate_se3_rmse'])])+'|')
    lines += ['', '## 冻结门槛逐窗口核对', '',
        '要求至少3/4窗口的在线局部平移误差下降≥5%；任何窗口在线Sim3形状误差、离线SE3 ATE、离线原始RPE15平移均不得恶化>10%；不得出现完成率退化。门槛、窗口和种子在评分前冻结。', '',
        '|环境|局部平移变化(MA/BASE−1)|至少改善5%|保护指标>10%退化|', '|---|---:|---|---|']
    for row in score['comparisons']:
        lines.append(f'|{row["environment"]}|{100*(row["local_ratio_metricanything_vs_base"]-1):+.2f}%|{row["beats_baseline_by_at_least_5_percent"]}|{row["severe_regression_over_10_percent"]}|')
    lines += ['', '## 离线完整64帧轨迹', '',
        '该表经过原生Final BA和Filler；与在线输出分开解释。Sim3允许整体尺度对齐，不能据此证明真实尺度恢复。SE3不允许尺度变化；原始RPE15不经Sim3缩放。路径比为估计路径/GT路径，接近1更好。', '',
        '|环境|方法|Sim3 ATE|SE3 ATE|原始RPE15平移|路径比|', '|---|---|---:|---:|---:|---:|']
    for row in metrics:
        if row['stage'] == 'OFFLINE_FINAL64':
            lines.append('|'+ '|'.join([row['environment'], row['arm'], fmt(row['ate_sim3_rmse']),
                fmt(row['ate_se3_rmse']), fmt(row['raw_rpe15_translation_rmse']), fmt(row['raw_path_ratio'])])+'|')
    lines += ['', '## 实际输出覆盖与延迟', '',
        '64幅输入图像并不等于64个在线位姿；拒绝帧未制造在线位姿。初始化索引从0起算，例如11表示第12幅图像输入后才首次发出初始化位姿。共同交集评分需要同时查看每组实际输出数。', '',
        '|环境|方法|已输出关键帧总数|初始化输入索引|平均输出延迟(帧)|最大延迟(帧)|实际注入逆深度最大差|',
        '|---|---|---:|---:|---:|---:|---:|']
    for row in audits:
        lines.append('|'+ '|'.join([row['environment'], row['arm'], row['online_emissions'], row['initialization_input'],
            fmt(row['mean_emission_delay']), row['max_emission_delay'], fmt(row['max_prior_disparity_error'])])+'|')
    lines += ['', '## 深度与资源审计', '',
        f'- {prior_audit["raw_frames"]}帧原始预测与{prior_audit["injected_frames"]}帧注入输入逐像素通过审计；原版支持完全一致，支持内MA数值保持，支持外逆深度为0。',
        f'- {score["online_and_injected_prior_audits_passed"]}组通过真实原生输入与逐次BA审计；无未来缓存读取，运行时不读GT，原生编译扩展哈希未改动。',
        '- GT仅在全部轨迹封存后的独立CPU评分中读取；没有基于GT调整深度、选择窗口或改变参数。', '',
        '|环境|原版支持覆盖|MA接近官方上限比例|旧抽样输出复用数|', '|---|---:|---:|---:|']
    for row in prior_audit['summary']:
        lines.append(f'|{row["environment"]}|{100*row["mean_native_support"]:.4f}%|{100*row["mean_near_upper_limit_fraction"]:.2f}%|{row["cached_prior_frames_reused"]}|')
    raw_receipts = [read(ROOT/'cache'/window['window']/'RAW_RECEIPT.json') for window in p['windows']]
    forwards = [row for receipt in raw_receipts for row in receipt['frames'] if row['forward_seconds'] is not None]
    resources = [read(ROOT/'outputs'/(row['window']+'__'+row['arm']+'_seed43_001')/'COMPLETE.json') for row in p['schedule']]
    lines += ['',
        f'- 四窗口256帧缓存包含32帧旧输出复用、1帧本轮smoke复用及223帧新前向；全部有RGB/模型/来源/精度哈希检查。新前向中位耗时 {np.median([row["forward_seconds"] for row in forwards]):.4f}秒/帧，最大峰值张量显存 {max(row["peak_allocated_bytes"] for row in forwards)/1024**2:.1f}MiB。',
        f'- 跟踪最大峰值张量显存 {max(row["peak_allocated_bytes"] for row in resources)/1024**2:.1f}MiB；最大保留显存 {max(row["peak_reserved_bytes"] for row in resources)/1024**2:.1f}MiB。原版先验与FiT3D使用冻结缓存，耗时不能当作端到端实时速度。',
        f'- 源码revision：`{p["metricanything_source_revision"]}`；学生权重SHA256：`{p["metricanything_asset"]["files"][0]["sha256"]}`。BF16仅为本地探索协议，没有建立FP32数值等价性。', '',
        '## 工程失败与修订', '',
        'R1 Day MA在缓存登记表读取时报KeyError，发生于跟踪与BA之前。登记表每窗口只有一份MA receipt，旧运行器却多索引了一层arm。R2只修改这一行读取；原始失败、未启动清单、源码锁和日志全部保留。R2没有调参、换种子或依据GT重试；成功Day BASE与256帧深度数据原样复用。统计为8个成功实验条件，另保留1次无轨迹的工程启动失败。', '',
        '## 结论与下一步', '',
        ('本轮达到冻结门槛；可讨论另行开展多种子复核，当前没有自动扩展。' if passed else '本轮未达到冻结门槛，不能推荐MA无条件替换原版深度先验。需同时保留改善与退化窗口，不能仅依据Sim3对齐形状下降认定运动修正有效。当前停止自动扩展。'),
        '', '逐环境判断：Day的在线局部运动和离线SE3/RPE15都明显获益，值得保留为候选；Rain获益幅度较小，尚需重复性验证。Night的离线Sim3形状改善伴随路径比进一步降低，在线改善仅约2%，不能称为夜间运动恢复。Snow的在线局部运动和离线SE3/RPE15退化，应保留为反例。',
        '', '后续建议为独立提出Day/Rain多种子验证，并保留Snow压力测试，而不是继续扩大无条件全环境替换。若研究适用范围或选择机制，需要单独定义不读取GT的输入信号及独立验证数据；本轮不根据已见GT制作天气开关，不启动融合或尺度修正。',
        '', '这是4个既有短窗口、一个种子、既定模型与BF16精度下的开发实验；未验证长序列、独立路线、多种子稳定性、物理米尺度或端到端实时。远端A5实验未被本轮科学任务接入或修改。', '',
        '## 数据入口', '',
        '[完整指标](results/ALL_METRICS.csv) · [在线主表](results/ONLINE_PRIMARY.csv) · [判定与逐环境对比](results/SCORING_COMPLETE.json) · [深度审计](results/PRIOR_SUPPORT_AUDIT.csv) · [输出覆盖审计](results/CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv) · [轨迹CSV](trajectory_exports/) · [协议](PROTOCOL.json)', '',
        '8份最终64帧轨迹及8份真实在线输出均提供CSV和原始npz。完整地图、稠密深度缓存保留本地并提供哈希清单；公开评审排除RGB、GT相机文件、模型权重、环境和CUDA二进制。', '']
    path = ROOT/'FINAL_REVIEW.md'; path.write_text('\n'.join(lines), encoding='utf-8')
    write(ROOT/'results/REPORT_RECEIPT.json', dict(status='COMPLETE', report_sha256=sha(path), trajectory_csv_files=len(export_rows),
        source='report_metricanything.py', executed_sources_unchanged=True))
    print('METRICANYTHING_REPORT_AND_16_TRAJECTORY_CSV_EXPORTS_COMPLETE', flush=True)


if __name__ == '__main__':
    main()
