"""Produce comparison tables/plots from sealed, independently scored results."""
import csv
import json
from pathlib import Path
import numpy as np
from control import HERE,write

ARMS=['Native','M3D_FocalFix','DA3_Direct','E1']
LABELS=['Native','M3D focal fix','DA3 direct','E1 (D=0)']
COLORS=['#687787','#e09633','#178c7d','#9a6caf']


def readcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def val(row,key):
    try:return float(row[key])
    except (ValueError,KeyError,TypeError):return None


def fmt(v,digits=6):return 'N/A' if v is None or not np.isfinite(v) else f'{v:.{digits}f}'


def table(rows,fields):
    out=['| '+' | '.join(k for k,_ in fields)+' |','|'+'|'.join(['---']*len(fields))+'|']
    for r in rows:out.append('| '+' | '.join(str(f(r)) for _,f in fields)+' |')
    return '\n'.join(out)+'\n'


def main():
    complete=json.loads((HERE/'scoring/SCORING_COMPLETE.json').read_text());assert complete['status']=='COMPLETE'
    rows=readcsv(HERE/'scoring/ALL_TRAJECTORY_METRICS.csv');common=readcsv(HERE/'scoring/COMMON_SUPPORT_METRICS.csv')
    meta=json.loads((HERE/'INPUTS_FROZEN.json').read_text());seqs=[s['sequence'] for s in meta['sequences']]
    lookup={(r['sequence'],r['method'],r['stage']):r for r in rows}
    figs=HERE/'figures';figs.mkdir(exist_ok=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':180,'pdf.fonttype':42})
    for domain,title,unit in [('real','Real sequences','m'),('viper','VIPER development windows','game units')]:
        selected=[s for s in seqs if next(m['domain'] for m in meta['sequences'] if m['sequence']==s)==domain]
        labels=[s.replace('train_004_01658-01721','Day').replace('train_010_00245-00308','Night').replace('train_031_00042-00105','Rain').replace('train_034_00956-01019','Snow') for s in selected]
        fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained')
        panels=[('final_full','se3_ate_rmse',f'Final full SE3 ATE ({unit})'),('online_keyframes','se3_ate_rmse',f'Online first-release SE3 ATE ({unit})'),('final_full','sim3_ate_rmse',f'Final full Sim3 ATE ({unit})'),('final_full','alignment_scale','Final full Sim3 alignment scale')]
        x=np.arange(len(selected));width=.18
        for ax,(stage,key,label) in zip(axes.flat,panels):
            for i,(arm,name,color) in enumerate(zip(ARMS,LABELS,COLORS)):
                values=[val(lookup.get((s,arm,stage),{}),key) for s in selected]
                xx=x+(i-1.5)*width
                ax.bar(xx,[np.nan if v is None else v for v in values],width,label=name,color=color)
            ax.set_xticks(x,labels,rotation=12);ax.set_title(label,loc='left',fontsize=11)
            ax.set_yscale('log');ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
            if key=='alignment_scale':ax.axhline(1,color='#333',linestyle='--',linewidth=.8)
        handles,names=axes[0,0].get_legend_handles_labels();fig.legend(handles,names,loc='outside upper center',ncol=4,frameon=False)
        # Panel titles and the reserved outside legend already identify this
        # comparison; omit an extra suptitle that overlaps the figure legend.
        fig.savefig(figs/(domain+'_comparison.png'));fig.savefig(figs/(domain+'_comparison.pdf'));plt.close(fig)
    lines=['# Stage 2A — 深度先验内部替换实验','',
           '已完成8序列 × 2臂共16次有效完整运行。第三臂 `DA3_ConflictGate` 按用户决定暂停，未启动。Native与E1为历史参考，本轮没有重跑，也未进入Stage 2B。','',
           '两新臂均保留原生W/U、初始化、Final Global BA与Trajectory Filler。Final BA按原版关闭深度先验。GPU进程使用无GT的RGB_NoPose适配器；全部输出封存并回传逐文件核验后，独立本地CPU进程执行正式GT评分。评分前曾有GT资产结构检查，见下述流程偏差披露。','',
           '## 判别结论','',
           '**保留M3D_FocalFix作为后续基线修正候选；DA3_Direct只作为有场景优势的候选保留，现有证据不支持统一替换原版。第三臂仍暂停，不启动Stage 2B。**','',
           '1. **Downtown收益首先来自先验焦距换算。** 原版完整轨迹SE3 ATE为8.529915/7.250399 m，焦距修复后为0.484803/0.315046 m，降幅94.32%/95.65%。修复臂对应Sim3形状误差0.146704/0.130085 m，与原版0.149557/0.154121 m接近或更低，说明大部分收益来自系统尺度恢复，而非全新的轨迹形状能力。修复臂在线ATE为0.550963/0.311871 m，收益已在前端出现。','2. **DA3并未全面胜过焦距修复。** Downtown1 DA3完整ATE0.449769 m、Sim3 ATE0.066531 m优于修复臂0.484803/0.146704 m；但Downtown3 DA3为0.435902/0.341982 m，差于修复臂0.315046/0.130085 m。两个新臂相比，焦距修复在8条中5条完整SE3 ATE更低，DA3为3条；其中Night/Snow的细小胜出仍不改变两者尺度失效或退化的结论。','3. **室内收益有取舍。** walking原版0.081830 m，焦距修复0.022091 m，DA3为0.026784 m；三者Sim3 ATE均约0.01217 m，主要仍是尺度变化。Bonn原版0.013795 m，修复0.030549 m，DA3为0.032715 m；DA3未达到Stage1所采用的完整ATE<3 cm目标。Bonn两新臂在线分别约2.36/2.56 cm，而终态为3.05/3.27 cm；其终态尺度比在线更偏，表明Final BA/Filler阶段仍值得单独分析，但本轮未验证具体原因。','4. **VIPER不能宣称打通。** Day完整ATE原版4.578774，焦距修复1.679653，DA3为3.584450。Night三者均约34–35，DA3对齐尺度35.97、修复57.05，仍严重失效。Rain原版3.165698，修复4.369376，DA3为8.031592；DA3的Sim3形状误差虽降至0.515295，原始尺度偏差使其SE3变差。Snow原版1.902233，修复2.903173，DA3为2.828451；三者形状误差均约0.023，退化主要表现为尺度。以上VIPER数值仅为游戏坐标单位。','5. **进入下一阶段的判断。** 本轮不支持按原计划把DA3当作已经过关的通用替换。应保留焦距修复证据与DA3在Downtown1的局部优势，同时将Bonn终态尺度偏移、VIPER Night/Rain失效作为下一方案的具体问题；任何追加实验仍需新授权。','',
           '## 主要结果：Final full SE3 ATE','',
           '真实序列单位为米；VIPER仅为游戏坐标单位。表中没有输出端全局缩放。Sim3仅用于单独分析形状与尺度，不作为度量精度证明。','']
    for domain,label in [('real','真实序列（m）'),('viper','VIPER（game units）')]:
        ss=[s for s in seqs if next(m['domain'] for m in meta['sequences'] if m['sequence']==s)==domain]
        t=[dict(sequence=s,**{a:val(lookup.get((s,a,'final_full'),{}),'se3_ate_rmse') for a in ARMS}) for s in ss]
        lines += ['### '+label,'',table(t,[('序列',lambda r:r['sequence'])]+[(a,lambda r,a=a:fmt(r[a])) for a in ARMS]),'']
    lines += ['## 在线与终态三种口径','',
              '`online_keyframes` 是初始化完成后前端BA首次释放的姿态，后续优化不得覆盖；`final_keyframes` 来自Final BA后的video；`final_full` 来自Filler后的完整轨迹。真实Native没有历史因果输出，在线列为N/A。不同方法的关键帧集合可能不同，另提供所有可用方法共同时间戳交集表。','']
    fields=[('序列',lambda r:r['sequence']),('方法',lambda r:r['method']),('口径',lambda r:r['stage']),('有效GT配对',lambda r:r.get('gt_matched_pose_count','')),('SE3 ATE',lambda r:fmt(val(r,'se3_ate_rmse'))),('Sim3 ATE',lambda r:fmt(val(r,'sim3_ate_rmse'))),('Sim3尺度',lambda r:fmt(val(r,'alignment_scale'))),('路程比',lambda r:fmt(val(r,'path_ratio')))]
    ordered=sorted(rows,key=lambda r:(seqs.index(r['sequence']),['online_keyframes','final_keyframes','final_full'].index(r['stage']),ARMS.index(r['method'])))
    lines += [table(ordered,fields),'','完整指标见 `scoring/ALL_TRAJECTORY_METRICS.csv`；共同时间戳指标见 `scoring/COMMON_SUPPORT_METRICS.csv`。RPE@1/15主口径指原始输入RGB帧索引严格间隔1/15，使用原始运动，不拟合每段尺度。关键帧稀疏时可用配对数会减少；配对数为零时为N/A。真实域另保留associated_gt间隔的历史兼容字段。Downtown相机GT局部方向基准仍有历史限制，因此不靠raw RPE单项下定论。','',
              '## 资源与执行','']
    resources=[lookup[(s,arm,'final_full')] for s in seqs for arm in ['M3D_FocalFix','DA3_Direct']]
    lines += [table(resources,[('序列',lambda r:r['sequence']),('方法',lambda r:r['method']),('最终KF',lambda r:r['final_keyframe_count']),('首发KF',lambda r:r['online_first_release_count']),('总耗时(s)',lambda r:fmt(val(r,'runtime_seconds'),2)),('全流程FPS',lambda r:fmt(val(r,'wall_fps'),2)),('GPU峰值MiB',lambda r:r['peak_gpu_used_mib'])]),'',
              '耗时包含模型加载、跟踪、遥测、Final BA、压缩保存和Filler，未含上传下载；显存峰值为每2秒nvidia-smi采样，不是单模型张量分配峰值。','',
              '## 工程核验与边界','',
              '- 冻结Wild环境：PyTorch 2.1.0+cu118；复用原版BA与lietorch二进制，未重新编译或改全局环境。','- Metric3D只将canonical到real换算改为 `K_out.fx × min(616/H_out,1064/W_out) / 1000`，保留原版图像变换、bicubic与[0,300]截断。零深度沿用原版缺失观测处理。','- DA3使用官方BF16、process_res=504、upper_bound_resize、processed平均焦距/300，按每条序列真实H/W恢复float32正有限深度。','- CUDA源码核实gamma_depth是深度先验残差权重，gamma_prior是U正则；本轮两者始终为原值。','- Day与Snow的历史Stage1缓存fy比原生BaseDataset大一个float32 ULP；首次SLAM推理前已改为原生精确值，原清单与更正记录保留。','- Day首条运行前有3次工程失败/拦截，未参与评分；原因与修复保留在ENGINEERING_NOTES.json及engineering_evidence。所有成功运行的具体代码哈希与资源采样都随attempt.json封存。','- **GT读取流程偏差：** 在16次预测全部封存前，独立本地诊断打开四个既有VIPER offline_gt.npz，解压数组以查看字段名、形状和dtype；未打印/解释GT数值，未评分、改参、筛选运行或反馈跟踪/BA。因此GPU因果实验未受GT影响，但“封存前完全未读GT数组”的严格声明不成立。正式CPU评分仍在完整封存核验后才执行。详见GT_ACCESS_DEVIATION.json。','- 第三臂历史固定公式错误压低Snow而未充分抑制Night，故按用户决定暂停；这不是门控因果实验结果。','- 本轮是seed43的8序列开发性对照，不提供多种子统计稳健性结论；未做训练或Stage 2B扩跑。','']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(HERE/'REPORT_COMPLETE.json',dict(status='REPORT_CREATED',valid_runs=16,methods=ARMS,GT_scored_after_seal=True,figures=['figures/real_comparison.png','figures/viper_comparison.png'],gate_run=False,Stage2B_started=False))
    print('REPORT_CREATED',HERE/'FINAL_REVIEW.md',flush=True)


if __name__=='__main__':main()
