"""Score only completed runs; preserve failed/unstarted slots and stop boundary."""
import csv,hashlib,json,math,pathlib,sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=pathlib.Path(__file__).resolve().parent;TASK=ROOT/'candidate'
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate

def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for x in iter(lambda:f.read(4*1024**2),b''):h.update(x)
    return h.hexdigest()
def put(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def csvout(p,rows):
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def path(p):return pathlib.Path(p.replace('D:\\','/mnt/d/').replace('D:/','/mnt/d/').replace('\\','/'))

def main():
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text());schedule=protocol['schedule']
    failure=json.loads((TASK/'reports/SCHEDULE_FAILED.json').read_text());assert len(failure['completed'])==4
    if (TASK/'reports/SCHEDULE_COMPLETE.json').exists():raise RuntimeError('Unexpected full completion')
    out=TASK/'evaluation';out.mkdir(exist_ok=False)
    gtfile=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721/offline_gt.npz'
    with np.load(gtfile,allow_pickle=False) as z:truth=z['gt_c2w'].astype(np.float64);ids=z['rgb_ids'].copy()
    rows=[];all_slots=[];keyframes={};arrays={};seeds=[];stage_rows=[];aux=[];segments=[];configs=[]
    for s in schedule:
        rid=s['run_id'];run=TASK/'outputs'/rid
        if not (run/'COMPLETE.json').exists():
            status='FAILED_CUDA_DEVICE_NOT_READY' if run.exists() else 'NOT_STARTED_AFTER_STOP'
            all_slots.append(dict(**s,status=status,frames_exported=0))
            continue
        end=json.loads((run/'COMPLETE.json').read_text());assert (end['arm'],end['seed'],end['frames'])==(s['arm'],s['seed'],64)
        if sha(run/'trajectory.npz')!=end['trajectory_sha256']:raise RuntimeError('Trajectory identity drift')
        with np.load(run/'trajectory.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['rgb_ids'],ids);pred=z['c2w'].astype(np.float64)
        metrics,arr=evaluate(pred,truth,ids);metrics['raw_scale_log_error']=abs(math.log(metrics['raw_path_ratio']))
        arrays[s['arm']]=arr;np.savez_compressed(out/(rid+'_aligned.npz'),rgb_ids=ids,**arr)
        with np.load(run/'keyframe_state.npz',allow_pickle=False) as z:
            stamps=z['timestamps'];np.testing.assert_array_equal(stamps,np.round(stamps));keyframes[rid]=(ids[0]+stamps.astype(int)).tolist()
        events=[json.loads(x) for x in (run/'BA_CALLS.jsonl').read_text().splitlines()]
        req={'INITIALIZATION','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
        if not req.issubset({e['stage'] for e in events}):raise RuntimeError('Missing native stage')
        for e in events:
            if (e['strength_active'] or e['jdsa_active']) and e['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise RuntimeError('Phase escape')
        sw=sum(e['strength_active'] for e in events);jc=sum(e['jdsa_active'] for e in events)
        if (sw>0)!=(s['arm'] in {'A5','A5_HI_GRID_JDSA'}) or (jc>0)!=(s['arm'] in {'SPLAT_JDSA','A5_HI_GRID_JDSA'}):raise RuntimeError('Wrong module activation')
        stage_rows.append(dict(run_id=rid,BA_calls=len(events),strength_calls=sw,jdsa_calls=jc,original_stages=True,phase_isolation=True))
        for p in sorted((run/'module_evidence').glob('jdsa_*.npz')):
            with np.load(p,allow_pickle=False) as z:
                ok=z['accepted'].astype(bool)
                if not np.isfinite(z['disparity_after']).all() or (z['disparity_after'][ok]<1e-5).any() or (z['disparity_after'][~ok]<float(np.float32(1e-5))).any():raise RuntimeError('Auxiliary floor/nonfinite failure')
                np.testing.assert_array_equal(z['disparity_after'][~ok],z['disparity_before'][~ok])
                aux.append(dict(run_id=rid,file=p.name,sources=len(ok),accepted=int(ok.sum()),rejected=int((~ok).sum()),max_condition=float(z['conditions'].max()),clamps=int(z['clamp_count'].sum())))
        sr=json.loads((run/'SEED_RECEIPT.json').read_text());seeds.append(dict(run_id=rid,**sr))
        if sr['seed']!=s['seed'] or not sr['cudnn_deterministic'] or sr['cudnn_benchmark']:raise RuntimeError('Seed/native flag drift')
        import yaml
        cfg=yaml.safe_load((run/'native_config.yaml').read_text());cfg['data']['output']='NORMALIZED_OUTPUT'
        if cfg['setup_seed']!=s['seed']:raise RuntimeError('YAML seed mismatch')
        cfg['setup_seed']='PAIRED_SEED';configs.append(cfg)
        for off in [16,32]:
            for i in range(len(ids)-off):
                g=float(np.linalg.norm(truth[i+off,:3,3]-truth[i,:3,3]));e=float(np.linalg.norm(pred[i+off,:3,3]-pred[i,:3,3]))
                segments.append(dict(run_id=rid,arm=s['arm'],offset=off,rgb_start=int(ids[i]),rgb_end=int(ids[i+off]),gt_displacement=g,raw_est_displacement=e,raw_ratio=e/g if g>1e-8 else None))
        row=dict(run_id=rid,seed=s['seed'],arm=s['arm'],status='COMPLETE',frames=64,keyframes=end['keyframes'],runtime_seconds=end['seconds'],
            peak_allocated_GiB=end['peak_allocated_bytes']/1024**3,peak_reserved_GiB=end['peak_reserved_bytes']/1024**3,
            negative_before_clamp_pixel_visits=sum(e['negative_before_clamp'] for e in events),floor_pixel_visits=sum(e['clamp_below_1e5'] for e in events),**metrics)
        rows.append(row);all_slots.append(dict(**s,status='COMPLETE',frames_exported=64))
    if not all(c==configs[0] for c in configs):raise RuntimeError('Config differs beyond seed/outputs')
    for k in ['python_state_sha256','numpy_state_sha256','torch_cpu_state_sha256','torch_cuda_state_sha256']:
        if not all(s[k]==seeds[0][k] for s in seeds):raise RuntimeError('Seed43 block initial RNG mismatch')
    failedrun=TASK/'outputs'/failure['run']['run_id'];fr=json.loads((failedrun/'SEED_RECEIPT.json').read_text())
    if fr['seed']!=44:raise RuntimeError('Failed attempt seed mismatch')
    progress=json.loads((failedrun/'PROGRESS.json').read_text());events=[json.loads(x) for x in (failedrun/'BA_CALLS.jsonl').read_text().splitlines()]
    detail=dict(error='CUDA driver error: device not ready',location='native CorrBlock.cat -> torch.cat; no CUDA rebuild or driver modification',
        last_motion_filter_receipt=progress,last_successful_BA_timestamp=events[-1]['local_input_timestamp'],successful_BA_receipts=len(events),
        last_motion_filter_is_not_full_frontend_completion=True,no_final_trajectory=True,no_accuracy_score=True,underlying_driver_cause='UNESTABLISHED',
        retry_count=0,remaining_slots=7,remaining_slots_started=False)
    put(out/'FAILURE_ANALYSIS.json',detail)
    by={r['arm']:r for r in rows};pairs=[]
    for arm,ref in protocol['controls']['primary_pairs']:
        a,b=by[arm],by[ref];ka,kb=set(keyframes[a['run_id']]),set(keyframes[b['run_id']])
        pairs.append(dict(seed=43,candidate=arm,reference=ref,delta_sim3_ate=a['ate_sim3_rmse']-b['ate_sim3_rmse'],
            percent_sim3_ate=100*(a['ate_sim3_rmse']/b['ate_sim3_rmse']-1),delta_se3_ate=a['ate_se3_rmse']-b['ate_se3_rmse'],
            delta_scale_log_error=a['raw_scale_log_error']-b['raw_scale_log_error'],keyframe_jaccard=len(ka&kb)/len(ka|kb),
            repeat_gate='NOT_EVALUABLE_ONE_COMPLETED_SEED_BLOCK',promotion=False))
    protected=json.loads((TASK/'reports/PROTECTED_BEFORE.json').read_text())['files'];changes=[]
    for e in protected:
        p=path(e['path'])
        if not p.exists() or p.stat().st_size!=e['bytes'] or sha(p)!=e['sha256']:changes.append(str(p))
    if changes:raise RuntimeError('Protected assets changed '+str(changes))
    frozen=json.loads((TASK/'reports/RUN_INPUT_FREEZE_v2.json').read_text())['files'];drift=[]
    for e in frozen:
        p=path(e['path'])
        if not p.exists() or p.stat().st_size!=e['bytes'] or sha(p)!=e['sha256']:drift.append(str(p))
    if drift:raise RuntimeError('Frozen execution input drift '+str(drift))
    put(TASK/'reports/PROTECTION_AFTER.json',dict(count=len(protected),all_unchanged=True,changed=[],frozen_inputs_checked=len(frozen),all_frozen_inputs_unchanged=True))
    result=dict(status='STOPPED_AT_FIFTH_ATTEMPT_CUDA_DRIVER_ERROR',planned=12,all_runs=4,attempted=5,failed=1,not_started=7,retries=0,
        rows=rows,paired=pairs,protected_files_unchanged=len(protected),frozen_inputs_unchanged=len(frozen),
        seed_blocks_completed=[43],config_equal_except_seed_output=True,paired_initial_rng_equal=True,
        repeatability='NOT_ESTABLISHED',gate='NOT_EVALUABLE',promotion=False,
        limitations=['One completed seed block, three-seed objective incomplete','One previously used Train window','Cached prior networks reused',
            'Known native reduction variability; not strict determinism','Local buffer96 and cached single-process protocol','No pixel depth GT, not physical metres'])
    put(out/'RESULTS.json',result);put(out/'KEYFRAME_IDS.json',keyframes);put(out/'SEED_RNG_VERIFICATION.json',seeds)
    put(TASK/'reports/SCHEDULE_TERMINAL.json',dict(status=result['status'],planned=12,completed=4,failed=1,not_started=7,retries=0,remaining_gpu_work_started=False,
        authoritative=True,supersedes_stale_running_progress=True,failed_run=failure['run']['run_id']))
    csvout(out/'ALL_PLANNED_RUN_STATUS.csv',all_slots);csvout(out/'COMPLETED_RUN_METRICS.csv',rows);csvout(out/'PAIRED_COMPARISONS_SEED43.csv',pairs)
    csvout(out/'BA_STAGE_CHECKS.csv',stage_rows);csvout(out/'JDSA_TIMELINE.csv',aux);csvout(out/'RAW_SEGMENT_DISPLACEMENTS.csv',segments)
    names=protocol['order'];labels=['Original','A5','Original + scale/shift','A5 + grid'];colors=['#627080','#168267','#3975bd','#c97819']
    fig,axs=plt.subplots(1,3,figsize=(12.8,4.8))
    for ax,key,label in zip(axs,['ate_sim3_rmse','ate_se3_rmse','raw_path_ratio'],['Sim3 ATE (game units)','SE3 ATE (game units)','Raw path / GT path']):
        ax.bar(range(4),[by[a][key] for a in names],color=colors);ax.set_xticks(range(4),labels,rotation=25,ha='right');ax.set_ylabel(label);ax.grid(axis='y',alpha=.2)
        if key=='raw_path_ratio':ax.axhline(1,color='black',ls='--')
    fig.suptitle('Only seed43 completed: 4/12 successful, fifth attempt failed\nNo three-seed conclusion or automatic retry')
    fig.tight_layout();fig.savefig(out/'PARTIAL_COMPARISON.png',dpi=160);fig.savefig(out/'PARTIAL_COMPARISON.pdf');plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,6));gp=truth[:,:3,3];dims=np.argsort(np.var(gp,axis=0))[-2:]
    ax.plot(gp[:,dims[0]],gp[:,dims[1]],'k--',label='GT')
    for arm,c,l in zip(names,colors,labels):
        p=arrays[arm]['aligned_positions'];ax.plot(p[:,dims[0]],p[:,dims[1]],color=c,label=l)
    ax.axis('equal');ax.grid(alpha=.2);ax.legend();ax.set_title('Seed43: one global Sim3 fit per full64 trajectory');ax.set_xlabel('Axis '+str(dims[0]));ax.set_ylabel('Axis '+str(dims[1]))
    fig.tight_layout();fig.savefig(out/'PARTIAL_TRAJECTORIES.png',dpi=160);plt.close(fig)
    label=dict(zip(names,['原版DROID-W','A5','原版＋联合尺度/偏移','A5＋网格尺度']))
    report=['# 两个深度先验候选：配对重复验证阶段报告','','2026-11-29，Asia/Shanghai。',
        '', '**本轮未完成三种子验证：12次计划中，4次完整成功，1次CUDA驱动错误中断，7次未启动。没有自动重试，重复性准入尚不可判断。**',
        '', '## 四组已完成的Seed43结果', '', '| 方案 | Sim3 ATE↓ | SE3 ATE↓ | 原始路径/GT | 关键帧 |', '| --- | ---: | ---: | ---: | ---: |']
    for a in names:
        r=by[a];report.append(f"| {label[a]} | {r['ate_sim3_rmse']:.6f} | {r['ate_se3_rmse']:.6f} | {r['raw_path_ratio']:.6f} | {r['keyframes']} |")
    report+=['','以上四条全部是本轮新运行的完整64帧轨迹；历史筛选轨迹没有混入，也没有用旧结果填补Seed44/45。']
    for p in pairs:report.append(f"- {label[p['candidate']]}对{label[p['reference']]}：本次Seed43的Sim3 ATE变化{p['percent_sim3_ate']:.3f}%，SE3差{p['delta_se3_ate']:.6f}，绝对对数路径尺度误差差{p['delta_scale_log_error']:.6f}；只是一组配对观察。")
    report += ['', '## 失败与停止', '',
        '第5个计划槽位A5_HI_GRID_JDSA_seed44_001发生`RuntimeError: CUDA driver error: device not ready`，位置为原生FactorGraph.add_factors → CorrBlock.cat → torch.cat。没有OOM、算法失效或根本驱动原因已定位的证据。完整堆栈与部分74条BA收据、辅助NPZ、配置和种子状态均保留。',
        '最后MotionFilter收据为index29/RGB1687，关键帧计数23；最后成功BA收据对应输入index27。MotionFilter收据不代表RGB1687的前端优化已完整完成。该次没有最终轨迹、不计算ATE/RPE。',
        '按运行前PROTOCOL的首错停止规则，整个调度已经退出；没有跳过失败组，没有重试，没有启动剩余7个槽位，没有重启WSL、修改驱动、降分辨率或改算法。SCHEDULE_TERMINAL.json是终态记录；SCHEDULE_PROGRESS.json保留异常前快照，不能据其RUNNING字段认定实验仍在跑。',
        '', '## 原方案与实际实现', '',
        '冻结四组BASE、A5、SPLAT_JDSA、A5_HI_GRID_JDSA，Seed43/44/45，共12个计划槽位；顺序在configs/PROTOCOL.json中评分前冻结。现在只完成Seed43一个完整区组，不能给三种子均值、SD、置信区间或重复性PASS。',
        '原协议VIPER Train Day004 RGB1658–1721，Camera=RGB−1，640×360、stride1、buffer96、gamma_depth=0.01、DROID-W c3414af6047d06bafc1a6645d09f23247f3b2cdc保持；原内参、权重、缓存深度/FiT3D、U/UBA、初始化、Final BA的7＋12轮和Filler不变。原始数学控制器与源码逐字节复制，仅改独立runner种子、路径和收据，不改算法。',
        '使用本地既有WSL PyTorch2.7.1+cu128环境及RTX5060，单进程Tracker。没有安装依赖，没有编译CUDA。使用封存A5和几何扩展；原droid_backends.so哈希由每个runner实际验证为de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc。该协议与服务器buffer500正式实验分开。',
        '原生setup_seed实际控制Python/NumPy/Torch CPU/CUDA，保留原cudnn deterministic=True与benchmark=False。Seed43四组初始RNG哈希一致，失败组收据确认Seed44。缓存先验跨种子不重推理，atomicAdd不保证逐位重复，因此不能把换seed描述为严格确定性或场景独立性。',
        f'48项CPU测试真实通过，测试中未初始化CUDA。{len(protected)}个旧资产及{len(frozen)}个冻结输入大小/SHA256核验保持一致。未连接服务器，未操作TASK011E或原始生产工作区。',
        '', '## 解释与下一步边界', '',
        '本轮四组成绩可与历史探索结果逐项观察，但不作为预先设计的三种子重复结论。原始路径比、SE3与全局Sim3同时报告；RPE1/15沿用完整轨迹唯一全局尺度，16/32帧原始位移比例单独输出。平移为VIPER游戏单位，没有像素深度准确率或独立物理米制结论。',
        '下一步需要先查明本地CUDA运行稳定性，并另行批准如何处置失败槽位、保留剩余运行预算；本包没有执行GPU诊断或重试，不自动进入固定状态重放、新窗口、3090长序列验证。',
        '', '![四组完成结果](evaluation/PARTIAL_COMPARISON.png)', '', '![四组轨迹](evaluation/PARTIAL_TRAJECTORIES.png)', '',
        '原始日志、成功轨迹、失败现场、所有辅助NPZ、配置、种子收据、源码、CPU测试与SHA清单包含在完整评审包；大型数组在Release ZIP内，展开Git文件另附范围说明。',
        '', '最终状态：STOPPED_AT_FIFTH_ATTEMPT_CUDA_DRIVER_ERROR；4 COMPLETE / 1 FAILED / 7 NOT STARTED / 0 RETRY。']
    (TASK/'FINAL_REVIEW.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print(json.dumps(dict(completed=4,failed=1,not_started=7,rows=rows,paired=pairs,protected=len(protected)),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
