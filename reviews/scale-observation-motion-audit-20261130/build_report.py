"""Source-grounded Chinese review of observation guidance, not new SLAM scores."""
import csv
import numpy as np
from common import ROOT,HISTORY,read,write,sha


def md_table(headers,rows):
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,row))+'|' for row in rows])


def csv_rows(name):
    with (ROOT/'results'/name).open(encoding='utf-8-sig',newline='') as handle:
        return list(csv.DictReader(handle))


def number(value, digits=2):
    return f'{float(value):.{digits}f}' if value not in [None,''] else '无'


def main():
    complete=read(ROOT/'results/COMPLETE.json')
    assert complete['status']=='COMPLETE' and read(ROOT/'results/SCALAR_REPLAY_CHECKS.json')['status']=='PASS'
    summary=csv_rows('SUMMARY.csv')
    association=csv_rows('ASSOCIATIONS.csv')
    sensitivities=csv_rows('AMPLITUDE_SENSITIVITY.csv')
    strata=csv_rows('STRATA.csv')
    details=read(ROOT/'results/FINDINGS.json')['diagnostics']
    calibrations=read(ROOT/'results/INITIAL_GT_CALIBRATION_DIAGNOSTIC.json')
    environments=['Day','Night','Rain','Snow']
    names=dict(Day='白天',Night='夜间',Rain='雨天',Snow='雪天')
    def get(env,policy,cohort='NEXT_RETAINED_OUTPUT',stratum='ALL'):
        return next(r for r in summary if r['environment']==env and r['policy']==policy and r['cohort']==cohort and r['stratum']==stratum)
    lines=['# 尺度观测能否正确指导运动修正：封存前缀CPU审查','',
        '2026-11-30。状态：**CPU审查完成；没有新增推理、SLAM、BA或GPU运行。**', '',
        '**结论：当前尺度观测不能作为跨场景可靠的运动修正指令。白天有较强信号；夜间主要受非尺度误差限制；雨天存在“方向对但幅度过大”；雪天有可用尺度信号，但时变尺度处理和真实闭环接入尚未取得稳定收益。**','',
        '**本报告表中的修正收益属于冻结运动向量的离线诊断，不是新运行的SLAM成绩。** 我们只用旧前缀中的观测形成建议，再用GT评价它能否降低已有原版运动的误差；没有把GT用于在线算法，也没有把 `s*v` 当作已验证的原生UBA响应。','',
        '## 1. 证据与审查范围','',
        f"复用已发布R3的四个VIPER Train窗口、seed43：Day004、Night010、Rain031、Snow034，各64输入帧。共读取{complete['baseline_events']}次BASE观测事件，去重后得到88个“最新已优化运动”配对和87个“下一次实际保留关键帧输出”配对，共{complete['unique_pair_cases']}个案例、{complete['scalar_action_evaluations']}次标量动作评价。夜间有12个、雨天有2个重复历史配对被去重；当前候选未保留的15次事件不补造输出。",'',
        f"核验{complete['input_files']}个实际使用输入：453项与原公开评审及稠密证据清单的历史哈希一致；另4个GT文件在本审查中单独锁定，并通过重算原64帧Sim3/SE3 ATE和原始RPE15验证评分兼容。所有输入在审查后逐项保持同一哈希。",'',
        '输入限定为前端当时的状态；不借用Final BA或Filler状态。原版Metric3D缓存只用于补充观测源比较。四个窗口都是已使用的开发数据，并非新的盲测。相邻运动和观测窗口仍存在时间相关性，因此不报告独立样本显著性或p值。','',
        '## 2. 旧的距离比判断为什么不够','',
        '设原版相对位移为 v，GT相对位移为 g，两者都转到各自上一相机坐标系。仅比较距离得到 `||g||/||v||`，它没有考虑方向。完整三维位移误差为：','',
        '`E(s) = ||s v − g||² = A s² − 2 B s + C`，其中 `A=v·v, B=v·g, C=g·g`。','',
        '沿现有位移方向的无约束最优尺度是 `s*=B/A`；原修正上限内的最优尺度是 `clip(s*,0.8,1.25)`。当 `B≤0` 时，运动已相向或正交，正尺度不能把它旋转到正确方向。例：v=(1,0,0)、g=(0,2,0)，距离比建议放大2倍，但误差平方会从5升至8。','',
        '因此，旧报告的“窗口深度比与窗口GT距离比符号相反比例”仍是描述统计，**不能直接当作运动修正方向准确率**。本报告改用同一对运动的向量目标，并且分开评价局部梯度方向和完整步长收益。方向准确率仅统计实际提出动作且最优尺度偏离1至少2%的配对；这些GT条件仅用于审查分层。','',
        '7项CPU数学检查通过：投影尺度不变性、深度/逆深度方向、方向错误反例、负最优尺度、过冲、小运动除零和固定观测单位因子的诊断消除。相机变换还独立用4×4矩阵求逆核对；最大误差约5.7e−14。全部1726个动作的内积误差公式与实际三维向量计算一致，最大差约1.2e−13。','',
        '## 3. 过去观测能否指导下一次前端输出','',
        '主表使用UNI_SHARED：在同一BASE前缀上复用原Huber共用尺度状态及[0.8,1.25]上限。观测只读此前已优化关键帧；目标是本次输入结束后原版实际保留的新关键帧与其前驱的运动。它衡量对原版下一次输出残余误差的预测相关性，不是同状态UBA反事实实验。','',
        md_table(['环境','配对数','方向正确/有效方向样本','完整动作有益/全部','冻结运动RMSE前→后','代理RMSE变化'],
            [[names[e],get(e,'UNI_SHARED')['samples'],
              f"{next(d for d in details if d['environment']==e)['correct_gradient_samples']}/{next(d for d in details if d['environment']==e)['direction_samples']}",
              f"{next(d for d in details if d['environment']==e)['beneficial_samples']}/{get(e,'UNI_SHARED')['samples']}",
              number(get(e,'UNI_SHARED')['before_rmse'],4)+' → '+number(get(e,'UNI_SHARED')['after_rmse'],4),
              number(get(e,'UNI_SHARED')['rmse_change_percent'])+'%'] for e in environments]),'',
        '白天方向40/40正确，37/40完整动作有益。夜间仅3/15有效方向正确、2/16动作有益。雨天16/23方向正确，但只有9/23动作有益，其中7个案例是“方向正确、完整动作却使误差变大”。雪天6/8动作有益，但样本很少。','',
        md_table(['环境','共用状态代理RMSE变化','时变source状态代理RMSE变化','Metric3D同源共用状态变化'],
            [[names[e],number(get(e,'UNI_SHARED')['rmse_change_percent'])+'%',number(get(e,'UNI_TEMP_SOURCE')['rmse_change_percent'])+'%',number(get(e,'METRIC_SHARED')['rmse_change_percent'])+'%'] for e in environments]),'',
        '时变source策略取相对运动源关键帧的尺度，遵循源深度与相对平移的统一尺度关系；原生双向图同时受多个帧影响，故这仍只是信息诊断。Metric3D同源观测在白天明显误导、雪天有益，说明也不能默认原版自身的深度比就是可靠尺度传感器；它已参与原版深度正则，不能作为独立测量解释。本审查没有运行“纯Metric3D在线尺度”新算法。','',
        '最新已优化运动的对照（不同于下一次输出）也全部保留：','',
        md_table(['环境','配对数','UNI_SHARED有益比例','UNI_SHARED代理RMSE变化'],
            [[names[e],get(e,'UNI_SHARED','LATEST_SETTLED')['samples'],number(100*float(get(e,'UNI_SHARED','LATEST_SETTLED')['benefit_fraction']),1)+'%',number(get(e,'UNI_SHARED','LATEST_SETTLED')['rmse_change_percent'])+'%'] for e in environments]),'',
        '## 4. 哪些误差本来就不能靠尺度修复','',
        '逐配对用GT选最优正尺度，仅作为最乐观的误差下界；它没有地图连续性限制，也不可部署。下面“可消除比例”是位移**平方误差SSE**比例，不是RMSE下降比例，采用本轮游戏单位评分约定。','',
        md_table(['环境','中位运动方向误差','正尺度最优可消除SSE比例','[0.8,1.25]最优动作RMSE变化'],
            [[names[e],number(next(r for r in association if r['environment']==e and r['cohort']=='NEXT_RETAINED_OUTPUT')['median_motion_angle'])+'°',
              number(100*float(get(e,'UNI_SHARED')['positive_scale_repairable_SSE_fraction']))+'%',number(get(e,'GT_VECTOR_ORACLE_DIAGNOSTIC')['rmse_change_percent'])+'%'] for e in environments]),'',
        '夜间即使允许逐配对使用无上限的最优正尺度，也只可消除约3.34%的SSE；两个配对出现非正最优尺度。故该批固定运动的主要误差不能由尺度单独修复。雨天最优正尺度只可消除约15%的SSE；少数方向错误样本可主导平方误差，不能只凭中位方向误差约3.68°判断全体都适合尺度修复。白天、雪天则保留很大的纯尺度修复空间。','',
        '即使使用GT距离比，夜间受限动作的RMSE仍增加约0.17%；使用向量最优目标才降低约0.50%。这直接说明“把路程调对”不必然使位移向量更准。','',
        '## 5. 雨天主要还有幅度问题','',
        '雨天推荐尺度中位数为0.8，而向量最优尺度中位数约0.940。对已冻结建议做预先固定的CPU敏感性网格 `s_eta=exp(eta*log(s))`，所有窗口、所有eta均报告；不据此选择部署参数或宣布新SLAM成绩。','',
        md_table(['环境','η=0','η=0.1','η=0.25','η=0.5','η=1'],
            [[names[e]]+[number(next(r for r in sensitivities if r['environment']==e and r['policy']=='UNI_SHARED' and abs(float(r['eta'])-eta)<1e-10)['rmse_change_percent'])+'%' for eta in [0,.1,.25,.5,1]] for e in environments]),'',
        '雨天从完整建议的+7.38%退步，变为η=0.1时约−0.31%的微小改善，表明过冲确实贡献了损害；但这点改善很小，不能据此声称问题已解决。夜间所有正向缩步仍不改善整体RMSE，说明仅缩小步长也不够。','',
        '## 6. 能否仅归因于固定单位偏差','',
        '深度模型单位未独立标定到游戏单位，因此不把原始符号相反直接解释为像素深度错误。固定乘法单位因子只给log观测增加常数，不改变其时间排序；去重后的“观测与正向量最优尺度”Spearman相关在白天约0.617，夜间−0.055、雨天0.022、雪天0.095。样本少且相关，不作显著性推断；雪天所需尺度本身几乎恒定，低相关也不意味着不能修复固定偏置。','',
        '进一步用第一个历史窗口的GT向量最优尺度确定一次常量偏置，随后只评价源时间戳晚于该窗口的配对。此诊断使用初始GT，**不可作为可部署方案**；它吸收场景偏差和初始地图误差，不是独立物理单位标定。','',
        md_table(['环境','后续配对数','固定初始GT尺度：RMSE变化','固定偏置后的观测：RMSE变化','校准观测触边比例'],
            [[names[e],get(e,'INITIAL_ORACLE_CONSTANT_DIAGNOSTIC',stratum='INITIAL_CALIBRATION_HOLDOUT')['samples'],
              number(get(e,'INITIAL_ORACLE_CONSTANT_DIAGNOSTIC',stratum='INITIAL_CALIBRATION_HOLDOUT')['rmse_change_percent'])+'%',
              number(get(e,'UNI_INITIAL_ORACLE_BIAS_DIAGNOSTIC',stratum='INITIAL_CALIBRATION_HOLDOUT')['rmse_change_percent'])+'%',
              number(100*next(d for d in details if d['environment']==e)['calibrated_diagnostic_at_bound_fraction'],1)+'%'] for e in environments]),'',
        '单次初始偏置不能得到跨场景稳定修复。夜间、雨天两种校准策略全部饱和到上限，二者相同，不能据此排除更完整单位标定的作用。雪天固定尺度已取得诊断中大部分收益，时变观测只多提供很小增量，支持优先检查稳定尺度基准。','',
        '## 7. 小运动与低MAD是否能解释或筛掉问题','',
        '没有配对触发1e−6的运动除零阈值。剔除每窗口最小四分之一GT运动后的诊断如下；GT仅用于分析分层，不能作为在线门控。','',
        md_table(['环境','剩余配对','UNI_SHARED代理RMSE变化'],
            [[names[e],next(r for r in strata if r['environment']==e and r['cohort']=='NEXT_RETAINED_OUTPUT' and r['policy']=='UNI_SHARED' and r['stratum']=='MOTION_ABOVE_BOTTOM_QUARTILE')['samples'],
              number(next(r for r in strata if r['environment']==e and r['cohort']=='NEXT_RETAINED_OUTPUT' and r['policy']=='UNI_SHARED' and r['stratum']=='MOTION_ABOVE_BOTTOM_QUARTILE')['rmse_change_percent'])+'%'] for e in environments]),'',
        '夜间、雨天损害没有随小运动剔除而消失。低像素log-MAD也不是可靠性保证：夜间最低MAD四分位的4个动作全部有害；雨天最低MAD四分位6个动作的代理RMSE反而增加约98.69%。这些小样本反例不构成全局阈值，但足以否定“低MAD即可安全接入”的充分条件。未根据这些GT分数拟合门控。','',
        '## 8. 与真实BA结果如何对应','',
        'R3真实在线共同关键帧结果仍保持原样：共用尺度相对原版的局部位移RMSE变化为白天−28.26%、夜间+12.71%、雨天+4.82%、雪天+12.31%。它与本审查的冻结向量测试使用不同配对和不同状态，不能直接相减或把百分比当作同一指标。','',
        '雪天的观测在冻结BASE运动上存在收益，但闭环运行仍退步。这说明仅靠观察“尺度观测对不对”尚不足以解释系统结果：闭环会同时改变地图、观测本身、U、图连接和关键帧保留。没有证据把全部退化唯一归因于尺度观测或某一项BA反馈。','',
        '**现有R3快照不足以验证“同一BA初态下，加入该尺度目标究竟推动了什么方向”。** 缺少完整的逐调用target、weight、damping、edge索引、U及其他原生BA输入。没有为了补齐它而新运行GPU，也没有用CPU自写求解器冒充原生UBA。','',
        '后续优先顺序：先验证观测对三维运动误差的方向和幅度；夜间先检查几何可观测性，雨天检查过冲，雪天检查固定尺度基准及闭环响应。下一轮如需原生因果验证，应先采集少量预定调用的完整BA输入，再在同一初态对比原目标、零尺度目标和观测尺度目标；GT继续只评分，不进入目标生成。详见 NEXT_BA_REPLAY_CONTRACT.md。','',
        '## 9. 复核与交付','',
        '- PROTOCOL.json：审查范围、目标、分层和GT边界。',
        '- INPUT_LOCK.json：实际输入哈希；原始数据和既有结果保持不变。',
        '- results/CASES.csv：去重案例与A/B/C充分统计，不包含原始RGB或GT相机文件。',
        '- results/POLICY_ACTIONS.csv：每个动作、建议尺度、方向和误差变化。',
        '- results/SUMMARY.csv / STRATA.csv：所有策略、时序和分层结果。',
        '- results/AMPLITUDE_SENSITIVITY.csv：全部幅度网格结果。',
        '- results/SCALAR_REPLAY_CHECKS.json：1726个动作可由公开充分统计复算。','',
        '执行顺序：test_cpu.py → analyze_cpu.py → derive_findings.py → replay_checks.py → build_report.py。原始审查需要既有只读本地资产；标量成本复核仅需要随包CSV。已封存输出不可覆盖，复现应使用新目录。未建立独立窗口泛化、端到端实时性或新的原生BA因果效果。','']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(ROOT/'results/REPORT_RECEIPT.json',dict(status='COMPLETE',report_sha256=sha(ROOT/'FINAL_REVIEW.md'),
        primary_table_semantics='Frozen BASE next-output vector proxy, not new SLAM metrics'))
    print('REPORT_WRITTEN',ROOT/'FINAL_REVIEW.md')


if __name__=='__main__':
    main()
