"""Render final evidence into a Chinese review after offline scoring."""
from dinov3_utils import *

def main():
    assert read(ROOT/'results/scoring/COMPLETE.json')['status']=='PASS'
    data=read(ROOT/'results/scoring/scores.json');decision=data['decision'];p=plan()
    smoke=read(ROOT/'results/DINOV3_GPU_SMOKE.json');cache=read(ROOT/'CACHE_COMPLETE.json')
    lines=['# DINOv3 特征＋原生 U：本地开发实验评审','',
        f"2026-11-30。本地 CPU／RTX 5060；完成 {decision['completed']}/36 条 64 帧轨迹。预设扩展门槛：**{decision['status']}**。",'',
        '候选只把原生 U 的 FiT3D 特征替换为 DINOv3 ViT-S/16；原生 U 公式、在线仿射更新、深度先验、匹配网络、BA 参数、19 次最终 BA 和原生 filler 配置保留。',
        'BASE_U_1 和 BASE_U_2 是同配置、同种子的独立进程重复，用于观察执行波动；它们不是两个独立场景。','',
        '| 环境 | 基线1 ATE | 基线2 ATE | DINOv3 ATE | 对基线1配对变化 | 对基线2配对变化 | 对基线1 RPE15平移变化 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for w in p['windows']:
        a=[r for r in data['windows'] if r['window']==w['window'] and r['candidate']=='DINOV3_U']
        if len(a)!=2:continue
        b1=next(r for r in a if r['control']=='BASE_U_1');b2=next(r for r in a if r['control']=='BASE_U_2')
        lines.append(f"| {w['environment']} | {b1['base_ATE_mean']:.6f} | {b2['base_ATE_mean']:.6f} | {b1['candidate_ATE_mean']:.6f} | {b1['ATE_mean_paired_change_percent']:+.2f}% | {b2['ATE_mean_paired_change_percent']:+.2f}% | {b1['RPE15T_mean_paired_change_percent']:+.2f}% |")
    if decision['equal_window_ATE_change_percent'] is not None:
        lines+=['',f"四窗口等权 ATE 配对变化：{decision['equal_window_ATE_change_percent']:+.3f}%；RPE15 平移变化：{decision['equal_window_RPE15T_change_percent']:+.3f}%；同时满足两次基线及种子稳定要求的窗口：{decision['qualified_windows']}/4。",
            f"候选相对第二次基线的等权 ATE 变化：{decision['candidate_vs_second_baseline_ATE_change_percent']:+.3f}%。同种子重复基线的 ATE 变化绝对值，均值 {decision['baseline_repeat_ATE_mean_abs_change_percent']:.3f}%，最大值 {decision['baseline_repeat_ATE_max_abs_change_percent']:.3f}%。"]
    lines+=['','负变化表示误差下降。ATE 是每条完整轨迹做一次 Sim3 对齐后的 RMSE，单位为 VIPER 游戏坐标单位；表中绝对值为可用种子均值，百分比先在窗口和种子内配对，再按窗口等权。比例均值的敏感性结果及全部种子绝对值见 CSV。','',
        '## 预设门槛','',*['- '+name+': '+str(value) for name,value in decision['gates'].items()],'',
        '本次是四个已见过的开发窗口，不构成保留集或泛化评估。未根据中间 GT 调参或选择窗口；GT 在队列关闭后才用于离线评分。','',
        '## 接线和资源证据','',
        f"CPU {read(ROOT/'results/CPU_TESTS.json')['tests']} 项检查通过；官方模型严格加载全部匹配。单帧推理 {smoke['seconds']:.3f} 秒，张量峰值显存 {smoke['peak_allocated_bytes']/1024**2:.1f} MiB。模型输入352×640，输出22×40×384；参数、记录的内部输出与最终特征均为FP32，autocast关闭。",
        f"候选缓存共{cache['frames']}帧，纯前向耗时合计{cache['inference_seconds']:.3f}秒；缓存读写、导入和模型加载开销另计。候选模型进程退出后才启动原生轨迹进程。",
        '轨迹耗时包含逐次一致性观察器的开销，不作为未经仪器干预的系统速度结论；feature-cache耗时与轨迹耗时分开列出，实际部署还需计入模型加载、预处理和I/O。',
        '真实原生 setter 的粗特征、恢复特征、仿射输出和 U 均做逐次一致性检查。原生 BA 接收到的特征指针已验证；观察器不改传入参数。初始头按同种子数值相同核验。逐次 BA、特征分配和 UBA 分布见 candidate/outputs。',
        '原生BA和filler的参数保持冻结；filler是否取特征由冻结原生配置决定，本批为False。DINOv3粗网格和FiT3D粗网格不同，使用同一原生双线性恢复和采样路径。','',
        '## 机制解释的边界','',
        '共享初始头、共享RGB时间戳下的U／UBA差异与优化后的统计分别记录。后者来自不同轨迹和关键帧状态，不能当作同状态因果对照。UBA均值下降只能说明整体抑制更强，不能单凭它证明空间可靠性选择更好。',
        '本批同时改变特征来源、预训练、patch几何和数值统计，不能把任何收益归给某个DINOv3内部组件。没有合格的稠密真实误差标签评估，因此不宣称风险校准或AUROC结论；没有专门的反馈干预，因此不宣称负例放大机制已被因果确认。','',
        '## 权重及代码身份','',
        '使用Meta官方架构和原始LVD-1689M ViT-S/16检查点，公开NYU VisionX仓库为文件获取渠道。完整SHA与公开仓库LFS一致，并与官方issue中获准下载者报告的完整SHA一致；官方代码仅提供文件名哈希前缀，不能写成Meta官方对完整哈希的认证。',
        f"官方源码commit：`{p['dinov3']['commit']}`；检查点SHA-256：`{p['dinov3']['sha256']}`。许可在weights/DINOV3_LICENSE.md与source_reference中保留，公开包不含权重。",
        '输入锁覆盖1152个原始输入、代码和资产文件；执行锁覆盖GPU启动前的本地脚本。后续报告／交付脚本不参与GPU计算。评分与冻结评价器逐项交叉校验误差小于1e-9；结束后复核受保护文件身份。','',
        '## 文件入口','',
        '- results/scoring/scores.csv：每条轨迹绝对指标、耗时和显存。',
        '- results/scoring/paired_comparison.csv：候选与两次基线，以及重复基线间配对。',
        '- results/scoring/window_summary.csv：窗口均值与配对比例。',
        '- results/scoring/U_diagnostics.csv：原生U、UBA及仿射更新。',
        '- results/SEED43_ENGINEERING_GATE.json：不使用GT的首批接线与信号门槛。',
        '- candidate/outputs：完整轨迹、关键帧状态、初始头及逐次日志。',
        '- feature_cache：全部256帧派生DINOv3特征与收据。','',
        '远端3090连接次数为0；未启动下一研究阶段。DINOv3原始研究引用：Siméoni et al., DINOv3, arXiv:2508.10104。','']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    print('FINAL_REVIEW_READY',decision['status'],flush=True)

if __name__=='__main__':main()
