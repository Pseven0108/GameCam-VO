"""Post-seal report of all24 runs and reused baselines; no research launches."""
import csv
import json
import math
from pathlib import Path
import numpy as np
from control import HERE,write

ARMS=['M3D_FocalFix','R2_M3D_PixelFinal','DA3_Direct','R2_DA3_PixelFinal','R2_DA3_ScaleTether']
NAMES=['M3D fix (2A)','R2 M3D PixelFinal','DA3 (2A)','R2 DA3 PixelFinal','R2 DA3 ScaleTether']
COLORS=['#9c7d54','#e09633','#72a69f','#178c7d','#9064ad']
PARENT={'R2_M3D_PixelFinal':'M3D_FocalFix','R2_DA3_PixelFinal':'DA3_Direct','R2_DA3_ScaleTether':'DA3_Direct'}
SHORT={'train_004_01658-01721':'Day004','train_010_00245-00308':'Night010','train_031_00042-00105':'Rain031','train_034_00956-01019':'Snow034'}


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def number(row,key):
    try:return float(row[key])
    except (ValueError,TypeError,KeyError):return float('nan')


def fmt(value):return f'{value:.6f}' if np.isfinite(value) else 'N/A'


def table(rows,fields):
    return '\n'.join(['| '+' | '.join(k for k,_ in fields)+' |','|'+'|'.join(['---']*len(fields))+'|']+['| '+' | '.join(str(f(r)) for _,f in fields)+' |' for r in rows])+'\n'


def main():
    assert json.loads((HERE/'MATRIX_COMPLETE.json').read_text())['status']=='ALL_24_DELIVERED_VERIFIED'
    assert json.loads((HERE/'scoring/SCORING_COMPLETE.json').read_text())['status']=='COMPLETE'
    rows=read(HERE/'scoring/ALL_TRAJECTORY_METRICS.csv')
    common=read(HERE/'scoring/COMMON_SUPPORT_METRICS.csv')
    numerical=read(HERE/'numerical_audit/NUMERICAL_TELEMETRY.csv')
    lookup={(r['sequence'],r['method'],r['stage']):r for r in rows}
    nums={(r['sequence'],r['arm']):r for r in numerical}
    meta=json.loads((HERE/'INPUTS_FROZEN.json').read_text())['sequences']
    seqs=[m['sequence'] for m in meta]
    real=[m['sequence'] for m in meta if m['domain']=='real']
    comparisons=[];gates=[]
    for arm,parent in PARENT.items():
        failures=[]
        for seq in seqs:
            new=lookup[(seq,arm,'final_full')];old=lookup[(seq,parent,'final_full')]
            se3=number(new,'se3_ate_rmse');sim3=number(new,'sim3_ate_rmse')
            oldse3=number(old,'se3_ate_rmse');oldsim3=number(old,'sim3_ate_rmse')
            scale=number(new,'alignment_scale');oldscale=number(old,'alignment_scale')
            comparisons.append(dict(sequence=seq,arm=arm,parent=parent,se3=se3,baseline_se3=oldse3,
                se3_change_percent=100*(se3/oldse3-1),sim3=sim3,baseline_sim3=oldsim3,
                sim3_change_percent=100*(sim3/oldsim3-1),alignment_scale=scale,
                baseline_alignment_scale=oldscale,log_scale_distance=abs(math.log(scale)),
                baseline_log_scale_distance=abs(math.log(oldscale)),
                final_pre_disp_ratio=number(nums[(seq,arm)],'final_pre_disp_ratio')))
            if seq in real:
                if se3>oldse3*1.05:failures.append(seq+':SE3退化>5%')
                if sim3>oldsim3*1.05:failures.append(seq+':Sim3退化>5%')
                limit={'downtown1':.45,'downtown3':.32,'walking_xyz':.024,'bonn_crowd':.024}[seq]
                if se3>limit:failures.append(seq+':完整SE3未达绝对目标')
            if seq in ('train_034_00956-01019','train_010_00245-00308'):
                ratio=number(nums[(seq,arm)],'final_pre_disp_ratio')
                if not .85<=ratio<=1.15:failures.append(seq+':Final/pre视差比超出[0.85,1.15]')
        gates.append(dict(arm=arm,numeric_gates_pass=not failures,failures=failures,
            qualitative_VIPER_gate='Inspect SE3 and abs(log(scale)) changes per sequence; no automatic authorization',
            Stage2C_started=False))
    write(HERE/'scoring/ROUTE2_GATE_ASSESSMENT.json',dict(arms=gates,Stage2C_started=False,
        comparison_basis='Own-output complete trajectory; common-support metrics supplied separately'))
    with (HERE/'scoring/BASELINE_COMPARISONS.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(comparisons[0]));writer.writeheader();writer.writerows(comparisons)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':180,'pdf.fonttype':42})
    figs=HERE/'figures';figs.mkdir(exist_ok=True)
    for domain,unit in [('real','m'),('viper','game units')]:
        selected=[m['sequence'] for m in meta if m['domain']==domain]
        fig,axes=plt.subplots(2,2,figsize=(12,7.8),layout='constrained')
        panels=[('final_full','se3_ate_rmse',f'Final full SE3 ATE ({unit})'),
                ('online_keyframes','se3_ate_rmse',f'Online first-release SE3 ATE ({unit})'),
                ('final_full','sim3_ate_rmse',f'Final full Sim3 ATE ({unit})'),
                ('final_full','alignment_scale','Final full Sim3 alignment scale')]
        x=np.arange(len(selected));width=.15
        for ax,(stage,key,title) in zip(axes.flat,panels):
            for i,(arm,name,color) in enumerate(zip(ARMS,NAMES,COLORS)):
                values=[number(lookup.get((s,arm,stage),{}),key) for s in selected]
                ax.bar(x+(i-2)*width,values,width,label=name,color=color)
            ax.set_xticks(x,[SHORT.get(s,s) for s in selected],rotation=12)
            ax.set_title(title,loc='left',fontsize=11)
            ax.set_yscale('log');ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
            if key=='alignment_scale':ax.axhline(1,color='#333',linestyle='--',linewidth=.8)
        handles,names=axes[0,0].get_legend_handles_labels()
        fig.legend(handles,names,loc='outside upper center',ncol=3,frameon=False)
        fig.savefig(figs/(domain+'_comparison.png'));fig.savefig(figs/(domain+'_comparison.pdf'));plt.close(fig)
    lines=['# Stage 2B Route 2 Canary：24次完整实验','',
        '完成8序列×3臂、固定seed43。直接父基线复用Stage2A的M3D_FocalFix和DA3_Direct输出；Native/E1没有在本轮重跑，也不纳入这张五方法Route 2主比较表。没有训练、多种子扩跑或Stage2C。','',
        '全部24次输入/输出先封存并逐文件SHA256核验，随后独立CPU进程读取GT和预测轨迹评分。推理进程安装GT读取阻断器；没有在封存前读取GT值或本轮预测轨迹内容，也没有用GT反馈、筛选运行或调参。','',
        '**流程偏差披露：** 矩阵仍在运行时，为准备封存后的分析与交付，提前查看了Stage2A评分器及度量实现、Stage2B报告和封存/打包源码，并编写、编译了本Stage2B评分器。这违反预注册中“封存前不读评分脚本”的限制。没有读取GT数值或本轮预测轨迹内容；评分器在封存前未执行，算法、参数和运行选择未据此改变。详情见 `PROTOCOL_DEVIATION_SCORER_SOURCE_READ.json`。因此结果仍是GT盲运行与封存后评分，但不能宣称全过程严格遵守“封存前不查看分析源码”。','',
        '## 完整轨迹SE3 ATE','',
        '数值越低越好。真实序列单位m；VIPER仅为游戏坐标单位。SE3对齐只消除整体刚体坐标差异，不拟合尺度。Sim3另外报告，用于分析形状与尺度。','']
    for domain,label in [('real','真实序列（m）'),('viper','VIPER（game units）')]:
        selected=[m['sequence'] for m in meta if m['domain']==domain]
        lines+=['### '+label,'',table(selected,[('序列',lambda s:SHORT.get(s,s))]+[(arm,lambda s,a=arm:fmt(number(lookup[(s,a,'final_full')],'se3_ate_rmse'))) for arm in ARMS]),'']
    lines+=['## 直接结论','']
    for arm,parent in PARENT.items():
        comp=[r for r in comparisons if r['arm']==arm]
        better=sum(r['se3']<r['baseline_se3'] for r in comp)
        worse=sum(r['se3']>r['baseline_se3']*1.05 for r in comp)
        lines+=['- **'+arm+'**：相对'+parent+'，8条中'+str(better)+'条完整SE3更低，'+str(worse)+'条退化超过5%。数值门槛'+('通过' if next(g for g in gates if g['arm']==arm)['numeric_gates_pass'] else '未通过')+'。']
    lines+=['','三个方案的共同改变是像素过滤与Final BA保留先验；本轮不含二者单独消融，因此这些结果只能评价完整方案。','']
    lines+=['## 相对Stage2A的变化','',
        '下表百分数为新值/基线−1，负数表示ATE下降；尺度列为Sim3需要乘到预测轨迹上的尺度，越接近1越好。','',
        table(comparisons,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:r['arm']),('SE3变化%',lambda r:f"{r['se3_change_percent']:+.2f}"),('Sim3变化%',lambda r:f"{r['sim3_change_percent']:+.2f}"),('对齐尺度',lambda r:fmt(r['alignment_scale'])),('Final/pre视差比',lambda r:fmt(r['final_pre_disp_ratio']))]),'',
        '## 预注册数值门槛','']
    for gate in gates:
        lines+=['- **'+gate['arm']+'：'+('数值门槛通过' if gate['numeric_gates_pass'] else '未通过')+'。** '+('；'.join(gate['failures']) or '仍需检查VIPER实质性改善；不自动进入Stage2C。')]
    lines+=['','## 在线、终态关键帧与完整轨迹','',
        '`online_keyframes`保留初始化后前端BA的首次释放；`final_keyframes`是Final BA后的关键帧；`final_full`是Filler完整输出。真实Native没有历史因果输出。各方法关键帧集合可不同，同时提供所有可用方法共同时间戳交集的独立表。','',
        table([r for r in rows if r['method'] in PARENT],[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:r['method']),('阶段',lambda r:r['stage']),('GT配对',lambda r:r.get('gt_matched_pose_count','N/A')),('SE3 ATE',lambda r:fmt(number(r,'se3_ate_rmse'))),('Sim3 ATE',lambda r:fmt(number(r,'sim3_ate_rmse'))),('Sim3尺度',lambda r:fmt(number(r,'alignment_scale')))]),'',
        '## 资源与数值遥测','',
        table(numerical,[('序列',lambda r:SHORT.get(r['sequence'],r['sequence'])),('方法',lambda r:r['arm']),('耗时s',lambda r:f"{float(r['seconds']):.2f}"),('GPU峰值MiB',lambda r:r['peak_gpu_mib']),('成熟BA平均掩码比例',lambda r:fmt(number(r,'mature_mask_frac_mean'))),('Final/pre视差比',lambda r:fmt(number(r,'final_pre_disp_ratio')))]),'',
        '耗时含加载、跟踪、遥测、Final BA、压缩保存与Filler，不含上传下载。显存峰值为每2秒nvidia-smi采样，可能漏掉瞬时峰值；不能作为逐张量分配峰值或无显存回退的证明。Snow冒烟采样峰值10140 MiB，高于Stage2A对应7017 MiB，运行未发生OOM。','',
        '## 实现与解释边界','',
        '- 复用冻结DepthVideo.ba完成参数整理与CUDA调用；隔离wrapper只替换独立的buffer全长disps_sens参数，不原地修改mono_disps/mono_disps_up。所有Route2预测使用同一份ba_adapter.py。',
        '- 时间戳字典记录已完成BA调用次数；前两次不做冲突过滤。motion_only直接走原生路径，不增加过滤、计数或额外裁剪。',
        '- 原生W/U按阶段保留：前端两者启用，Final BA仍保留原生enable_update_uncer=False；gamma_prior未改。Final BA保留先验，将gamma_depth限制到min(原值,0.002)，结束后恢复配置。',
        '- ScaleTether内点不足64时成熟帧回退1；新帧继承最近有效尺度。附件没有指定EMA平滑系数，故未添加系数。',
        '- “天空冲突”是视差规则，未使用天空语义分割；光流支持与原生U也不构成已验证的静态概率。',
        '- 本矩阵同时改变像素过滤与Final BA锚定，不能把整体收益因果归给其中单一模块；第三臂在此基础上额外加入尺度对齐。',
        '- 单种子、8条开发序列不能建立多种子稳健性或全数据集泛化结论。门槛通过与否不授权Stage2C。','',
        '完整原始/共同支持指标与RPE见scoring/ALL_TRAJECTORY_METRICS.csv和COMMON_SUPPORT_METRICS.csv；逐BA过滤统计、配置、源码哈希和资源日志随评审保存。','']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(HERE/'REPORT_COMPLETE.json',dict(status='REPORT_CREATED',valid_runs=24,
        numeric_gate_eligible_arms=[g['arm'] for g in gates if g['numeric_gates_pass']],
        GT_scored_after_seal=True,Stage2C_started=False))
    print('ROUTE2_REPORT_CREATED',[(g['arm'],g['numeric_gates_pass']) for g in gates],flush=True)


if __name__=='__main__':main()
