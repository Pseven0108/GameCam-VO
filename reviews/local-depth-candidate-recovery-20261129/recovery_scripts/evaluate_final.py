"""Offline paired repeat analysis. Never imported by a Tracker process."""
import csv, hashlib, json, math, pathlib, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import t
HERE=pathlib.Path(__file__).resolve().parent;ROOT=HERE.parent;TASK=ROOT/'candidate'
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate,fit_alignment

def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()

def put(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def csvout(p,rows):
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader();w.writerows(rows)

def main():
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text())
    finish=json.loads((HERE/'reports/FINAL_SCHEDULE_COMPLETE.json').read_text());assert len(finish['runs'])==12
    schedule=finish['runs'];assert len(schedule)==12
    out=HERE/'evaluation/full';out.mkdir(exist_ok=False)
    gtfile=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721/offline_gt.npz'
    with np.load(gtfile,allow_pickle=False) as z:truth=z['gt_c2w'].astype(np.float64);ids=z['rgb_ids'].copy()
    rows=[];arrays={};keyframes={};stages=[];aux=[];segments=[];seeds=[];configs={}
    for spec in schedule:
        rid=spec['run_id'];run=TASK/'outputs'/rid
        end=json.loads((run/'COMPLETE.json').read_text())
        if (end['seed'],end['arm'],end['frames'])!=(spec['seed'],spec['arm'],64):raise RuntimeError('Completion mismatch')
        if sha(run/'trajectory.npz')!=end['trajectory_sha256']:raise RuntimeError('Trajectory drift')
        with np.load(run/'trajectory.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['rgb_ids'],ids);pred=z['c2w'].astype(np.float64)
        metrics,arr=evaluate(pred,truth,ids);arrays[(spec['seed'],spec['arm'])]=arr
        metrics['raw_scale_log_error']=abs(math.log(metrics['raw_path_ratio']))
        with np.load(run/'keyframe_state.npz',allow_pickle=False) as z:
            stamps=z['timestamps'];np.testing.assert_array_equal(stamps,np.round(stamps))
            keyframes[rid]=(ids[0]+stamps.astype(int)).tolist()
        ev=[json.loads(x) for x in (run/'BA_CALLS.jsonl').read_text().splitlines()]
        required={'INITIALIZATION','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
        if not required.issubset({e['stage'] for e in ev}):raise RuntimeError('Missing native stages '+rid)
        for e in ev:
            if (e['strength_active'] or e['jdsa_active']) and e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise RuntimeError('Phase escape')
        strength_calls=sum(e['strength_active'] for e in ev);jdsa_calls=sum(e['jdsa_active'] for e in ev)
        if (strength_calls>0)!=(spec['arm'] in {'A5','A5_HI_GRID_JDSA'}):raise RuntimeError('Weight arm did not activate')
        if (jdsa_calls>0)!=(spec['arm'] in {'SPLAT_JDSA','A5_HI_GRID_JDSA'}):raise RuntimeError('Auxiliary arm did not activate')
        stages.append(dict(run_id=rid,seed=spec['seed'],arm=spec['arm'],calls=len(ev),strength_calls=strength_calls,jdsa_calls=jdsa_calls,phase_isolation=True))
        for e in ev:
            if e['jdsa_active']:
                aux.append(dict(run_id=rid,seed=spec['seed'],arm=spec['arm'],**{k:e[k] for k in ['call','local_input_timestamp','jdsa_sources','jdsa_accepted_sources','jdsa_rejected_sources','jdsa_condition_max','jdsa_clamp_count']}))
        for p in sorted((run/'module_evidence').glob('jdsa_*.npz')):
            with np.load(p,allow_pickle=False) as z:
                ok=z['accepted'].astype(bool)
                if not np.isfinite(z['disparity_after']).all():raise RuntimeError('Nonfinite auxiliary map')
                if (z['disparity_after'][ok]<1e-5).any():raise RuntimeError('Accepted float64 proposal below floor')
                if (z['disparity_after'][~ok]<float(np.float32(1e-5))).any():raise RuntimeError('Unchanged rejected native value below native float32 floor')
                np.testing.assert_array_equal(z['disparity_before'][~ok],z['disparity_after'][~ok])
        sr=json.loads((run/'SEED_RECEIPT.json').read_text());seeds.append(dict(run_id=rid,**sr))
        if sr['seed']!=spec['seed'] or not sr['cudnn_deterministic'] or sr['cudnn_benchmark']:raise RuntimeError('Seed/native flag drift')
        import yaml
        cfg=yaml.safe_load((run/'native_config.yaml').read_text())
        cfg['data']['output']='NORMALIZED_OUTPUT';actual_seed=cfg['setup_seed'];cfg['setup_seed']='PAIRED_SEED'
        if actual_seed!=spec['seed']:raise RuntimeError('Config seed did not reach model')
        configs[rid]=cfg
        pos=pred[:,:3,3];gp=truth[:,:3,3]
        for off in [16,32]:
            for i in range(len(ids)-off):
                g=float(np.linalg.norm(gp[i+off]-gp[i]));e=float(np.linalg.norm(pos[i+off]-pos[i]))
                segments.append(dict(run_id=rid,seed=spec['seed'],arm=spec['arm'],offset=off,rgb_start=int(ids[i]),rgb_end=int(ids[i+off]),gt_displacement=g,raw_est_displacement=e,raw_ratio=e/g if g>1e-8 else None,valid_gt_motion=g>1e-8))
        rows.append(dict(run_id=rid,seed=spec['seed'],arm=spec['arm'],frames=64,keyframes=end['keyframes'],runtime_seconds=end['seconds'],
            peak_allocated_GiB=end['peak_allocated_bytes']/1024**3,peak_reserved_GiB=end['peak_reserved_bytes']/1024**3,
            negative_before_clamp_pixel_visits=sum(e['negative_before_clamp'] for e in ev),
            floor_pixel_visits=sum(e['clamp_below_1e5'] for e in ev),**metrics))
        np.savez_compressed(out/(rid+'_aligned.npz'),rgb_ids=ids,**arr)
    if not all(c==next(iter(configs.values())) for c in configs.values()):raise RuntimeError('Config differed beyond seed and outputs')
    for seed in [43,44,45]:
        block=[s for s in seeds if s['seed']==seed]
        for k in ['python_state_sha256','numpy_state_sha256','torch_cpu_state_sha256','torch_cuda_state_sha256']:
            if not all(s[k]==block[0][k] for s in block):raise RuntimeError('Initial paired RNG state mismatch '+k)
    fields=['ate_sim3_rmse','ate_se3_rmse','raw_path_ratio','raw_scale_log_error','rpe1_translation_rmse','rpe15_translation_rmse','rpe15_rotation_rmse_deg','keyframes','runtime_seconds']
    aggregate=[]
    for arm in protocol['order']:
        group=[r for r in rows if r['arm']==arm]
        for k in fields:
            v=np.asarray([r[k] for r in group],dtype=float)
            aggregate.append(dict(arm=arm,metric=k,n=len(v),mean=float(v.mean()),median=float(np.median(v)),sd=float(v.std(ddof=1)),min=float(v.min()),max=float(v.max())))
    by={(r['seed'],r['arm']):r for r in rows};pairs=[];pair_summary=[]
    for arm,ref in protocol['controls']['primary_pairs']:
        group=[]
        for seed in [43,44,45]:
            a,b=by[seed,arm],by[seed,ref]
            ka,kb=set(keyframes[a['run_id']]),set(keyframes[b['run_id']])
            x=dict(seed=seed,candidate=arm,reference=ref,keyframe_jaccard=len(ka&kb)/len(ka|kb),
                delta_sim3_ate=a['ate_sim3_rmse']-b['ate_sim3_rmse'],percent_sim3_ate=100*(a['ate_sim3_rmse']/b['ate_sim3_rmse']-1),
                delta_se3_ate=a['ate_se3_rmse']-b['ate_se3_rmse'],delta_scale_log_error=a['raw_scale_log_error']-b['raw_scale_log_error'])
            group.append(x);pairs.append(x)
        d=np.asarray([x['delta_sim3_ate'] for x in group]);half=float(t.ppf(.975,2)*d.std(ddof=1)/np.sqrt(3))
        shape=bool(sum(x['delta_sim3_ate']<0 for x in group)>=2 and d.mean()<0)
        scale=bool(np.mean([x['delta_se3_ate'] for x in group])<=0 and np.mean([x['delta_scale_log_error'] for x in group])<=0)
        pair_summary.append(dict(candidate=arm,reference=ref,seeds=3,shape_wins=sum(x['delta_sim3_ate']<0 for x in group),
            mean_delta_sim3=float(d.mean()),mean_percent_sim3=float(np.mean([x['percent_sim3_ate'] for x in group])),
            paired_delta_sd=float(d.std(ddof=1)),paired_delta_t95_low=float(d.mean()-half),paired_delta_t95_high=float(d.mean()+half),
            mean_delta_se3=float(np.mean([x['delta_se3_ate'] for x in group])),
            mean_delta_scale_log_error=float(np.mean([x['delta_scale_log_error'] for x in group])),
            shape_repeat_gate=shape,scale_gate=scale,stage1_gate=shape and scale,
            inference='Descriptive within-window seed-block interval only; no cross-scene significance claim'))
    protected=json.loads((HERE/'reports/PRESERVATION_BEFORE.json').read_text())['files']
    changes=[]
    for e in protected:
        p=pathlib.Path(e['path'].replace('D:\\','/mnt/d/').replace('D:/','/mnt/d/').replace('\\','/'))
        if not p.exists() or p.stat().st_size!=e['bytes'] or sha(p)!=e['sha256']:changes.append(str(p))
    if changes:raise RuntimeError('Protected asset changed '+str(changes))
    put(HERE/'reports/PROTECTION_AFTER.json',dict(count=len(protected),all_unchanged=True,changed=changes))
    csvout(out/'ALL_12_RUN_METRICS.csv',rows);csvout(out/'ARM_SUMMARY.csv',aggregate)
    csvout(out/'PAIRED_COMPARISONS.csv',pairs);csvout(out/'PAIR_SUMMARY.csv',pair_summary)
    csvout(out/'BA_STAGE_CHECKS.csv',stages);csvout(out/'JDSA_TIMELINE.csv',aux)
    csvout(out/'RAW_SEGMENT_DISPLACEMENTS.csv',segments)
    put(out/'KEYFRAME_IDS.json',keyframes);put(out/'SEED_RNG_VERIFICATION.json',seeds)
    put(out/'RESULTS.json',dict(rows=rows,paired=pair_summary,config_equal_except_seed_output=True,
        paired_initial_rng_equal=True,protected_files_unchanged=len(protected),all_runs=12,lifetime_attempts=15,failed_attempts_preserved=3,user_authorized_reexecutions=3,automatic_retries=0,
        limitations=['One already-used Train development window','Three seed blocks are not three independent scenes',
            'Cached prior models are not re-inferred for each seed','Native U atomic reductions remain nondeterministic',
            'Local buffer96/single-process/cached priors differ from remote formal runs','No pixel depth GT or established metre units',
            'No automatic authorization for mechanism replay, new windows or long sequences','Seed43 expandable allocator; Seed44 one ordinary and three bounded native allocator runs; Seed45 all bounded. Algorithm parameters unchanged but runtime-policy heterogeneity prevents strict uniform-runtime repeatability certification']))
    colors=['#627080','#168267','#3975bd','#c97819'];names=protocol['order']
    fig,axs=plt.subplots(2,2,figsize=(12,8))
    for ax,key,label in zip(axs.ravel(),['ate_sim3_rmse','ate_se3_rmse','raw_path_ratio','runtime_seconds'],['Sim3 ATE (game units)','SE3 ATE (game units)','Raw path / GT path','Tracker + final BA/filler (s)']):
        for i,arm in enumerate(names):
            v=np.array([by[s,arm][key] for s in [43,44,45]])
            ax.bar(i,v.mean(),color=colors[i],alpha=.65)
            ax.errorbar(i,v.mean(),yerr=v.std(ddof=1),fmt='none',ecolor='black',capsize=4)
            ax.scatter(i+np.array([-.11,0,.11]),v,s=28,color=colors[i],edgecolor='black',linewidth=.4,zorder=3)
        ax.set_xticks(range(4),['Original','A5','Original + scale/shift','A5 + grid'],rotation=18,ha='right')
        ax.set_ylabel(label);ax.grid(axis='y',alpha=.2)
        if key=='raw_path_ratio':ax.axhline(1,color='black',ls='--',lw=1)
    fig.suptitle('Three new paired seed blocks: one 64-frame VIPER development window\nBars = mean; whiskers = sample SD; dots = seeds 43/44/45')
    fig.tight_layout();fig.savefig(out/'REPEAT_COMPARISON.png',dpi=160);fig.savefig(out/'REPEAT_COMPARISON.pdf');plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(15,4.8));gp=truth[:,:3,3];dims=np.argsort(np.var(gp,axis=0))[-2:]
    for ax,seed in zip(axs,[43,44,45]):
        ax.plot(gp[:,dims[0]],gp[:,dims[1]],'k--',label='GT')
        for arm,c in zip(names,colors):
            a=arrays[seed,arm]['aligned_positions'];ax.plot(a[:,dims[0]],a[:,dims[1]],color=c,label=arm)
        ax.set_title('Seed '+str(seed));ax.axis('equal');ax.grid(alpha=.2);ax.set_xlabel('Axis '+str(dims[0]));ax.set_ylabel('Axis '+str(dims[1]))
    axs[0].legend(fontsize=7);fig.suptitle('One global Sim3 per complete 64-frame trajectory')
    fig.tight_layout();fig.savefig(out/'TRAJECTORIES_BY_SEED.png',dpi=160);plt.close(fig)
    report=['# 两个深度先验候选：第一阶段配对重复验证',
        '', '2026-11-29，Asia/Shanghai。四组×Seed43/44/45，共12个条件全部64/64导出；保留前轮Seed43的4条成功结果，本次补齐8个条件。总计15次尝试，其中3次失败现场完整保留；没有重复计算已成功条件，没有将失败轨迹纳入评分。',
        '', '## 直接结果', '', '| 组别 | Seed43 Sim3 ATE | Seed44 | Seed45 | 均值±SD | SE3均值 | 路径/GT均值 |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    label={'BASE':'原版','A5':'A5','SPLAT_JDSA':'原版＋联合尺度/偏移','A5_HI_GRID_JDSA':'A5＋网格尺度'}
    for arm in names:
        g=[by[s,arm] for s in [43,44,45]];v=np.array([x['ate_sim3_rmse'] for x in g])
        report.append(f"| {label[arm]} | {v[0]:.6f} | {v[1]:.6f} | {v[2]:.6f} | {v.mean():.6f} ± {v.std(ddof=1):.6f} | {np.mean([x['ate_se3_rmse'] for x in g]):.6f} | {np.mean([x['raw_path_ratio'] for x in g]):.6f} |")
    report += ['', '## 预先冻结的准入结果', '', '完整工程准入要求12次完整输出、阶段保护和身份验证通过。研究筛选要求至少2/3配对种子Sim3下降且平均配对差为负，同时平均SE3与平均绝对对数路径尺度误差均不增加。该门槛在运行前写入PROTOCOL.json；不是统计显著性标准。', '']
    for p in pair_summary:
        report.append(f"- {label[p['candidate']]} 对 {label[p['reference']]}：Sim3改善 {p['shape_wins']}/3，平均相对变化 {p['mean_percent_sim3']:.3f}%；平均SE3差 {p['mean_delta_se3']:.6f}；平均绝对对数尺度误差差 {p['mean_delta_scale_log_error']:.6f}。阶段筛选 {'PASS' if p['stage1_gate'] else 'NOT PASSED'}。")
    report += ['', '## 实际实现、种子与保护', '',
        '沿用VIPER Train Day004 RGB1658–1721、Camera=RGB−1、640×360、stride1、buffer96、原内参、gamma_depth=0.01及冻结DROID-W c3414af6047d06bafc1a6645d09f23247f3b2cdc。算法控制器、辅助float64数学与冻结源码逐字节复制；只修改独立runner的种子、路径、收据与输出命名，没有调整算法参数。',
        '完整保留原生初始化、U/UBA、Final BA的7＋12轮以及Filler。新增控制只作用于Frontend Main-loop Local BA。沿用既有安装扩展与几何导出扩展，没有重新编译CUDA。每组使用新进程串行执行；用户明确授权故障诊断与续跑。三次失败现场均保留，仅改变进程级显存分配及缓存管理，不使用调度器自动循环重试。原runner的BASE原生端点检查仍保留，属于既有准入检查，不额外生成完整轨迹。',
        '使用原项目setup_seed设置Python、NumPy、Torch CPU/CUDA；实际源码和状态哈希保存在每组SEED_RECEIPT.json。每个种子内四组初始RNG一致，配置除种子和输出位置外一致。原生cudnn deterministic/benchmark设置没有额外更改。Metric3D/FiT3D缓存跨种子完全一致，因此这不是深度网络随机推理的重复实验，原生atomicAdd也不保证逐位确定性。',
        f'64项CPU完整回归及8项新增缓存续跑合同检查通过，测试中未初始化CUDA；{len(protected)}个受保护旧文件大小及SHA256全部保持。未连接服务器、未操作TASK011E、未修改生产源码、权重或原始YAML。',
        '', '## 解释边界与下一步', '',
        'Sim3在完整64帧只拟合一次尺度；RPE1/15沿用同一个尺度。原始16/32帧区段位移比例单独输出，不做区段尺度拟合。平移为VIPER游戏单位，没有物理米制或逐像素深度GT结论。路径总长接近1也不能独立证明每段尺度正确。',
        '三次种子区组仍来自一个已参与开发的Train窗口；配对t区间仅描述该窗口的重复分布并依赖小样本假设，不证明跨环境泛化。所有像素访问量/BA事件均是诊断计数，未当成独立统计样本。',
        '通过者仅具备申请固定状态机制重放与新窗口验证的依据，不自动升级Baseline。本轮不执行第二阶段，不启动新的数据窗口或3090实验，不根据结果调参重跑。',
        '', '![配对重复统计](evaluation/full/REPEAT_COMPARISON.png)', '', '![各种子轨迹](evaluation/full/TRAJECTORIES_BY_SEED.png)',
        '', '完整结果见evaluation/ALL_12_RUN_METRICS.csv、ARM_SUMMARY.csv、PAIRED_COMPARISONS.csv及PAIR_SUMMARY.csv；每组原始日志、轨迹、关键帧状态、辅助更新NPZ和配置均保留。']
    (HERE/'FINAL_REVIEW.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print(json.dumps(dict(completed=12,protected_unchanged=len(protected),paired=pair_summary),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
