"""Post-seal v2 report with both supports and a controlled mask comparison."""
import csv
import json
import math
import time
from pathlib import Path
import numpy as np
from control import HERE, write

ARMS = ['M3D_FocalFix', 'R2v2_M3D_FinalOnly', 'R2v2_M3D_PostInitMaskFinal',
        'DA3_Direct', 'R2v2_DA3_PostInitMaskFinal']
LABEL = dict(zip(ARMS, ['M3D-2A', 'M3D-Final', 'M3D-MaskFinal', 'DA3-2A', 'DA3-MaskFinal']))
PARENT = {ARMS[1]: ARMS[0], ARMS[2]: ARMS[0], ARMS[4]: ARMS[3]}
SHORT = {'train_004_01658-01721': 'Day004', 'train_010_00245-00308': 'Night010',
         'train_031_00042-00105': 'Rain031', 'train_034_00956-01019': 'Snow034'}
STAGES = ['online_keyframes', 'final_keyframes', 'final_full']
COLORS = ['#9c7d54', '#4783b0', '#e09633', '#72a69f', '#178c7d']


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def num(row, key):
    return float(row[key])


def fmt(value):
    return f'{value:.6f}' if math.isfinite(value) else 'N/A'


def table(rows, fields):
    return '\n'.join(['| ' + ' | '.join(k for k, _ in fields) + ' |',
        '|' + '|'.join(['---'] * len(fields)) + '|'] +
        ['| ' + ' | '.join(str(f(r)) for _, f in fields) + ' |' for r in rows]) + '\n'


def save_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)


def main():
    assert json.loads((HERE / 'scoring/SCORING_COMPLETE.json').read_text())['status'] == 'COMPLETE'
    assert json.loads((HERE / 'numerical_audit/TELEMETRY_AUDIT.json').read_text())['status'] == 'PASS'
    rows = read(HERE / 'scoring/ALL_TRAJECTORY_METRICS.csv')
    common = read(HERE / 'scoring/COMMON_SUPPORT_METRICS.csv')
    assert len(rows) == len(common) == 120
    support_rows = {'OWN_OUTPUT_SUPPORT': rows, 'INTERSECTION_OF_ALL_FIVE_METHODS': common}
    lookups = {name: {(r['sequence'], r['method'], r['stage']): r for r in rr}
               for name, rr in support_rows.items()}
    own = lookups['OWN_OUTPUT_SUPPORT']
    numerical = read(HERE / 'numerical_audit/NUMERICAL_TELEMETRY.csv')
    nums = {(r['sequence'], r['arm']): r for r in numerical}
    meta = json.loads((HERE / 'INPUTS_FROZEN.json').read_text())['sequences']
    seqs = [m['sequence'] for m in meta]
    domains = {m['sequence']: m['domain'] for m in meta}
    comparisons, attribution, enriched = [], [], []
    for support, lookup in lookups.items():
        for r in support_rows[support]:
            enriched.append(dict(r, abs_log_alignment_scale=abs(math.log(num(r, 'alignment_scale')))))
        pairs = [(a, b, 'V2_MINUS_STAGE2A_PARENT') for a, b in PARENT.items()]
        pairs += [(ARMS[2], ARMS[1], 'MASK_MINUS_FINAL_ONLY')]
        for arm, parent, kind in pairs:
            for seq in seqs:
                for stage in STAGES:
                    x, b = lookup[(seq, arm, stage)], lookup[(seq, parent, stage)]
                    row = dict(sequence=seq, domain=domains[seq], unit=x['unit'],
                        arm=arm, parent=parent, stage=stage, support=support, comparison=kind,
                        se3=num(x, 'se3_ate_rmse'), baseline_se3=num(b, 'se3_ate_rmse'),
                        se3_difference=num(x, 'se3_ate_rmse')-num(b, 'se3_ate_rmse'),
                        se3_change_percent=100*(num(x, 'se3_ate_rmse')/num(b, 'se3_ate_rmse')-1),
                        sim3=num(x, 'sim3_ate_rmse'), baseline_sim3=num(b, 'sim3_ate_rmse'),
                        sim3_difference=num(x, 'sim3_ate_rmse')-num(b, 'sim3_ate_rmse'),
                        sim3_change_percent=100*(num(x, 'sim3_ate_rmse')/num(b, 'sim3_ate_rmse')-1),
                        alignment_scale=num(x, 'alignment_scale'), baseline_alignment_scale=num(b, 'alignment_scale'),
                        abs_log_scale=abs(math.log(num(x, 'alignment_scale'))),
                        baseline_abs_log_scale=abs(math.log(num(b, 'alignment_scale'))),
                        final_pre_disp_ratio=num(nums[(seq, arm)], 'final_pre_disp_ratio'))
                    row['abs_log_scale_difference'] = row['abs_log_scale']-row['baseline_abs_log_scale']
                    (attribution if kind == 'MASK_MINUS_FINAL_ONLY' else comparisons).append(row)
    save_csv(HERE / 'scoring/BASELINE_COMPARISONS.csv', comparisons)
    save_csv(HERE / 'scoring/MASK_ATTRIBUTION.csv', attribution)
    save_csv(HERE / 'scoring/SUPPORT_SUMMARY_METRICS.csv', enriched)
    assert len(comparisons) == 144 and len(attribution) == 48 and len(enriched) == 240

    limits = {'bonn_crowd': .024, 'walking_xyz': .024, 'downtown1': .45, 'downtown3': .32}
    gates = []
    for arm, parent in PARENT.items():
        checks = []
        for seq, limit in limits.items():
            x, b = own[(seq, arm, 'final_full')], own[(seq, parent, 'final_full')]
            checks.append(dict(sequence=seq, criterion='SE3_ABSOLUTE_MAX',
                value=num(x, 'se3_ate_rmse'), threshold=limit, passed=num(x, 'se3_ate_rmse') <= limit))
            for metric in ['se3_ate_rmse', 'sim3_ate_rmse']:
                ratio = num(x, metric)/num(b, metric)
                checks.append(dict(sequence=seq, criterion=metric+'_MAX_REGRESSION_RATIO',
                    value=ratio, threshold=1.05, passed=ratio <= 1.05))
        for seq in ['train_034_00956-01019', 'train_010_00245-00308']:
            ratio = num(nums[(seq, arm)], 'final_pre_disp_ratio')
            checks.append(dict(sequence=seq, criterion='FINAL_OVER_PRE_DISPARITY_RANGE',
                value=ratio, threshold=[.85, 1.15], passed=.85 <= ratio <= 1.15))
        c = [r for r in comparisons if r['arm'] == arm and r['stage'] == 'final_full'
             and r['support'] == 'OWN_OUTPUT_SUPPORT']
        gates.append(dict(arm=arm, parent=parent, numeric_gates_pass=all(t['passed'] for t in checks),
            checks=checks, failures=[t for t in checks if not t['passed']],
            complete_se3_lower_count=sum(t['se3'] < t['baseline_se3'] for t in c),
            complete_se3_regression_gt5pct_count=sum(t['se3_change_percent'] > 5 for t in c),
            VIPER_gate='Per-sequence evidence only; not a new scalar threshold',
            Stage2C_started=False))
    write(HERE / 'scoring/ROUTE2_GATE_ASSESSMENT.json', dict(arms=gates, Stage2C_started=False,
        comparison_basis='Final complete own-output support; same full support for all five methods',
        decision='No arm passes all preregistered numeric gates'))

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                         'savefig.dpi': 180, 'pdf.fonttype': 42})
    figs = HERE / 'figures'
    figs.mkdir(exist_ok=True)
    for domain, unit in [('real', 'm'), ('viper', 'game units')]:
        selected = [s for s in seqs if domains[s] == domain]
        fig, axes = plt.subplots(2, 2, figsize=(12, 7.8), layout='constrained')
        panels = [('final_full', 'se3_ate_rmse', f'Final full SE3 ATE ({unit})'),
                  ('online_keyframes', 'se3_ate_rmse', f'Online SE3 ATE, common support ({unit})'),
                  ('final_full', 'sim3_ate_rmse', f'Final full Sim3 ATE ({unit})'),
                  ('final_full', 'alignment_scale', 'Final full Sim3 alignment scale')]
        for ax, (stage, key, title) in zip(axes.flat, panels):
            lookup = lookups['INTERSECTION_OF_ALL_FIVE_METHODS'] if stage == 'online_keyframes' else own
            for i, (arm, color) in enumerate(zip(ARMS, COLORS)):
                ax.bar(np.arange(len(selected))+(i-2)*.15,
                    [num(lookup[(s, arm, stage)], key) for s in selected], .15,
                    label=LABEL[arm], color=color)
            ax.set_xticks(np.arange(len(selected)), [SHORT.get(s, s) for s in selected], rotation=12)
            ax.set_title(title, loc='left', fontsize=11)
            ax.set_yscale('log')
            ax.grid(axis='y', alpha=.2)
            ax.set_axisbelow(True)
            if key == 'alignment_scale':
                ax.axhline(1, color='#333', linestyle='--', linewidth=.8)
        handles, names = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, names, loc='outside upper center', ncol=5, frameon=False)
        fig.savefig(figs / (domain+'_comparison.png'))
        fig.savefig(figs / (domain+'_comparison.pdf'))
        plt.close(fig)

    seal = json.loads((HERE / 'LOCAL_MATRIX_SEAL_VERIFIED.json').read_text())
    adaptation = json.loads((HERE / 'SCORER_ADAPTATION_AUDIT.json').read_text())
    lines = ['# Stage 2B-v2 Route-2：24次完整轨迹实验', '',
        '**结论：两项实现修复均通过，但三个方案均未通过全部预注册数值门禁；不进入Stage 2C。**', '',
        'M3D-Final的最终SE3 ATE在8/8序列下降，值得保留为后续研究线索。Downtown3的Sim3形状误差却从0.130085 m升到0.275489 m（+111.78%）；Bonn也超过5%形状退化限值，不能据SE3下降宣布成功。加入后初始化掩码后，真实序列仅有小幅额外改善，VIPER的Day、Night、Rain、Snow四条完整SE3均比M3D-Final更差，其中Rain为+58.58%。DA3掩码方案也未通过Downtown1和Night数值门禁。', '',
        '完成8序列×3臂、固定seed43；复用Stage2A的16个M3D_FocalFix/DA3_Direct父基线，共40条运行、每条三种输出。Native/E1未重跑，不作为本轮直接父基线。没有训练、多种子扩跑或Stage2C。', '',
        '**电源状态：用户最新要求“实验结束后不关机”，覆盖早先冻结文件中的关机要求。保持远端实例在线。** 见`POWER_POLICY_OVERRIDE.json`。', '',
        '## 实验与封存', '',
        '- 24/24运行成功并回传；每次均保存完整预测轨迹、首次因果释放、终态关键帧和地图原始证据。',
        '- 本地与远端CPU检查各14组通过；Snow034 M3D掩码臂先通过冒烟，作为24次之一，没有重跑或用GT筛选。',
        '- 初始化两阶段不累计`_kf_fe_steps`，冲突恒为0；新关键帧前三次成功的非初始化BA保护；天空阈值0.020。',
        '- Final BA原生CUDA实参核验：Pass1七次min(base_gamma,0.001)，Pass2十二次min(base_gamma,0.0004)。Final原生U更新标志、W/U路径和gamma_prior保留，finally恢复gamma和metric标志。',
        '- FinalOnly始终仅做物理清洗。未使用ScaleTether，未更改模型、焦距转换、K、输入、原版源码或冻结扩展。',
        f'- 矩阵封存覆盖594文件，SHA256：`{seal["seal_sha256"]}`。完成封存并逐文件复核后，才首次查看并适配本轮独立评分源码；评分器仅改三个臂名、封存状态兼容及模块标签，度量公式未改。',
        f'- 评分适配时间unix={adaptation["created_unix"]}；封存时间unix={adaptation["matrix_sealed_unix"]}。`SCORER_ADAPTATION_AUDIT.json`保留两者哈希与顺序。',
        '- 本轮按既定规则先封存后评分；旧Stage2B报告中的“提前查看评分源码”偏差描述不适用于本轮。Stage2A复用基线的历史协议仍以其原始记录为准。', '',
        '## 方法缩写', '',
        table(ARMS, [('表内名称', lambda a: LABEL[a]), ('实际臂名', lambda a: a)]), '',
        '## 最终完整轨迹：完整与共同支持', '',
        'ATE越小越好。真实序列单位m；VIPER仅为game units，不能解释为米或与真实序列混合平均。SE3只消除整体刚体坐标系差异；Sim3另外拟合一个全局尺度。下表完整支持指每种方法自己的输出；共同支持指五方法时间戳交集。所有final_full输出均覆盖100%输入帧，故这两套最终完整表数值相同。Downtown的GT时间戳仅匹配其中部分输入：Downtown1为689/1427，Downtown3为682/1438；这不是预测缺帧。关键帧集合可不同，后文另列两套支持。', '']
    for support, lookup in lookups.items():
        for domain, label in [('real', '真实序列（m）'), ('viper', 'VIPER（game units）')]:
            selected = [s for s in seqs if domains[s] == domain]
            lines += ['### '+support+' — '+label, '',
                table(selected, [('序列', lambda s: SHORT.get(s, s))]+
                    [(LABEL[a], lambda s, a=a: fmt(num(lookup[(s, a, 'final_full')], 'se3_ate_rmse'))) for a in ARMS]), '']
    lines += ['## 父基线对照与门禁', '']
    for gate in gates:
        lines += [f'- **{LABEL[gate["arm"]]}**：相对{LABEL[gate["parent"]]}，完整SE3下降{gate["complete_se3_lower_count"]}/8，退化超过5%为{gate["complete_se3_regression_gt5pct_count"]}/8；全部数值门禁'+('通过。' if gate['numeric_gates_pass'] else '**未通过**。')]
        for failure in gate['failures']:
            lines += [f'  - {failure["sequence"]}：{failure["criterion"]}，实测{failure["value"]:.6f}，阈值{failure["threshold"]}。']
    selected = [r for r in comparisons if r['stage'] == 'final_full' and r['support'] == 'OWN_OUTPUT_SUPPORT']
    lines += ['', '下表变化为新值/父基线−1，负数表示ATE下降；abs(log尺度)差值为新值−父基线，负数表示整体尺度更接近1。', '',
        table(selected, [('序列', lambda r: SHORT.get(r['sequence'], r['sequence'])), ('方法', lambda r: LABEL[r['arm']]),
            ('SE3变化%', lambda r: f'{r["se3_change_percent"]:+.2f}'), ('Sim3变化%', lambda r: f'{r["sim3_change_percent"]:+.2f}'),
            ('对齐尺度', lambda r: fmt(r['alignment_scale'])), ('abs(log尺度)差', lambda r: f'{r["abs_log_scale_difference"]:+.6f}')]), '',
        '## 掩码单独归因：M3D-MaskFinal 相对 M3D-Final', '',
        '两者使用相同物理清洗和两阶段Final锚定，差别是后初始化冲突掩码，因此该差值隔离本轮掩码开关的影响。Final完整支持与共同支持相同；在线与终态关键帧的两套差值均在`scoring/MASK_ATTRIBUTION.csv`。由于每臂只有一次GPU运行，小差值仍可能包含运行数值波动。', '',
        table([r for r in attribution if r['stage'] == 'final_full' and r['support'] == 'OWN_OUTPUT_SUPPORT'],
            [('序列', lambda r: SHORT.get(r['sequence'], r['sequence'])), ('SE3绝对差', lambda r: f'{r["se3_difference"]:+.6f}'),
             ('SE3变化%', lambda r: f'{r["se3_change_percent"]:+.2f}'), ('Sim3变化%', lambda r: f'{r["sim3_change_percent"]:+.2f}'),
             ('abs(log尺度)差', lambda r: f'{r["abs_log_scale_difference"]:+.6f}')]), '',
        '真实四条SE3增益约0.04%–4.72%；VIPER四条SE3均退化。Rain虽然Sim3从0.505929降到0.266539，SE3却从3.829662升到6.072979，整体尺度从1.418837偏到1.892281，说明形状与尺度存在相反变化。不能把像素屏蔽比例正常当成运动修正有效的证据。', '',
        '## 在线、终态关键帧和完整输出的两套详细表', '',
        '`online_keyframes`是前端首次释放，保留其当时的位姿；`final_keyframes`是Final BA后的关键帧；`final_full`是Filler完整输出。首次释放评分的SE3/Sim3对齐仅用于事后度量，不向在线算法反馈GT或尺度。Final锚定的主要收益发生在结束后的BA，不能宣称为在线修正收益。', '']
    fields = [('序列', lambda r: SHORT.get(r['sequence'], r['sequence'])), ('方法', lambda r: LABEL[r['method']]),
        ('阶段', lambda r: r['stage']), ('GT配对', lambda r: r['gt_matched_pose_count']),
        ('SE3 ATE', lambda r: fmt(num(r, 'se3_ate_rmse'))), ('Sim3 ATE', lambda r: fmt(num(r, 'sim3_ate_rmse'))),
        ('对齐尺度', lambda r: fmt(num(r, 'alignment_scale'))),
        ('abs(log尺度)', lambda r: fmt(abs(math.log(num(r, 'alignment_scale')))))]
    for support, lookup in lookups.items():
        lines += ['### '+support, '', table([lookup[(s, a, st)] for s in seqs for a in ARMS for st in STAGES], fields), '']
    lines += ['## 资源、掩码和数值遥测', '',
        '24次的初始化冲突比例严格为0，初始化计数严格为0，新帧保护期冲突像素严格为0，Final实际gamma实参与两轮次数全部通过逐调用检查。M3D Snow冒烟前端最大屏蔽4.1645%，Final最大9.5528%，Final/pre视差比0.988508；预期的<10%仅是该预注册冒烟闸门，未扩展为所有序列通用门限。DA3 Snow的Final最大12.5833%；Night/Rain可更高，均如实保留。', '',
        table(numerical, [('序列', lambda r: SHORT.get(r['sequence'], r['sequence'])), ('方法', lambda r: LABEL[r['arm']]),
            ('耗时s', lambda r: f'{num(r, "seconds"):.2f}'), ('峰值MiB', lambda r: r['peak_gpu_mib']),
            ('前端最大屏蔽%', lambda r: f'{100*num(r, "frontend_mask_frac_max"):.4f}'),
            ('Final最大屏蔽%', lambda r: f'{100*num(r, "final_mask_frac_max"):.4f}'),
            ('Final/pre视差比', lambda r: fmt(num(r, 'final_pre_disp_ratio')))]), '',
        '耗时包含加载、跟踪、遥测、Final BA、保存和Filler，不含传输；采样显存来自每2秒nvidia-smi，可能漏掉瞬时峰值。遥测较重，本轮耗时不能当成原版实时速度。FinalOnly仍可能有非零屏蔽比例，来自物理极值清洗，其conflict始终严格为0。视差比为逐像素final/pre的中位数，不等同于两个中位数之比或轨迹尺度比。', '',
        '## 结论与后续边界', '',
        '1. **保留M3D-Final的实现与证据。** 完整SE3在8/8下降，Day/Rain/Snow的Sim3也下降；但Bonn和Downtown3的形状门禁失败，当前仅适合作为进一步检查Final尺度锚定副作用的研究线索。',
        '2. **后初始化掩码不作为默认增强。** 四条真实数据仅有小幅附加改善，VIPER四条完整SE3全部比FinalOnly更差，Rain最明显。本轮结果不支持直接扩大该掩码配置。',
        '3. **DA3-MaskFinal不晋级。** Bonn/Walking/Downtown3/Snow有改善，但Downtown1完整SE3从0.449769升到0.539223 m；Night的Sim3从14.308213升到29.159311 game units，Final/pre=1.168081超出1.15上界。',
        '4. **两项Bug修复验证的是实现正确性。** 初始化与退火实参完全通过，仍不足以保证轨迹质量或尺度观测可靠。',
        '5. FinalOnly相对Stage2A还包含物理清洗，不能严格把所有差值归因于Final锚定；本轮能单独比较的是MaskFinal与FinalOnly的掩码开关。DA3没有FinalOnly臂，不能分离DA3内掩码与锚定的各自贡献。',
        '6. seed43、八条开发序列和复用父基线只支持本Canary范围内的结论。小差值、显存采样和事后SE3/Sim3尺度拟合均有限制；没有进行统计显著性或多种子稳健性验证。',
        '7. 三臂均未通过全部预注册数值门禁，Stage2C未启动。按照最新指令保留远端实例在线。', '',
        '完整与共同支持原始指标（含RPE）见`scoring/ALL_TRAJECTORY_METRICS.csv`及`COMMON_SUPPORT_METRICS.csv`；240行派生尺度表、144行父基线对照、48行掩码归因分别见`SUPPORT_SUMMARY_METRICS.csv`、`BASELINE_COMPARISONS.csv`、`MASK_ATTRIBUTION.csv`。', '']
    (HERE / 'FINAL_REVIEW.md').write_text('\n'.join(lines), encoding='utf-8')
    write(HERE / 'REPORT_COMPLETE.json', dict(status='REPORT_CREATED', time=time.time(), valid_runs=24,
        reused_baseline_runs=16, support_metric_rows=240, baseline_comparison_rows=144,
        mask_attribution_rows=48, numeric_gate_eligible_arms=[g['arm'] for g in gates if g['numeric_gates_pass']],
        GT_scored_after_seal=True, Stage2C_started=False, shutdown_after_delivery_requested=False))
    print('V2_REPORT_CREATED', [(g['arm'], g['numeric_gates_pass']) for g in gates], flush=True)


if __name__ == '__main__':
    main()
