"""Render the completed evidence into a Chinese review; never launch runs."""
from dsine_utils import *
import numpy as np
assert (ROOT/'POST_CPU_COMPLETE.json').exists()
score=read(ROOT/'results/scoring/scores.json');decision=score['decision'];p=plan()
eng=read(ROOT/'results/SEED43_ENGINEERING_GATE.json') if (ROOT/'results/SEED43_ENGINEERING_GATE.json').exists() else None
cache=read(ROOT/'results/NORMAL_CACHE_COMPLETE.json');audit=read(ROOT/'results/scoring/SNAPSHOT_AUDIT.json');risk=read(ROOT/'results/scoring/RISK_PROXY.json')
source=read(ROOT/'results/DSINE_SOURCE.json');pre=read(ROOT/'results/NATIVE_PREFLIGHT.json')
def num(x,d=6):return '—' if x is None else f'{x:.{d}f}'
def pct(x):return '—' if x is None else f'{x:+.3f}%'
def overall(control,key):
    r=[v[key] for v in score['windows'] if v['candidate']=='NORMAL_U' and v['control']==control]
    return float(np.mean(r)) if r else None
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows])
text=[]
text.append('# 原生U＋DSINE跨帧法线一致性：本地四环境实验评审\n')
text.append(f"2026-11-30，Asia/Shanghai。本地CPU／RTX5060。完成 **{len(score['scores'])}/16条完整64帧轨迹**，seed43。开发筛选：**{decision['status']}**；实际干预准入：**{eng['status'] if eng else 'INCOMPLETE'}**。远端3090连接次数0。\n")
text.append('本轮只有一个种子、四个已使用过的开发窗口。基线重复是运行波动参照，不构成显著性或跨场景泛化证据。未运行seed44/45，未训练模型。\n')
text.append('ATE越低越好，单位为VIPER游戏坐标单位，不宣称米。完整64帧轨迹只拟合一次全局Sim3，RPE沿用同一尺度；同时保留SE3、原始路径比和旋转指标。百分比按窗口配对后四窗口等权，不把组均值之比冒充配对平均。\n')
rows=[]
for w in p['windows']:
    vals={r['arm']:r for r in score['scores'] if r['window']==w['window']}
    if len(vals)!=4:continue
    n=vals['NORMAL_U'];b1=vals['BASE_U_1'];b2=vals['BASE_U_2'];un=vals['UNIFORM_U']
    rows.append([w['environment'],*[num(vals[a]['ate_sim3_rmse']) for a in p['arms']],pct(100*(n['ate_sim3_rmse']/b1['ate_sim3_rmse']-1)),pct(100*(n['ate_sim3_rmse']/b2['ate_sim3_rmse']-1)),pct(100*(n['ate_sim3_rmse']/un['ate_sim3_rmse']-1))])
text.append(table(['环境','BASE1 ATE','BASE2 ATE','NORMAL ATE','UNIFORM ATE','NORMAL/BASE1变化','NORMAL/BASE2变化','NORMAL/UNIFORM变化'],rows)+'\n')
text.append(f"四窗口等权ATE变化：对BASE1 **{pct(overall('BASE_U_1','ATE_mean_paired_change_percent'))}**；对BASE2 **{pct(overall('BASE_U_2','ATE_mean_paired_change_percent'))}**；对UNIFORM **{pct(overall('UNIFORM_U','ATE_mean_paired_change_percent'))}**。对BASE1的RPE15平移变化 **{pct(overall('BASE_U_1','RPE15T_mean_paired_change_percent'))}**，旋转变化 **{pct(overall('BASE_U_1','RPE15R_mean_paired_change_percent'))}**。\n")
text.append(f"**仅{decision['qualified_windows']}/4窗口同时优于两次基线，未达到至少3/4窗口的预设门槛。** 平均收益不能替代逐环境稳定性。\n" if decision['qualified_windows']<3 else f"{decision['qualified_windows']}/4窗口同时优于两次基线。\n")
night={r['arm']:r for r in score['scores'] if r['environment']=='Night'}
if 'NORMAL_U' in night and 'BASE_U_1' in night:
    b,n=night['BASE_U_1'],night['NORMAL_U']
    text.append(f"Night的Sim3 ATE变化为{pct(100*(n['ate_sim3_rmse']/b['ate_sim3_rmse']-1))}，但原始路径长度比由{b['raw_path_ratio']:.6f}降至{n['raw_path_ratio']:.6f}；SE3 ATE由{b['ate_se3_rmse']:.6f}变为{n['ate_se3_rmse']:.6f}。本轮该环境的轨迹压缩更严重，不能把Sim3改善称为真实尺度恢复或整体跟踪恢复。\n")
text.append('## 实际干预与原生状态\n')
if eng:text.append(table(['环境','有效边像素访问','法线可用访问','实际降权访问','实际降权比例','累计入口有效权重减少'],[[r['environment'],r['positive_mass_edge_pixel_visits'],r['eligible_normal_visits'],r['actual_changed_visits'],f"{100*r['changed_fraction']:.6f}%",f"{100*r['cumulative_effective_mass_reduction']:.6f}%"] for r in eng['rows']])+'\n')
text.append('访问计数包含多次BA中的重复边像素，不能解释为唯一图像像素比例、动态区域比例或动态识别准确率。至少3/4窗口降权访问比例达到0.1%为工程覆盖准入；它不代表误差预测正确。\n')
text.append(table(['环境','组别','U均值','原生UBA均值','原始路径比','SE3 ATE','RPE15旋转°'],[[r['environment'],r['arm'],num(next(d['U_mean'] for d in score['diagnostics'] if d['window']==r['window'] and d['arm']==r['arm'])),num(next(d['UBA_mean'] for d in score['diagnostics'] if d['window']==r['window'] and d['arm']==r['arm'])),num(r['raw_path_ratio']),num(r['ate_se3_rmse']),num(r['rpe15_rotation_rmse_deg'])] for r in score['scores'] if r['arm'] in ['BASE_U_1','NORMAL_U']])+'\n')
text.append('各组保留原生FiT3D特征、恢复方式、U仿射头、U公式和在线更新；A5关闭，Metric3D缓存及gamma_depth=0.01沿用。初始仿射参数四组逐元素一致，Final BA前后U逐元素一致。法线不直接改写U数组，但改变位姿/视差后可能间接影响后续U。U统计来自各自终态关键帧，不同运行的关键帧与优化状态可能不同，不能用均值变化证明校准改善。\n')
text.append('## 冻结方法与边界\n')
text.append('官方exp001_cvpr2024/v02预测每帧法线，FP32、batch1、5次原生法线更新。RGB和DROID相同的OpenCV640×360输入；官方padding为上下各12像素，内参使用副本并随padding调整。官方forward内部半像素中心偏移不污染DROID内参。按当前代码positive-RayReLU约定使用输出，不逐帧翻转方向，不取点积绝对值。\n')
text.append('源法线采样在原生BA中心[::8,::8]；目标法线从完整浮点法线图在8倍原生匹配target坐标处双线性采样并归一化。用当前源至目标相机旋转计算夹角θ，a=1−0.5×clip((θ−10°)/20°,0,1)。≤10°透传，≥30°下限0.5。3×3法线邻域中最大中心夹角>20°、边界、越界、零法线、同帧边均透传。\n')
text.append('每次已有前端局部BA入口将两个原网络权重分量各乘一次a；原生CUDA求解器只应用一次原生UBA。一次调用内a固定，下次调用重算，不新增/拆分BA迭代。初始化、第二阶段初始化、Final BA和Filler不干预，Final BA沿用原生7+12轮。法线按需加载，时间戳不晚于当前输入。\n')
text.append('UNIFORM在自己的BA入口逐源帧匹配network_weight×native_UBA×native_Z_valid的两个分量有效权重总量。该对照控制几何观测总量；不同运行的状态会分离，不能据此宣布严格同状态因果分离，也不能回答A5深度先验总量问题。\n')
text.append('法线可发现部分方向变化或错误对应，但纯平移物体可能保持法线一致；相机旋转估计错误也会制造分歧。法线不能单独检测整体尺度错误。DSINE论文提供法线估计，跨帧角度门控与原生U的接入是本项目适配，未宣称完整DSINE或动态SLAM论文复现。\n')
text.append('## 风险排序诊断\n')
rrows=[]
for r in risk['rows']:
    rrows.append([r['environment'],r['visits'],f"{100*r['proxy_bad_fraction']:.3f}%" if r['proxy_bad_fraction'] is not None else '—',*[num(r['scores'][k]['AUROC']) for k in ['native_U_risk','normal_angle','normal_risk','combined_risk']]])
text.append(table(['环境','诊断访问','代理异常比例','原生UBA衰减风险AUROC','法线角度AUROC','法线降权风险AUROC','融合风险AUROC'],rrows)+'\n')
text.append('仅使用BASE1的已保存BA入口快照，在相同可用法线且有效观测集合中比较排序。原生风险定义为1−UBA，法线降权风险为1−a，融合风险为1−UBA×a，另列未截断法线角度；原生UBA存在饱和区，不能把这里的结果当作未经截断的原始U排序。标签为GT相机位姿下sqrt-Sampson极线距离>1 BA像素（8个跟踪图像像素）。这是相机刚体对应违背的代理，不是真实稠密匹配误差、深度误差或动态GT；AUROC不是概率校准。重复访问不独立，合并值仅描述。未使用GT调参、选窗口或调度。\n')
perenv=[r for r in risk['rows'] if r['environment']!='POOLED_DESCRIPTIVE']
below=sum(r['scores']['normal_angle']['AUROC'] is not None and r['scores']['normal_angle']['AUROC']<.5 for r in perenv)
worse=sum(r['scores']['combined_risk']['AUROC'] is not None and r['scores']['combined_risk']['AUROC']<r['scores']['native_U_risk']['AUROC'] for r in perenv)
text.append(f"当前角度风险在{below}/4环境中的代理AUROC低于0.5；融合衰减风险在{worse}/4环境中低于原生UBA衰减风险。此诊断未支持‘夹角越大，对应误差越大’的单调风险假设。没有事后翻转风险方向、调角度阈值或追加GPU运行。\n")
text.append('## 验证、资源与判断\n')
text.append(f"CPU准入18项通过；原生GPU烟雾测试1次合成BA调用通过。独立NumPy/SciPy复核 **{audit['snapshots']}个BA入口快照**，重建法线采样、旋转、有效性、系数、原生UBA及等总量匹配。角度容差0.05°、系数atol=1e-4/rtol=1e-3，记录每个最大误差，不宣称逐比特一致。全部轨迹指标与冻结评价器交叉核验，容差1e-9。\n")
text.append(f"法线缓存总耗时{cache['seconds']:.2f}秒，其中模型推理累计{cache['inference_seconds']:.2f}秒，峰值张量显存{cache['peak_allocated_bytes']/1024**2:.1f}MiB。该进程退出后才运行DROID。\n")
text.append(table(['组别','平均轨迹耗时秒','最大峰值张量显存MiB','适配/观察器累计耗时秒'],[[a,num(float(np.mean([r['tracking_seconds'] for r in score['scores'] if r['arm']==a])),3),num(max(r['peak_allocated_MiB'] for r in score['scores'] if r['arm']==a),1),num(sum(d['adapter_seconds'] for d in score['diagnostics'] if d['arm']==a),3)] for a in p['arms']])+'\n')
text.append('轨迹耗时包括法线加载、逐次诊断和快照保存；基线也执行只读法线诊断，不能据此宣称系统实时性能。没有停止其他本地进程，没有连接或改变远端实验。所有输入、官方权重及法线缓存按哈希复核，共享环境与原生扩展未改动。\n')
text.append(table(['预设开发筛选项','结果'],[[k,'PASS' if v else 'FAIL'] for k,v in decision['gates'].items()])+'\n')
text.append(('当前单种子开发门槛通过，可提交追加种子复核方案；本轮不自动扩展。' if decision['status']=='PASS' and eng and eng['status']=='PASS' else '当前版本未满足全部开发门槛，不建议直接扩展；保留逐环境结果及机制诊断，不据此否定所有法线辅助方法。')+'\n')
text.append(f"官方代码commit：`{source['repository_commit']}`；权重SHA256：`{source['sha256']}`。这是本地身份哈希，没有冒充作者另行发布的校验值。原生CUDA扩展SHA256：`{pre['extension_sha256']}`。\n")
text.append('论文：https://arxiv.org/abs/2403.00712\n\n官方代码：https://github.com/baegwangbin/DSINE\n')
(ROOT/'FINAL_REVIEW.md').write_text('\n'.join(text),encoding='utf-8')
write(ROOT/'FINAL_INTERPRETATION.json',dict(status='COMPLETE',completed=len(score['scores']),seeds=[43],development_status=decision['status'],
    intervention_status=eng['status'] if eng else None,normal_vs_base1_ATE_percent=overall('BASE_U_1','ATE_mean_paired_change_percent'),
    normal_vs_base2_ATE_percent=overall('BASE_U_2','ATE_mean_paired_change_percent'),normal_vs_uniform_ATE_percent=overall('UNIFORM_U','ATE_mean_paired_change_percent'),
    normal_vs_base1_RPE15T_percent=overall('BASE_U_1','RPE15T_mean_paired_change_percent'),normal_vs_base1_RPE15R_percent=overall('BASE_U_1','RPE15R_mean_paired_change_percent'),
    qualified_windows=decision['qualified_windows'],normal_angle_proxy_AUROC={r['environment']:r['scores']['normal_angle']['AUROC'] for r in perenv},
    combined_proxy_AUROC_lower_than_native_UBA_windows=worse,
    night_raw_path_ratio_base1=night['BASE_U_1']['raw_path_ratio'],night_raw_path_ratio_normal=night['NORMAL_U']['raw_path_ratio'],
    remote_connections=0,second_stage_started=False))
print('FINAL_REVIEW_WRITTEN',flush=True)
