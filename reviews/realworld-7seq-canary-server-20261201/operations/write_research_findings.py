"""Describe the paired canary outcomes without attributing joint changes to D alone."""
from pathlib import Path


def f(value):
    return 'N/A' if value is None else f'{float(value):.6f}'


def write_findings(destination: Path, rows, paired):
    if len(rows) != 14 or len(paired) != 7:
        raise ValueError('Interpretation requires all fourteen independently scored runs')
    categories = {
        'downtown1': '真实室外', 'downtown3': '真实室外',
        'walking_xyz': '动态室内', 'walking_halfsphere': '动态室内',
        'bonn_crowd': '动态室内', 'bonn_balloon': '动态室内',
        'sitting_static': '近静态室内',
    }
    lines = [
        '# 七序列双组结果的研究解释', '',
        '本轮比较的是原生 DROID-W 与同时关闭 D/W/U 的几何对照；'
        '它不是深度先验 D 的单因素因果实验。每个条件只有 seed=43 一次运行。', '',
        '| 场景 | 序列 | 原生 SE3 ATE | 几何 SE3 ATE | 原生 Sim3 ATE | 几何 Sim3 ATE | 原生 / 几何全局对齐尺度 |',
        '|---|---|---:|---:|---:|---:|---:|',
    ]
    for item in paired:
        seq = item['sequence']
        lines.append(
            f"| {categories[seq]} | {seq} | {f(item['native_se3_ate_rmse_m'])} | "
            f"{f(item['geometry_se3_ate_rmse_m'])} | {f(item['native_sim3_ate_rmse_m'])} | "
            f"{f(item['geometry_sim3_ate_rmse_m'])} | {f(item['native_alignment_scale'])} / "
            f"{f(item['geometry_alignment_scale'])} |")
    lines += ['', 'ATE 的 m 遵循评价 GT 的单位约定；Bonn 使用官方变换后的坐标，'
              '尺度限制详见 FINAL_REVIEW.md。表内不混合不同序列拟合尺度。', '']
    for category in ('真实室外', '动态室内', '近静态室内'):
        lines += ['## ' + category, '']
        for item in paired:
            seq = item['sequence']
            if categories[seq] != category:
                continue
            native = next(r for r in rows if r['sequence'] == seq and r['group'] == 'native')
            geometry = next(r for r in rows if r['sequence'] == seq and r['group'] == 'geometry')
            ns, gs = native['sim3_ate_rmse_m'], geometry['sim3_ate_rmse_m']
            shape = '不可比较（至少一组对齐不可计算）' if ns is None or gs is None else (
                '更低' if ns < gs else ('更高' if ns > gs else '相同'))
            nse, gse = native['se3_ate_rmse_m'], geometry['se3_ate_rmse_m']
            se3 = '不可比较（至少一组对齐不可计算）' if nse is None or gse is None else (
                '更低' if nse < gse else ('更高' if nse > gse else '相同'))
            lines += [
                f"**{seq}：** 原生组的 Sim3 形状误差{shape}（{f(ns)} 对 {f(gs)}），"
                f"原生尺度 SE3 误差{se3}。其全局拟合尺度为 "
                f"{f(native['alignment_scale'])}，几何组为 {f(geometry['alignment_scale'])}。"
                f"关键帧数为 {native['keyframes']} / {geometry['keyframes']}；"
                f"原始路径比例为 {f(native['raw_path_ratio'])} / {f(geometry['raw_path_ratio'])}。",
                '',
            ]
            if seq.startswith('downtown'):
                scale = native['alignment_scale']
                if scale is not None and scale > 0:
                    lines += [
                        f"原生估计到 GT 的位置最佳相似缩放系数为 {scale:.6f}，"
                        f"其倒数约 {1/scale:.3f}。这表示该轨迹在一个全局相似变换下的"
                        '整体长度差异，不能证明每段存在相同尺度误差。'
                        '发布 GT 的局部朝向与相机坐标一致性尚未独立建立，'
                        '完整向量 RPE 的大误差必须连同坐标约定诊断阅读。', '',
                    ]
            if seq == 'sitting_static':
                lines += [
                    f"该序列 GT 配对路径累计长度为 {native['gt_matched_path_length_m']:.6f}；"
                    '相机真实运动很小，路径长度会受 GT 抖动影响。'
                    '不能把其拟合尺度或路径比例单独当作米制准确性证据。', '',
                ]
    lines += [
        '## 能够回答与尚不能回答的问题', '',
        '- 能够比较同一输入、同一 buffer、同一原生求解器下，两组的完整覆盖、'
        '全局形状、原生尺度误差、关键帧数量和资源开销。',
        '- Sim3 ATE 衡量去掉单个全局尺度差异后的轨迹形状；'
        '低 Sim3 ATE 不证明米制尺度已恢复。',
        '- 几何组保留单目尺度自由度，因此其原生 SE3/RPE 受任意地图尺度影响。'
        '这项对照支持描述输出差异，不能独立判断所有先验导致尺度偏差。',
        '- 原生与几何组同时改变深度先验、特征/不确定性计算与 UBA。'
        '不能把差异归因于 Metric3D 单个模块；本轮没有增加独立消融。',
        '- 只有七条指定序列、每组一次。没有把帧数作为独立试验次数，'
        '也没有宣称统计显著或跨场景普遍优越。',
        '- 本轮到此封存。任何多种子、额外序列或改进算法验证都需要后续任务授权。', '',
    ]
    (destination / 'RESEARCH_FINDINGS.md').write_text('\n'.join(lines), encoding='utf-8')
