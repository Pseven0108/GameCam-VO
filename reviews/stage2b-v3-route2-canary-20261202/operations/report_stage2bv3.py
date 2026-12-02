"""Post-seal v3 report with both supports and two final-BA strategies."""
import csv
import json
import math
import time
from pathlib import Path
import numpy as np
from control import HERE, write

ARMS = ['M3D_FocalFix','R2v3_M3D_CleanPass1_FreePass2Gauge','R2v3_M3D_CleanMicroTail','DA3_Direct']
LABEL = dict(zip(ARMS, ['M3D-2A','Free+Gauge','MicroTail','DA3-ref']))
PARENT = {ARMS[1]: ARMS[0], ARMS[2]: ARMS[0]}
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
    assert len(rows) == len(common) == 96
    support_rows = {'OWN_OUTPUT_SUPPORT': rows, 'INTERSECTION_OF_ALL_FOUR_METHODS': common}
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
        pairs = [(a, b, 'V3_MINUS_STAGE2A_PARENT') for a, b in PARENT.items()]
        pairs += [(ARMS[2], ARMS[1], 'ARM2_MINUS_ARM1')]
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
                    (attribution if kind == 'ARM2_MINUS_ARM1' else comparisons).append(row)
    save_csv(HERE / 'scoring/BASELINE_COMPARISONS.csv', comparisons)
    save_csv(HERE / 'scoring/ARM_COMPARISON.csv', attribution)
    save_csv(HERE / 'scoring/SUPPORT_SUMMARY_METRICS.csv', enriched)
    assert len(comparisons) == 96 and len(attribution) == 48 and len(enriched) == 192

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
        comparison_basis='Final complete own-output support; same full support for all four methods',
        decision=('Some arms pass all preregistered numeric gates' if any(g['numeric_gates_pass'] for g in gates) else 'No arm passes all preregistered numeric gates')))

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
            lookup = lookups['INTERSECTION_OF_ALL_FOUR_METHODS'] if stage == 'online_keyframes' else own
            for i, (arm, color) in enumerate(zip(ARMS, COLORS)):
                ax.bar(np.arange(len(selected))+(i-1.5)*.18,
                    [num(lookup[(s, arm, stage)], key) for s in selected], .18,
                    label=LABEL[arm], color=color)
            ax.set_xticks(np.arange(len(selected)), [SHORT.get(s, s) for s in selected], rotation=12)
            ax.set_title(title, loc='left', fontsize=11)
            ax.set_yscale('log')
            ax.grid(axis='y', alpha=.2)
            ax.set_axisbelow(True)
            if key == 'alignment_scale':
                ax.axhline(1, color='#333', linestyle='--', linewidth=.8)
        handles, names = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, names, loc='outside upper center', ncol=4, frameon=False)
        fig.savefig(figs / (domain+'_comparison.png'))
        fig.savefig(figs / (domain+'_comparison.pdf'))
        plt.close(fig)

    seal=json.loads((HERE/'POST_SEAL_RECHECK.json').read_text(encoding='utf-8'))
    adaptation=json.loads((HERE/'SCORER_ADAPTATION_AUDIT.json').read_text(encoding='utf-8'))
    final=[r for r in comparisons if r['stage']=='final_full' and r['support']=='OWN_OUTPUT_SUPPORT']
    by_pair={(r['sequence'],r['arm']):r for r in final}
    all_supports_equal=all(abs(num(own[(s,a,'final_full')],k)-num(lookups['INTERSECTION_OF_ALL_FOUR_METHODS'][(s,a,'final_full')],k))<1e-10
        for s in seqs for a in ARMS for k in ['se3_ate_rmse','sim3_ate_rmse'])
    first,second=ARMS[1],ARMS[2]
    better=sum(num(own[(s,first,'final_full')],'se3_ate_rmse')<num(own[(s,second,'final_full')],'se3_ate_rmse') for s in seqs)
    lines=['# Stage 2B-v3 Focused Route-2：16次完整轨迹实验','',
        '**结论：16/16次成功；两臂最终完整SE3 ATE均在8/8序列下降，但均未通过全部预注册数值门禁，Stage 2C未启动。**','',
        f'Free+Gauge相对MicroTail在{better}/8条最终完整SE3更低，值得优先保留为研究线索。两臂仍在Downtown3的Sim3形状门禁及Night010的Final/pre视差比门禁失败；不能依据SE3全面下降宣布方法通过。','',
        '唯一科学父基线是Stage 2A M3D_FocalFix。DA3_Direct只作为已冻结参考展示，没有DA3新运行。8条序列、seed43、两臂共16次；复用16条M3D/DA3历史参考，共32条运行、每条三种输出。没有训练、重跑父基线、多种子扩跑或新阶段。','',
        '**电源：按最新指令保持远端实例在线，不关机。** 见POWER_POLICY_OVERRIDE.json和POWER_POLICY_FINAL_CHECK.json。','',
        '## 实现与验证','',
        '- 纯Python适配器只替换SLAM.backend；没有安装v2的在线DepthVideo.ba/CUDA dispatch过滤钩子，没有在线物理清洗、ConflictMask、ScaleTether或初始化改写。在线RGB、K、焦距修复、权重、W/U、前端和Filler沿用M3D_FocalFix。',
        '- 冻结源码的真实API是video.mono_disps及cfg.tracking.uncertainty_params.gamma_depth，分别对应方案中的disps_sens与gamma_metric_depth。使用真实CUDA输入，未创建不起作用的同名属性。',
        '- CleanStatic在Final前快照上一次计算：mono范围[0.020,5]、native U权重>=0.5、几何>0.020、abs(log(m/d))<=0.50；每帧>=64个nonsky像素时静态比例>=0.45。少于3帧通过仅取消帧门控；总像素<64时回退到nonsky静态像素。',
        '- 两臂Pass1均为7次dense BA，metric prior开启、gamma=min(base,0.001)，仅使用隔离克隆先验中的CleanStatic像素。',
        '- Free+Gauge：Pass2为12次prior-free BA、gamma=0；随后用有效像素的median(d_final/d_pass1)估计一个[0.1,10]全局恢复系数，同时调整低/高分辨率视差与w2c平移并set_dirty。恢复在backend返回前完成。',
        '- MicroTail：Pass2前按abs(log(m/d_pass1))<=0.40重筛，<64像素回退Pass1 mask；12次BA使用min(base,0.00008)。',
        '- 两臂finally均恢复原始先验storage/values、gamma与metric标志。没有额外在线clamp，也未在精确Gauge后增加破坏相似变换的clamp；原生BA的数值下限保持不变。',
        '- 本地及远端CPU各13组通过，覆盖原版BA真实实参布局、在线/初始化无钩子、各阈值与两级回退、两轮调度、投影不变性及异常恢复。16次逐调用遥测全部通过，8次Gauge事件均早于保存和Filler。',
        '- 使用克隆的RTX3090 24GB、torch2.1.0+cu118环境与GAMECAM_SINGLE_PROCESS_TRACKING=1。111个冻结文件及两枚CUDA扩展前后哈希一致；无CUDA/C++修改或重编译。','',
        '## 先封存、后评分','',
        f'- GPU前PRE_GPU_CODE_SEAL冻结代码与CPU证据。完整16次输出形成396文件PRE_GT_SEAL，SHA256：`{seal["seal_sha256"]}`。',
        f'- 全部396文件、23个GPU前封存文件及80个父基线引用文件在评分前复核通过。之后才读取并适配评分源码；适配时间unix={adaptation["created_unix"]}，输出封存时间unix={adaptation["matrix_sealed_unix"]}。',
        '- 评分器仅调整臂名、32条总运行/96条轨迹计数、封存状态、四方法共同支持标签及模块标签。度量函数与嵌套score函数的AST一致；GT度量没有向实验反向反馈。',
        '- 48条复用父基线三阶段轨迹的SE3/Sim3/尺度/路程比全部精确复现v2原值（最大差0）；门禁循环与v2的AST相同。证据见SCORING_PROTOCOL_RECHECK.json。',
        '- 96行完整支持、96行共同支持；192行尺度补充表、96行父基线比较、48行两臂策略对照。所有原始RPE/覆盖度指标保留。','',
        '## 方法与完整轨迹','',
        table(ARMS,[('表内名称',lambda a:LABEL[a]),('实际名称',lambda a:a)]),'',
        'ATE越低越好。实景单位m，VIPER单位game units，二者不能混合平均。SE3对齐只消除刚体坐标系差异，Sim3再拟合全局尺度；Sim3 ATE描述去除全局尺度后的轨迹形状残差，并非直接的深度图误差。','',
        f'所有final_full输出覆盖100%输入帧；完整与四方法共同支持最终完整指标相同：{all_supports_equal}。Downtown1的GT关联支持为689/1427、Downtown3为682/1438，属于GT时间戳关联限制，不是预测缺帧。在线/终态关键帧另用各自支持与交集两套表。','']
    for support,lookup in lookups.items():
        for domain,label in [('real','真实序列（m）'),('viper','VIPER（game units）')]:
            selected=[s for s in seqs if domains[s]==domain]
            lines += ['### '+support+' — '+label,'',
                table(selected,[('序列',lambda s:SHORT.get(s,s))]+
                    [(LABEL[a],lambda s,a=a:fmt(num(lookup[(s,a,'final_full')],'se3_ate_rmse'))) for a in ARMS]),'']
    lines += ['## 父基线变化与门禁','',
        '下表负数表示ATE下降；abs(log尺度)差为新值减父基线，负数表示对齐尺度更接近1。每臂均以M3D_FocalFix为父基线。','',
        table(final,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['arm']]),
            ('SE3变化%',lambda r:f'{r["se3_change_percent"]:+.2f}'),('Sim3变化%',lambda r:f'{r["sim3_change_percent"]:+.2f}'),
            ('对齐尺度',lambda r:fmt(r['alignment_scale'])),('abs(log尺度)差',lambda r:f'{r["abs_log_scale_difference"]:+.6f}')]),'']
    for gate in gates:
        lines += [f'### {LABEL[gate["arm"]]}','',
            f'最终完整SE3下降{gate["complete_se3_lower_count"]}/8，全部数值门禁：'+('PASS' if gate['numeric_gates_pass'] else '**FAIL**')+'。','',
            table(gate['checks'],[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('门禁',lambda r:r['criterion']),
                ('实测',lambda r:fmt(r['value'])),('阈值',lambda r:r['threshold']),('通过',lambda r:r['passed'])]),'']
        for failure in gate['failures']:
            lines += [f'- 失败：{SHORT.get(failure["sequence"],failure["sequence"])} {failure["criterion"]} = {failure["value"]:.6f}，阈值{failure["threshold"]}。']
        lines += ['']
    lines += ['## Final Sim3与尺度','',
        table([own[(s,a,'final_full')] for s in seqs for a in ARMS],
            [('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['method']]),
             ('SE3',lambda r:fmt(num(r,'se3_ate_rmse'))),('Sim3',lambda r:fmt(num(r,'sim3_ate_rmse'))),
             ('对齐尺度',lambda r:fmt(num(r,'alignment_scale')))]),'',
        '## 两种第二阶段策略的对照','',
        '下表为MicroTail减Free+Gauge。两者共享CleanStatic与Pass1设计，第二阶段同时存在prior开关、IRLS重筛、gamma及Gauge处理差异，因此这是两个策略的联合对照，不能分解为单独Gauge或单独重筛的收益。单次GPU运行还可能包含浮点数值波动。','',
        table([r for r in attribution if r['stage']=='final_full' and r['support']=='OWN_OUTPUT_SUPPORT'],
            [('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('SE3绝对差',lambda r:f'{r["se3_difference"]:+.6f}'),
             ('SE3变化%',lambda r:f'{r["se3_change_percent"]:+.2f}'),('Sim3变化%',lambda r:f'{r["sim3_change_percent"]:+.2f}')]),'']
    lines += ['## 三阶段、两套支持详细表','',
        'online_keyframes为前端首次释放，final_keyframes为Final后的关键帧，final_full为Filler完整输出。在线代码完全沿用父基线；任何本轮在线数值差异都不能归因于尚未执行的Final适配器。共同支持用于控制关键帧集合变化，GPU浮点非确定性仍需多种子验证。','']
    fields=[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['method']]),
        ('阶段',lambda r:r['stage']),('GT配对',lambda r:r['gt_matched_pose_count']),
        ('SE3',lambda r:fmt(num(r,'se3_ate_rmse'))),('Sim3',lambda r:fmt(num(r,'sim3_ate_rmse'))),
        ('对齐尺度',lambda r:fmt(num(r,'alignment_scale'))),('abs(log尺度)',lambda r:fmt(abs(math.log(num(r,'alignment_scale')))))]
    for support,lookup in lookups.items():
        lines += ['### '+support,'',table([lookup[(s,a,st)] for s in seqs for a in ARMS for st in STAGES],fields),'']
    lines += ['## 筛选、尺度恢复与资源','',
        table(numerical,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['arm']]),
            ('Pass1帧',lambda r:r['pass1_frame_kept']),('Pass1像素',lambda r:r['pass1_px_kept']),
            ('Pass1保留%',lambda r:f'{100*num(r,"pass1_px_fraction"):.2f}'),('Pass2像素',lambda r:r['pass2_px_kept']),
            ('s_restore',lambda r:fmt(num(r,'s_restore'))),('Final/pre',lambda r:fmt(num(r,'final_pre_disp_ratio'))),
            ('耗时s',lambda r:f'{num(r,"seconds"):.2f}'),('采样峰值MiB',lambda r:r['peak_gpu_mib'])]),'',
        '资源耗时包含模型加载、跟踪、遥测、Final BA、保存与Filler，不含传输。显存每2秒nvidia-smi采样，可能漏掉瞬时峰值。Free+Gauge的Pass2像素数为0表示prior禁用，不表示没有几何约束；MicroTail的s_restore=1表示该臂不执行Gauge。','',
        'Final/pre为逐像素视差比的中位数，不等于两个中位数之比或轨迹尺度比。Gauge恢复的是Pass1建立的锚，不保证该锚相对pre-final未偏移：Night两臂约1.18的结果正说明这一点。','',
        '## 结论与后续边界','',
        '1. **优先保留Free+Gauge作为研究线索，当前不晋级。** 它在6/8条最终完整SE3优于MicroTail，Bonn、Downtown1、Downtown3及Day/Rain的SE3下降较明显；Downtown3 Sim3仍超过父基线5%上限。',
        '2. **MicroTail也不能作为通过门禁的增强。** 它在Walking和Night的最终SE3优于Free+Gauge，VIPER四条Sim3均低于父基线，但Downtown3的Sim3退化更大，Night视差比同样越界。',
        '3. **SE3全面改善不足以证明可靠。** 两臂通过实景所有绝对SE3上限和5% SE3退化门禁，Bonn/Walking/Downtown1的Sim3门禁也通过；共同失败集中在Downtown3形状和Night锚定稳定性。',
        '4. **Gauge实现正确不等于尺度锚正确。** 它数学上保持投影不变，恢复步骤和finally时序均通过，但Pass1本身可以改变尺度。Night Free+Gauge对齐尺度仍约14.62，MicroTail仍约17.20，无法称为尺度问题已解决。',
        '5. 两臂都是结束后的Final BA研究，未新增在线修正，不能宣称在线漂移抑制成功。没有CleanStatic独立消融，不能把父基线到本轮的全部收益单独归于静态筛选、Pass1锚定或Gauge。',
        '6. 当前仅seed43和八条开发序列；未验证多种子稳定性、泛化或实时速度。没有根据本轮GT修改方法或重跑。两臂均未过全部门禁，Stage2C_started=false，远端继续在线。','',
        '完整指标与RPE：scoring/ALL_TRAJECTORY_METRICS.csv、COMMON_SUPPORT_METRICS.csv；尺度补充：SUPPORT_SUMMARY_METRICS.csv；唯一父基线对照：BASELINE_COMPARISONS.csv；两策略对照：ARM_COMPARISON.csv；门禁：ROUTE2_GATE_ASSESSMENT.json。','']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(HERE/'REPORT_COMPLETE.json',dict(status='REPORT_CREATED',time=time.time(),valid_runs=16,
        reused_baseline_runs=16,support_metric_rows=192,baseline_comparison_rows=96,
        arm_comparison_rows=48,numeric_gate_eligible_arms=[g['arm'] for g in gates if g['numeric_gates_pass']],
        GT_scored_after_seal=True,Stage2C_started=False,shutdown_after_delivery_requested=False))
    print('V3_REPORT_CREATED',[(g['arm'],g['numeric_gates_pass'],g['complete_se3_lower_count']) for g in gates],flush=True)


if __name__=='__main__':main()
