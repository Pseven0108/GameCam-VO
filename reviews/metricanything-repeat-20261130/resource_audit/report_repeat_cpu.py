"""Report the sealed multi-seed study, including all unfavorable conditions."""
import csv
import json
import pathlib
import sys
import statistics
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read, write, save_table


def rows(name):
    with (ROOT / 'results' / name).open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def number(value, digits=4):
    if value in (None, ''):
        return '—'
    return f'{float(value):.{digits}f}'


def markdown(columns, data):
    return '\n'.join(['| ' + ' | '.join(columns) + ' |', '| ' + ' | '.join(['---'] * len(columns)) + ' |'] +
                     ['| ' + ' | '.join(str(x) for x in row) + ' |' for row in data])


def main():
    assert read(ROOT / 'results/COMPLETE_STUDY_REVIEW.json')['status'] == 'PASS'
    if (ROOT / 'results/REPORT_REPEAT_COMPLETE.json').exists():
        raise RuntimeError('Report already sealed')
    p = read(ROOT / 'PROTOCOL.json')
    pairs = rows('PAIRED_NEW_SEEDS.csv')
    gates = rows('ENVIRONMENT_GATES.csv')
    metrics = rows('ALL_METRICS.csv')
    audits = rows('CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv')
    diagnostics = rows('DIAGNOSTIC_ASSOCIATION_SUMMARY.csv')
    completed = read(ROOT / 'SCHEDULE_COMPLETE.json')
    cn = dict(Day='白天', Night='夜间', Rain='雨天', Snow='雪天')
    summaries = []
    for gate in gates:
        group = [r for r in pairs if r['environment'] == gate['environment'] and r['scored'] == 'True']
        summaries.append(dict(environment=gate['environment'], scored_pairs=len(group),
            primary_improved_seeds=sum(float(r['improvement_fraction']) > 0 for r in group),
            median_improvement_fraction=gate['median_improvement_fraction'],
            mean_base_RMSE=statistics.mean(float(r['base_local_rmse']) for r in group) if group else None,
            mean_MA_RMSE=statistics.mean(float(r['ma_local_rmse']) for r in group) if group else None,
            minimum_emission_coverage_ratio=min(float(r['emission_coverage_ratio']) for r in group) if group else None,
            protected_metric_regression_seeds=sum(r['protected_regression_over_10_percent'] == 'True' for r in group),
            benefit_reproduced=gate['benefit_reproduced'],
            protected_and_coverage_pass=gate['protected_and_coverage_pass'],
            eligible_for_further_research=gate['eligible_for_further_research'], role=gate['role']))
    save_table(ROOT / 'results/ENVIRONMENT_SUMMARY.csv', summaries)
    headline = markdown(['环境', '改善种子数', '主误差改善中位数', '保护指标回退种子数', '预定后续研究门槛'],
        [[cn[r['environment']], f"{r['primary_improved_seeds']}/3", number(100 * float(r['median_improvement_fraction']), 2) + '%'
          if r['median_improvement_fraction'] else '—', r['protected_metric_regression_seeds'],
          ('通过' if r['eligible_for_further_research'] == 'True' else '未通过') if r['role'] == 'benefit_repeatability' else '负对照'] for r in summaries])
    primary = markdown(['环境', 'Seed', 'BASE RMSE', 'MA RMSE', '误差改善', 'MA/BASE输出覆盖率', '保护项回退>10%'],
        [[cn[r['environment']], r['seed'], number(r.get('base_local_rmse')), number(r.get('ma_local_rmse')),
          number(100 * float(r['improvement_fraction']), 2) + '%' if r.get('improvement_fraction') else '—',
          number(r.get('emission_coverage_ratio'), 3), r.get('protected_regression_metrics') or '无'] for r in pairs])
    secondary = markdown(['环境', 'Seed', '最终SE3 ATE：BASE→MA', '最终原始RPE15：BASE→MA', '在线Sim3 ATE：BASE→MA'],
        [[cn[r['environment']], r['seed'], number(r.get('base_final_se3')) + ' → ' + number(r.get('ma_final_se3')),
          number(r.get('base_final_raw_rpe15')) + ' → ' + number(r.get('ma_final_raw_rpe15')),
          number(r.get('base_online_sim3')) + ' → ' + number(r.get('ma_online_sim3'))] for r in pairs])
    independent = read(ROOT / 'results/INDEPENDENT_REVIEW_CHECK.json')
    diagnostics_seal = read(ROOT / 'results/DIAGNOSTICS_COMPLETE.json')
    resource_rows = []
    for r in completed['outcomes']:
        out = ROOT / 'outputs' / r['task']
        g = read(out / 'RESOURCE_GUARD.json')
        if not g.get('samples'):
            continue
        native = [json.loads(line) for line in (ROOT / 'logs' / (r['task'] + '_linux_memory.jsonl')).read_text().splitlines()]
        resource_rows.append(dict(environment=r['environment'], seed=r['seed'], arm=r['arm'], status=r['status'],
            seconds=r['seconds'], initial_available_commit_GiB=g['samples'][0]['available_commit_bytes'] / 1024**3,
            initial_available_physical_GiB=g['samples'][0]['available_physical_bytes'] / 1024**3,
            minimum_available_commit_GiB=g['minimum_available_commit_bytes'] / 1024**3,
            minimum_available_physical_GiB=g['minimum_available_physical_bytes'] / 1024**3,
            peak_native_RSS_GiB=max(s['worker_memory_bytes'].get('VmRSS', 0) for s in native) / 1024**3,
            peak_native_VmSwap_GiB=max(s['worker_memory_bytes'].get('VmSwap', 0) for s in native) / 1024**3))
    save_table(ROOT / 'results/RESOURCE_SUMMARY.csv', resource_rows)
    geometry = [r for r in diagnostics if r['feature'] == 'geometry_advantage_ma']
    geom_table = markdown(['环境', '有效运动对', 'Spearman（描述性）', '几何/后续运动收益符号一致率'],
        [[r['environment'], r['samples'], number(r.get('spearman_descriptive_only'), 3),
          number(100 * float(r['sign_agreement_fraction']), 1) + '%' if r.get('sign_agreement_fraction') else '—'] for r in geometry])
    eligible = [cn[g['environment']] for g in gates if g['eligible_for_further_research'] == 'True']
    verdict = ('、'.join(eligible) + '通过了既定的局部后续研究门槛。') if eligible else '白天、雨天均未通过既定后续研究门槛。'
    parent = pathlib.Path(p['historical_reference']['root'])
    with (parent / 'results/ONLINE_PRIMARY.csv').open(encoding='utf-8-sig', newline='') as handle:
        historical = list(csv.DictReader(handle))
    historic_rows = []
    for w in p['windows']:
        group = {r['arm']: r for r in historical if r['environment'] == w['environment'] and r['stage'] == 'CAUSAL_EMITTED_COMMON_KF'}
        b = float(group['BASE']['adjacent_common_kf_raw_translation_rmse'])
        m = float(group['MA']['adjacent_common_kf_raw_translation_rmse'])
        historic_rows.append([cn[w['environment']], number(b), number(m), number(100 * (1 - m / b), 2) + '%'])
    historical_table = markdown(['环境', '历史seed43 BASE', '历史seed43 MA', '历史改善率'], historic_rows)
    report = f'''# MetricAnything 无提示学生深度：24组多种子复验

2026-11-30，Asia/Shanghai；若运行跨日，以各原始日志UTC记录为准。

本轮固定四个既有VIPER 64帧窗口，BASE/MA两种方法，seed44/45/46三个新种子。{completed['completed']}/24组完整成功，算法失效{completed['algorithm_failures']}组。{verdict}这些门槛用于判断是否继续开发；不是通用优越性或泛化证明，原seed43先导实验的整体失败判定不改变。

{headline}

白天在三个新种子上均显著降低在线原始运动误差，最终SE3 ATE和RPE15也一致降低，支持继续针对该已知窗口研究。雨天收益较小但三个种子方向一致，保护项均通过。夜间仅有约2%的局部主误差改善，整体轨迹误差仍很大；不能称为夜间问题已修复。雪天三个种子原始主误差均变差，最终SE3 ATE和RPE15均超过10%回退，是必须保留的反例。雪天在线Sim3 ATE改善不能抵消原始运动和保尺度指标退化；尺度对齐可能掩盖此类差异。

改善率为 `1-MA/BASE`，正值表示误差下降。均使用实际在线输出、两方法共同关键帧上相邻运动的原始相对平移RMSE；没有Sim3尺度对齐。平移采用VIPER游戏坐标单位，不解释为经验证的物理米。不同种子可能有不同共同时间戳和帧间隔，不能把三个数字当作完全相同运动对的重复测量。

## 逐种子主结果

{primary}

共同时间戳、间隔和点数见 `results/*_COMMON_TIMESTAMPS.json` 与 `PAIRED_NEW_SEEDS.csv`。输出覆盖率为MA在线发出关键帧数/BASE发出关键帧数；不是共同关键帧覆盖率。初始化输入、平均/最大输出延迟见 `CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv`。

## 历史seed43参考，不参与新门槛

{historical_table}

来源为父先导实验已封存的ONLINE_PRIMARY.csv。本轮只新增seed44/45/46，不将历史选择过的窗口或seed43当作独立验证。四个窗口在先导阶段已经观察过，多种子一致性只回答随机性复现问题，不回答跨新场景泛化。

## 保护指标和离线轨迹

{secondary}

在线Sim3 ATE允许整体尺度对齐；最终SE3 ATE保留尺度误差；原始RPE15保持原始尺度。最终64帧轨迹包含Final BA及Filler，不能标成在线结果。完整Sim3/SE3 ATE、RPE1/15/60、旋转、路程比见 `ALL_METRICS.csv`。白天要求3/3改善且中位改善≥20%，雨天要求至少2/3改善≥5%且中位改善≥5%；还要求每种子三个保护指标不恶化>10%、输出覆盖率≥0.90且无完成率回退。夜间/雪天是保留的负对照。

## CPU失效诊断

{geom_table}

无GT特征先独立封存，再关联后续运动误差，共{diagnostics_seal['future_motion_pairs']}个符合因果时间顺序的运动对。几何诊断固定严格早于特征时刻的BASE历史位姿，对两种深度使用相同源采样点和共同有效区域，未拟合尺度或重跑BA。BASE位姿可能偏向原生深度，也包含自身误差；静态场景假设受动态物体影响。相邻运动对共享状态，三个种子共享四个图像序列，相关系数与符号一致率仅是描述，不能作为独立样本的统计验证或路由阈值依据。未训练选择器，未实现接受/回退、融合或尺度校正。

现有共同历史位姿几何信号没有表现出足够稳定的运动收益判别能力：整体符号一致率约41.6%，白天约22.2%、雨天约58.1%；环境之间不一致。它不能直接支持上线动态切换深度来源。这一结果也不证明所有几何判据无效，因为参考位姿存在BASE偏向，且没有新场景验证。最有依据的保留成果是白天/雨天深度替换的多种子收益及雪天反例，尚未形成可靠的在线接受/回退模块。

## 本地资源与中断保留

旧尝试及R2各有一次工程资源中断，均没有完整轨迹，未混入这24组精度比较。用户释放资源后，本R3首组在约20GiB可用提交内存和约7GiB可用物理内存下完成。全部完成组的最低提交余量为{min(r['minimum_available_commit_GiB'] for r in resource_rows):.2f} GiB、最低物理余量为{min(r['minimum_available_physical_GiB'] for r in resource_rows):.2f} GiB。第一组成功不等于整机物理内存最低要求；操作系统、WSL、驱动及其他应用共同影响资源。

第一组后仅在主机资源保护器中加入“新工作进程启动前最多等待60秒回收资源”；启动门槛仍为16GiB提交余量与6GiB物理余量，运行停止线仍为2GiB提交余量/0.75GiB物理余量。第一组原始代码锁和保护器保存在 `resource_audit`；后续23组使用新的工程代码锁，锁继承链逐项核验。科学源码、协议、深度缓存及算法参数一致。没有修改分页文件、WSL设置或驱动，没有结束无关应用或操作远端A5任务。

原始资源采样和每组峰值见 `RESOURCE_SUMMARY.csv`、逐组 `RESOURCE_GUARD.json` 及Windows/Linux内存JSONL。跟踪使用既有缓存，耗时不包含深度模型完整推理，不能声称端到端实时速度。

## 复核和交付

所有24个条件先封存终态，CPU评分才读取GT；256帧MA先验支持和值审计通过；原生BA旁路调用不修改张量或RNG。主RMSE独立重算{len(independent['independent_online_RMSE_checks'])}次，配对初始RNG一致，主指标改善率与预定门槛独立复核通过。历史seed43仅作外部参考，不参与新门槛。完整轨迹及在线输出CSV为{completed['completed'] * 2}份。

入口：`PROTOCOL.json`、`results/SCORING_COMPLETE.json`、`results/DIAGNOSTICS_COMPLETE.json`、`results/COMPLETE_STUDY_REVIEW.json`。本阶段未启动新窗口实验、训练或远端任务。后续是否研究某个环境，应同时考虑收益复现、保护指标和失效诊断，不能单看主RMSE。
'''
    (ROOT / 'FINAL_REVIEW.md').write_text(report, encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figures = ROOT / 'figures'
    figures.mkdir(exist_ok=False)
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none', 'pdf.fonttype': 42})
    fig, axes = plt.subplots(1, 4, figsize=(12.4, 3.6))
    for ax, w in zip(axes, p['windows']):
        group = [r for r in pairs if r['environment'] == w['environment'] and r['scored'] == 'True']
        for arm, color, marker in [('BASE', '#515a65', 's'), ('MA', '#127b8e', 'o')]:
            key = 'base_local_rmse' if arm == 'BASE' else 'ma_local_rmse'
            ax.plot([int(r['seed']) for r in group], [float(r[key]) for r in group],
                    label=arm, color=color, marker=marker, linewidth=1.8, markersize=5)
        ax.set_title(w['environment'])
        ax.set_xticks([44, 45, 46])
        ax.set_xlabel('Random seed')
        ax.grid(axis='y', color='#e4e8ec', linewidth=.7)
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel('Raw local translation RMSE (game units)')
    axes[-1].legend(frameon=False)
    fig.suptitle('MetricAnything repeatability: common emitted-keyframe motion; lower is better', fontsize=12)
    fig.tight_layout(rect=(0, .03, 1, .92))
    for ext in ['png', 'svg', 'pdf']:
        fig.savefig(figures / ('online_local_rmse.' + ext), dpi=180, bbox_inches='tight')
    plt.close(fig)
    write(ROOT / 'results/REPORT_REPEAT_COMPLETE.json', dict(status='COMPLETE',
          environment_summaries=summaries, plotted_data='PAIRED_NEW_SEEDS.csv', resource_conditions=len(resource_rows),
          plot_files=['figures/online_local_rmse.' + ext for ext in ['png', 'svg', 'pdf']],
          scientific_scope_expanded=False))
    (ROOT / 'EXECUTION_STATUS.md').write_text('# MetricAnything复验已完成\n\n24组均具备终态；'
        + str(completed['completed']) + '组完整成功。CPU评分、失效诊断与独立复核完成。详见FINAL_REVIEW.md。原中断证据保留。\n', encoding='utf-8')
    print(json.dumps(dict(status='REPORT_COMPLETE', environment_summaries=summaries), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
