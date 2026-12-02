"""Post-seal v4 report with frozen14 gates and two final-only strategies."""
import csv
import json
import math
import time
from pathlib import Path
import numpy as np
from control import HERE, write

ARMS = ['M3D_FocalFix','R2v4_M3D_SafeP1_Free12Gauge','R2v4_M3D_WarmP1_DualFreeGauge','DA3_Direct']
LABEL = dict(zip(ARMS, ['M3D-2A','SafeP1+Free12','WarmP1+DualFree','DA3-ref']))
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
        pairs = [(a, b, 'V4_MINUS_STAGE2A_PARENT') for a, b in PARENT.items()]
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

    post=json.loads((HERE/'POST_SEAL_RECHECK.json').read_text(encoding='utf-8'))
    adaptation=json.loads((HERE/'SCORER_ADAPTATION_AUDIT.json').read_text(encoding='utf-8'))
    protocol=json.loads((HERE/'SCORING_PROTOCOL_RECHECK.json').read_text(encoding='utf-8'))
    coverage=read(HERE/'numerical_audit/MASK_COVERAGE_COUNTERFACTUAL.csv')
    eligible=[g['arm'] for g in gates if g['numeric_gates_pass']]
    assert all(len(g['checks'])==14 for g in gates)
    eligibility=dict(status='CANARY_NUMERIC_QUALIFICATION_COMPLETE',eligible_arms=eligible,
        per_arm=[dict(arm=g['arm'],passed=sum(c['passed'] for c in g['checks']),total=14,
            eligible_for_stage2c=g['numeric_gates_pass']) for g in gates],
        Stage2C_started=False,execution_scope='Complete v4 sealing and delivery first; no Stage2C run is executed',
        qualification_scope='Single-seed eight-sequence development canary, not general robustness proof')
    write(HERE/'scoring/STAGE2C_ELIGIBILITY.json',eligibility)
    final=[r for r in comparisons if r['stage']=='final_full' and r['support']=='OWN_OUTPUT_SUPPORT']
    safe,warm=ARMS[1],ARMS[2]
    better=sum(num(own[(s,safe,'final_full')],'se3_ate_rmse')<num(own[(s,warm,'final_full')],'se3_ate_rmse') for s in seqs)
    all_supports_equal=all(abs(num(own[(s,a,'final_full')],k)-num(lookups['INTERSECTION_OF_ALL_FOUR_METHODS'][(s,a,'final_full')],k))<1e-10
        for s in seqs for a in ARMS for k in ['se3_ate_rmse','sim3_ate_rmse'])
    night='train_010_00245-00308';dt3='downtown3'
    n_safe=own[(night,safe,'final_full')];n_base=own[(night,ARMS[0],'final_full')]
    n_sim3_change=100*(num(n_safe,'sim3_ate_rmse')/num(n_base,'sim3_ate_rmse')-1)
    lines=['# Stage 2B-v4 Focused Route-2：16次完整轨迹实验','',
        '**结论：SafeP1+Free12Gauge通过全部14/14数值门禁；WarmP1+DualFreeGauge通过12/14。两臂最终完整SE3 ATE均在8/8序列下降。**','',
        '**SafeP1具备进入Stage 2C的预注册数值资格；本轮先完整封存、出包并汇报，Stage2C_started=false。** WarmP1未通过Bonn和Downtown3的Sim3退化门禁。','',
        f'SafeP1在{better}/8条最终完整SE3优于WarmP1。夜景仍是实质限制：SafeP1的Night010 SE3为{num(n_safe,"se3_ate_rmse"):.6f} game units，Sim3相对父基线反而上升{n_sim3_change:.2f}%，对齐尺度仍为{num(n_safe,"alignment_scale"):.6f}。14项门禁检查的是实景精度与夜景/雪景锚定稳定性，并未给Night的GT形状误差设上限；通过门禁不能解释为夜景跟踪已经可靠。','',
        '唯一科学父基线是Stage 2A M3D_FocalFix。DA3_Direct只作为复用参考，没有DA3新运行。8条冻结序列×2臂、seed43，共16次新运行；复用16条M3D/DA3参考，共32条运行、每条三种输出。没有训练、父基线重跑、多种子扩跑或Stage2C执行。','',
        '**电源策略：始终KEEP_REMOTE_ONLINE，未关机、销毁、重启或重新分配实例。** 最终检查见POWER_POLICY_FINAL_CHECK.json。','',
        '## 精确实现与冻结纪律','',
        '- 唯一算法替换是SLAM.backend。未替换DepthVideo.ba或droid_backends.ba，包括只读日志层也不包装这两个入口；启动前和运行结束均验证原函数对象身份。',
        '- Final BA内临时使用sys.setprofile记录实际C调用；冻结DepthVideo.ba的AST将CUDA参数20直接绑定到cfg.gamma_depth，并由metric_depth_reg选择zeros/mono_disps。CPU真实实参绑定检查与远端真实pybind参数拒绝探针共同验证该记录方式。finally恢复原profiler，在线和Filler期间不安装此观察器。',
        '- 沿用父协议的只读RGB/K、首次释放与无损存储采集。首次释放依据冻结Frontend.__call__的精确更新条件self.is_initialized and self.t1 < counter，而非BA拦截计数。',
        '- 共享CleanStatic只在pre-Final快照计算一次：mono范围[0.020,5]、原生U权重>=0.5、有限几何>0.020、abs(log(m/d_pre))<=1.25；nonsky计数>=64时静态比例>=0.45。少于3帧通过只关闭帧门控；全序列不足64像素时回退到nonsky静态候选。',
        '- SafeP1：隔离克隆先验，7次锚定BA、gamma=min(base,0.005)；随后metric=False、gamma=0，12次Free BA。WarmP1：4次相同锚定BA；随后metric=False、gamma=0，分别重构图执行7次和12次Free BA。',
        '- Bonn/Walking原始base gamma为0.001，故Pass1保持0.001；两条Downtown及VIPER为0.01，故Pass1使用0.005。两臂均以d_p1为锚，单一尺度median(d_final/d_p1)夹紧至[0.05,20]，同步变换低/高分辨率视差及w2c平移并set_dirty。',
        '- finally完整恢复原始mono_disps storage/values、cfg gamma、metric标志、profiler及临时上下文；Gauge在backend返回、视频保存与Filler之前完成。没有在线清洗、初始化改写、ConflictMask、ScaleTether、MicroTail、额外clamp或U/W修改。',
        '- 本地CPU16组、远端CPU17组全部通过，均不初始化CUDA、不读取GT。远端额外一组为真实Linux pybind零参数拒绝探针，不执行内核。GPU前PRE_GPU_CODE_SEAL封存代码；16次实际C调用审计全部通过。',
        '- 使用已部署RTX3090 24GB、torch2.1.0+cu118及GAMECAM_SINGLE_PROCESS_TRACKING=1。111个冻结文件及两枚CUDA扩展前后哈希一致；零CUDA/C++修改和重编译。','',
        '## 封存与评分顺序','',
        f'- 16/16成功并回传后，PRE_GT_SEAL覆盖428文件，SHA256：`{post["seal_sha256"]}`。随后逐文件复核、GPU前代码核验、80个父基线引用文件核验全部通过。',
        f'- 首次v4评分源码适配时间unix={adaptation["created_unix"]}，晚于输出封存时间unix={adaptation["matrix_sealed_unix"]}。封存前未读GT、未读取或拟合已评分轨迹，也未改变或新增评分逻辑。',
        '- 独立评分只适配两臂名称、428文件封存状态及模块标签。度量函数和嵌套score函数AST完全相同；14项门禁循环AST与v3完全相同，没有事后新增或放宽门禁。',
        f'- 48条复用参考输出的SE3/Sim3/尺度/路程比精确复现v3原值，最大差{protocol["max_baseline_metric_difference"]}。全指标与RPE均保留：96行完整支持、96行共同支持、192行尺度补充、96行唯一父基线对照、48行两策略对照。','',
        '## 方法与最终完整轨迹','',
        table(ARMS,[('表内名称',lambda a:LABEL[a]),('实际名称',lambda a:a)]),'',
        'ATE越低越好。真实序列单位m，VIPER为game units，不能与真实米制数据混合平均。SE3消除整体刚体坐标系差异；Sim3另拟合一个全局尺度，其ATE反映去除整体尺度后的轨迹形状残差，并非深度图误差。','',
        f'全部final_full均覆盖100%输入帧；完整与四方法交集最终完整指标相同：{all_supports_equal}。Downtown1的GT关联支持为689/1427，Downtown3为682/1438，这是GT时间戳匹配限制，不是预测缺帧。在线与终态关键帧集合可不同，另列完整与交集两套表。','']
    for support,lookup in lookups.items():
        for domain,label in [('real','真实序列（m）'),('viper','VIPER（game units）')]:
            selected=[s for s in seqs if domains[s]==domain]
            lines += ['### '+support+' — '+label,'',table(selected,[('序列',lambda s:SHORT.get(s,s))]+
                [(LABEL[a],lambda s,a=a:fmt(num(lookup[(s,a,'final_full')],'se3_ate_rmse'))) for a in ARMS]),'']
    lines += ['## 唯一父基线对照','',
        '百分比为新值/父基线−1，负数表示ATE下降；abs(log尺度)差为新值减父基线，负数表示对齐尺度更接近1。','',
        table(final,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['arm']]),
            ('SE3变化%',lambda r:f'{r["se3_change_percent"]:+.2f}'),('Sim3变化%',lambda r:f'{r["sim3_change_percent"]:+.2f}'),
            ('对齐尺度',lambda r:fmt(r['alignment_scale'])),('abs(log尺度)差',lambda r:f'{r["abs_log_scale_difference"]:+.6f}')]),'']
    for gate in gates:
        count=sum(c['passed'] for c in gate['checks'])
        lines += ['### '+LABEL[gate['arm']], '',
            f'完整SE3下降{gate["complete_se3_lower_count"]}/8；数值门禁{count}/14，'+('**PASS**' if gate['numeric_gates_pass'] else '**FAIL**')+'。','',
            table(gate['checks'],[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('门禁',lambda r:r['criterion']),
                ('实测',lambda r:fmt(r['value'])),('阈值',lambda r:r['threshold']),('通过',lambda r:r['passed'])]),'']
    lines += ['## Final Sim3与尺度','',
        table([own[(s,a,'final_full')] for s in seqs for a in ARMS],
            [('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['method']]),
             ('SE3',lambda r:fmt(num(r,'se3_ate_rmse'))),('Sim3',lambda r:fmt(num(r,'sim3_ate_rmse'))),
             ('对齐尺度',lambda r:fmt(num(r,'alignment_scale')))]),'',
        '## 两种Final策略对照','',
        '下表WarmP1减SafeP1。两者共享1.25阈值和0.005上限；同时改变锚定步数及后续Free BA构图/迭代预算，属于两个策略的联合对照，不能把差异单独归因于某一个因素。单次GPU数值波动仍需后续重复验证。','',
        table([r for r in attribution if r['stage']=='final_full' and r['support']=='OWN_OUTPUT_SUPPORT'],
            [('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('SE3绝对差',lambda r:f'{r["se3_difference"]:+.6f}'),
             ('SE3变化%',lambda r:f'{r["se3_change_percent"]:+.2f}'),('Sim3变化%',lambda r:f'{r["sim3_change_percent"]:+.2f}')]),'',
        '## 筛选覆盖反事实','',
        '封存后在同一份本轮pre-Final张量快照上，分别调用冻结v3阈值0.50函数与v4阈值1.25函数。未向分析提供GT，未运行新的SLAM或改变任何实验参数；该比较只隔离像素分类覆盖，不能证明轨迹收益的单独因果来源。','',
        table(coverage,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['arm']]),
            ('0.50保留',lambda r:r['old_kept_pixels']),('1.25保留',lambda r:r['new_kept_pixels']),
            ('恢复像素',lambda r:r['restored_pixels']),('静态候选保留%',lambda r:f'{100*num(r,"new_static_retained_fraction"):.3f}'),
            ('CPU−GPU计数',lambda r:r['CPU_GPU_kept_difference'])]),'',
        '本轮Bonn两臂分别恢复69/70个像素；Night分别恢复7,457/7,629个，静态候选保留率约99.60%/99.39%。这些是本轮快照上的实测值，不能直接沿用执行前的3像素、7,903像素或96.4%估计。全部CPU重算保留数与实际GPU记录一致。静态候选由原生U阈值定义，不是语义或GT动态标签。','',
        '## 三阶段与两套支持详细指标','',
        'online_keyframes为前端首次释放；final_keyframes为Final后的关键帧；final_full为Filler完整输出。在线算法未改；在线指标的数值差异不应归因于尚未执行的Final适配器。共同支持控制时间戳集合差异，不能消除GPU浮点非确定性。','']
    fields=[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['method']]),
        ('阶段',lambda r:r['stage']),('GT配对',lambda r:r['gt_matched_pose_count']),
        ('SE3',lambda r:fmt(num(r,'se3_ate_rmse'))),('Sim3',lambda r:fmt(num(r,'sim3_ate_rmse'))),
        ('对齐尺度',lambda r:fmt(num(r,'alignment_scale'))),('abs(log尺度)',lambda r:fmt(abs(math.log(num(r,'alignment_scale')))))]
    for support,lookup in lookups.items():
        lines += ['### '+support,'',table([lookup[(s,a,st)] for s in seqs for a in ARMS for st in STAGES],fields),'']
    lines += ['## 调度、Gauge与资源','',
        table(numerical,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:LABEL[r['arm']]),
            ('P1步数',lambda r:r['pass1_steps']),('Free调用',lambda r:r['pass2_calls']),('P1gamma',lambda r:r['gamma_depth_pass1']),
            ('P1像素',lambda r:r['pass1_px_kept']),('s_restore',lambda r:fmt(num(r,'s_restore'))),
            ('Final/pre',lambda r:fmt(num(r,'final_pre_disp_ratio'))),('耗时s',lambda r:f'{num(r,"seconds"):.2f}'),
            ('采样峰值MiB',lambda r:r['peak_gpu_mib'])]),'',
        '耗时包含加载、跟踪、采集、Final BA、保存与Filler，不含传输。nvidia-smi每2秒采样可能漏掉瞬时峰值，不能据此宣称原版实时速度。Final/pre是逐像素视差比的中位数，不等于两个中位数之比或GT轨迹尺度比。','',
        '## 判断与阶段边界','',
        '1. **SafeP1+Free12Gauge作为Stage2C候选保留。** 它满足全部预注册14项数值门禁，包含四条真实序列的SE3绝对上限、SE3/Sim3最大5%退化限制，以及Night/Snow锚定范围。Downtown3 Sim3为0.132270 m，相对0.130085 m父基线约+1.68%，已在限制内。',
        '2. **WarmP1+DualFreeGauge不晋级。** Bonn Sim3约+7.05%、Downtown3约+8.36%，均超过5%；多一轮Free BA和更少锚定步数没有在本轮产生统一优势。',
        '3. **Night的内部锚定稳定性改进得到本轮支持，夜景精度仍有限。** Safe/Warm的Final/pre分别约0.9913/1.0656，均通过；Safe Night的SE3仅小幅下降，Sim3反而约+36.65%，对齐尺度仍约18.12。Warm夜景SE3/Sim3更低，但其真实场景门禁失败。',
        '4. **源码机制与轨迹根因分开解释。** 冻结CUDA公式C=Cii+m*gamma+(1−m)*eta已只读确认。m=1时eta仍不参与，提高gamma是增加条件阻尼系数，未改变CUDA结构。筛选阈值、gamma和Gauge夹紧范围在v4共同改变，当前不能把轨迹改善严格归于单一根因。',
        '5. 本轮只改变结束后的Final BA，没有新增在线尺度状态或在线运动修正，不能宣称在线漂移抑制已验证。八条开发序列和单seed43尚不足以证明多种子稳定性或域外泛化。',
        '6. 按用户要求先完整出包封存并报告资格。SafeP1为数值合格候选；Stage2C_started=false，未训练、扩跑或启动下一阶段；服务器保持在线。','',
        '完整指标及RPE：scoring/ALL_TRAJECTORY_METRICS.csv、COMMON_SUPPORT_METRICS.csv。尺度补充：SUPPORT_SUMMARY_METRICS.csv；父基线对照：BASELINE_COMPARISONS.csv；两策略对照：ARM_COMPARISON.csv；14项门禁：ROUTE2_GATE_ASSESSMENT.json；资格：STAGE2C_ELIGIBILITY.json。','']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(HERE/'REPORT_COMPLETE.json',dict(status='REPORT_CREATED',time=time.time(),valid_runs=16,
        reused_baseline_runs=16,support_metric_rows=192,baseline_comparison_rows=96,arm_comparison_rows=48,
        numeric_gate_eligible_arms=eligible,GT_scored_after_seal=True,Stage2C_started=False,
        shutdown_after_delivery_requested=False))
    print('V4_REPORT_CREATED',[(g['arm'],sum(c['passed'] for c in g['checks']),14) for g in gates],flush=True)


if __name__=='__main__':main()
