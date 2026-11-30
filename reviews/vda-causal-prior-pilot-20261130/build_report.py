"""Evidence-first VDA pilot review; completion accounting includes interruptions."""
import csv
import numpy as np
from common import ROOT,plan,read,write,sha


def table(headers,rows):
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])


def read_csv(name):
    with (ROOT/'results'/name).open(encoding='utf-8-sig',newline='') as handle:return list(csv.DictReader(handle))


def main():
    p=plan();score=read(ROOT/'results/SCORING_COMPLETE.json');assert score['status']=='COMPLETE'
    metrics=read_csv('ALL_METRICS.csv');resources=read_csv('RESOURCES.csv');checks=read(ROOT/'results/VDA_PREFLIGHT.json')
    names=dict(BASE='原版Metric3D',VDA_SINGLE='VDA逐帧',VDA_STREAM='VDA因果时序')
    environments=dict(Day='白天',Night='夜间',Rain='雨天',Snow='雪天')
    def f(value):return f'{float(value):.6f}' if value not in [None,''] else '无'
    verdict='通过预设探索门槛，但仍需重复与独立窗口验证。' if score['exploratory_gate_passed'] else '未通过预设探索门槛，不支持升级为通用深度先验。'
    lines=['# 官方Metric VDA：逐帧与因果时序先验对照','',
        f'日期：2026-11-30。状态：**R2共12/12条件完成；{verdict}**','',
        'VIPER Train Day004、Night010、Rain031、Snow034各64帧；seed43；640×360；stride1；本地buffer96。误差为VIPER游戏单位，未认证为米。','',
        '保留一条R1工程失败：白天原版在首张深度读取时，被新增的全像素正值检查误拦截。原Metric3D首帧有1个零值，原生DepthVideo将其映射为零先验支持。R1在首次错误后停止；R2只修复适配器有效性检查，原张量、权重和优化参数未变。R2的12次均单次运行，没有按分数重试。原始失败记录随评审提供。','',
        '## 1. 对照问题与实际复用','',
        table(['组别','深度输入','时序处理'],[['BASE','冻结Metric3D缓存','原版'],['VDA_SINGLE','官方同一Metric-VDA-Small权重','每帧重置全部官方历史缓存'],['VDA_STREAM','同一权重和预处理','窗口起点重置，随后保留官方过去状态']]),'',
        'VDA_STREAM−VDA_SINGLE用于检验历史信息价值；VDA_STREAM−BASE用于判断能否超过原版。原生DROID-W输入深度也用于初始化，故对比是整体深度来源/时序效果，不能称为固定BA输入下的纯直接效应。','',
        '复用VDA官方提交4f5ae23172ba60fd7bc11ef671cca678842c7072及官方Metric Small权重，SHA256为3c28432b4e1f0d7bb31cad5151b6313b49457db5aa58d82e85bfb0f8b1311b33。模型vits、features64、输入短边518、官方FP16 autocast；RGB先按历史协议缩至640×360，再走官方变换。','',
        '实际调用官方infer_video_depth_one，未重写时序网络。保留原生U、FiT3D、UBA、gamma_depth=0.01、原图连接和迭代安排；Final BA与Filler沿用历史本地流程。不加入A5、Flip、独立尺度约束、后验平滑或新优化器。原安装扩展逐运行哈希核验，没有编译。','',
        '## 2. 因果与缓存验证','',
        '每个64帧窗口起点清空历史；不借用窗口前帧。VDA_STREAM按原时间顺序处理全部64帧，包括SLAM未选中的非关键帧。第t帧只读0…t，预测先独立封存，再交由Tracker按时间戳读取。没有离线双向视频模型、逆序推理或未来帧。','',
        f"首帧B/C一致、16帧前缀重放及跨序列重置隔离均通过rtol1e−4、atol1e−5；改变过去历史、保持当前图像不变时，深度最大绝对差为{checks['history_effect_max_abs']:.6f}，证明缓存实际参与，不证明它更准确。白天旧缓存还与本轮重算的预定帧核对一致。",'',
        '复用白天两模式共128张完整封存预测；另三环境新生成384张。旧五环境筛选每环境只保留8张，未将其冒充完整64帧缓存。每条预测记录RGB身份、checkpoint、最大输入时刻和文件哈希。','',
        '## 3. 主结果：在线已输出共同关键帧','',
        '每环境使用三种方法共同真实关键帧时间戳，配对完全一致，间隔可能不等于1帧。初始化首批位姿记录实际延迟；随后输出冻结，不由后续BA改写。没有插值或补造未保留帧。共同集合存在关键帧选择偏差，故同时提供完整64帧次结果。','',
        table(['环境','方法','共同KF数','原始局部位移RMSE↓','旋转RMSE(°)↓','SE3 ATE↓','Sim3 ATE↓'],
          [[environments[r['environment']],names[r['arm']],r['points'],f(r.get('adjacent_common_kf_raw_translation_rmse')),
            f(r.get('adjacent_common_kf_raw_rotation_rmse_deg')),f(r.get('ate_se3_rmse')),f(r.get('ate_sim3_rmse'))]
           for r in metrics if r['stage']=='CAUSAL_EMITTED_COMMON_KF']), '',
        table(['环境','时序/逐帧局部误差变化','时序/原版局部误差变化','时序/逐帧形状误差变化','时序/原版形状误差变化'],
          [[environments[r['environment']]]+[f'{100*(r[k]-1):+.2f}%' for k in ['local_ratio_stream_vs_single','local_ratio_stream_vs_base','shape_ratio_stream_vs_single','shape_ratio_stream_vs_base']]
           for r in score['comparisons'] if r['scored']]),'',
        f"时序版在线局部位移误差胜逐帧版{sum(r.get('stream_beats_single',False) for r in score['comparisons'])}/4，且不劣于原版{sum(r.get('stream_not_worse_base',False) for r in score['comparisons'])}/4。门槛{'通过' if score['exploratory_gate_passed'] else '失败'}：两者分别须至少3/4，且任一环境的时序局部位移或Sim3 ATE相比逐帧/原版均不得恶化超过10%，完成率不能降低。",'',
        '时序信息在雨天、雪天相对逐帧有局部位移收益；白天、夜间相反。白天时序相对原版局部误差增加10.49%，雪天时序相对逐帧的在线形状误差增加35.79%。夜间和雪天相对原版的局部差异很小，单次运行不能据此证明稳定退化；但本轮也没有通用在线收益证据。','',
        '## 4. 次结果：离线Final BA＋Filler完整64帧','',
        table(['环境','方法','Sim3 ATE↓','SE3 ATE↓','原始RPE15平移↓','路程/GT'],
          [[environments[r['environment']],names[r['arm']],f(r.get('ate_sim3_rmse')),f(r.get('ate_se3_rmse')),
             f(r.get('raw_rpe15_translation_rmse')),f(r.get('raw_path_ratio'))] for r in metrics if r['stage']=='OFFLINE_FINAL64']),'',
        'Sim3只拟合一次全局尺度，主要反映形状；SE3及原始RPE保留尺度敏感性。没有逐段GT尺度拟合。该表可判断整体离线结果，不能替代在线主结论。前端结束共同保留KF的第三口径也在ALL_METRICS.csv，三种口径没有混算。','',
        '离线Final64的时序版Sim3 ATE在夜间、雨天、雪天优于逐帧版和原版，白天退步。但雨天时序SE3 ATE仍从原版3.054600升至5.371928、原始RPE15从3.080729升至5.023381，路程比降至0.577057；形状改善没有解决尺度问题。夜间路程仍仅为GT的16.93%。不能由3/4离线形状改善宣称在线方案成立。','',
        '## 5. 资源与执行边界','',
        table(['方法','缓存辅助跟踪平均秒/64输入','完整跟踪+离线流程平均秒','峰值allocated最大GiB'],
          [[names[arm],f(np.mean([float(r['cache_backed_tracking_seconds']) for r in resources if r['arm']==arm])),
            f(np.mean([float(r['seconds']) for r in resources if r['arm']==arm])),
            f(max(float(r['peak_allocated_bytes']) for r in resources if r['arm']==arm)/1024**3)] for arm in p['arms']]),'',
        'Windows现有gamecam-vo运行官方VDA，WSL既有droid-w环境运行原生Tracker。二者串行、不共驻显存；Tracker统一采用此前成功的0.8 PyTorch显存分配上限。未修改环境、驱动、原扩展或远程实验。','',
        '表中跟踪时间使用预测缓存，不含全流程实时在线模型推理。原版Metric3D/FiT3D推理也是缓存，不能拿这些数值宣称端到端实时或VDA整体速度优于原版。新VDA预测的逐帧延迟及显存见INFERENCE_RESOURCES.csv；白天复用历史时间单列，不混入新测速。','']
    diagnostic=ROOT/'results/DEPTH_REFERENCE_SUMMARY.csv'
    if diagnostic.exists():
        data=read_csv('DEPTH_REFERENCE_SUMMARY.csv')
        lines+=['## 6. 固定参考几何上的深度一致性诊断','',
            '取同一BASE前端终态地图建立固定重投影关系与公共有效像素，比较模型/参考地图的log深度比沿对应关系的变化。常量尺度因子在差分中抵消，但错误参考几何、动态物体或共同模型偏差仍可影响结果。它不是逐像素GT，也不证明静态准确率；不用于选择窗口、调参或继续门槛。','',
            table(['环境','方法','固定公共像素数','共同参考覆盖率','log比残差RMSE↓'],
              [[environments[r['environment']],names[r['arm']],r['fixed_common_pixels'],f'{100*float(r["reference_coverage"]):.2f}%',f(r['log_ratio_RMSE'])] for r in data]),'']
        lines+=['时序版相对逐帧版的该一致性代理在白天、夜间、雨天降低，在雪天升高。白天虽然代理略好，真实在线轨迹却更差，说明平滑/一致性不能直接替代运动准确率。夜间参考覆盖率仅1.79%，诊断选择性很强；不作整幅深度质量判断。','']
    lines+=['## 7. 证据限制与交付','',
        '- 单种子、四个已看过的开发窗口；原生CUDA及反馈轨迹可能改变关键帧集合。即使有点估计收益，也不能直接称为稳定因果增益或泛化。',
        '- 官方流式模式是实验功能；时间一致性、深度准确率与轨迹准确率必须分开。没有新增像素深度GT、动态GT或物理米制标定。',
        '- 完成12组不自动进入多种子、扩大数据、训练或远端正式阶段。此前放弃的在线尺度修正未恢复。','',
        '入口：test_cpu.py → run_schedule.py --phase baseline → run_schedule.py --phase remaining → score_cpu.py → depth_consistency_cpu.py。原始调度有one-shot标记，不可删除标记覆盖复跑；复现应使用新的输出目录和独立输入锁。','',
        'PROTOCOL.json、INPUT_LOCK.json、EXECUTION_CODE_LOCK.json提供预设合同及身份；CACHE_REGISTRY.json指向512条预测；outputs保留逐调用日志、前缀位姿、在线封存和离线轨迹；results提供在线、前端终态、离线完整轨迹及资源表。原始RGB、GT相机文件、权重、环境与CUDA二进制不分发。','',
        '[官方流式代码](https://github.com/DepthAnything/Video-Depth-Anything/blob/4f5ae23172ba60fd7bc11ef671cca678842c7072/video_depth_anything/video_depth_stream.py)；[官方README](https://github.com/DepthAnything/Video-Depth-Anything/blob/4f5ae23172ba60fd7bc11ef671cca678842c7072/README.md)。','']
    (ROOT/'FINAL_REVIEW.md').write_text('\n'.join(lines),encoding='utf-8')
    write(ROOT/'results/REPORT_RECEIPT.json',dict(status='COMPLETE',report_sha256=sha(ROOT/'FINAL_REVIEW.md'),score_sha256=sha(ROOT/'results/SCORING_COMPLETE.json')))
    print('REPORT_WRITTEN',ROOT/'FINAL_REVIEW.md')


if __name__=='__main__':main()
