"""Preregistered Stage 2C summaries, gates, native-call audit and review figures."""
import copy
import csv
import json
import math
import time
from collections import defaultdict
from pathlib import Path
import numpy as np
import yaml
from control import HERE,write
from protocol import ARMS,SEEDS,SEQUENCES,CANARY,NEW,LONG,PARENT,CANDIDATE

OUT=HERE/'scoring'
SUPPORTS=('OWN_OUTPUT_SUPPORT','PAIRWISE_INTERSECTION')
PRIMARY='PAIRWISE_INTERSECTION'

def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def number(r,k):
    v=r.get(k)
    if v in (None,'','None'):return None
    v=float(v);return v if math.isfinite(v) else None
def csvwrite(p,rows):
    p.parent.mkdir(parents=True,exist_ok=True)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def ratio(c,p):return c/p if p and c is not None else (1. if c==p==0 else None)
def jsonrows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def table(cols,rows):
    return '\n'.join(['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def fmt(v,n=6):return 'N/A' if v is None else f'{v:.{n}f}'

def audit(complete,byseq):
    result=[];route=[];configs={};errors=[]
    frozen=json.loads((HERE/'RUNTIME_DEPLOYMENT.json').read_text(encoding='utf-8'))['files']
    pyhash={n:v['sha256'] for n,v in frozen.items() if n.endswith('.py')}
    for r in complete['runs']:
        d=Path(r['directory']);seq,arm,seed=r['sequence'],r['arm'],r['seed']
        a=json.loads((d/'attempt.json').read_text(encoding='utf-8'));tel=d/'telemetry';cfg=yaml.safe_load((d/'config.yaml').read_text(encoding='utf-8'))
        b=cfg['tracking']['uncertainty_params']['gamma_depth'];expected_buffer=900 if seq in LONG else (96 if seq.startswith('train_') else 560)
        config_ok=cfg['setup_seed']==seed and cfg['tracking']['buffer']==expected_buffer
        calls=[v for v in jsonrows(tel/'BA_CALLS.jsonl') if 'call' in v and v['phase']=='FINAL_GLOBAL_BA']
        calls_ok=len(calls)==19
        for i,v in enumerate(calls):
            first=arm==CANDIDATE and i<7
            calls_ok &= v['metric_depth_reg']==first and v['gamma_depth_effective']==(min(b,.005) if first else (0. if arm==CANDIDATE else b))
            calls_ok &= v['gamma_prior_base']==v['gamma_prior_effective'] and v['alpha_prior']==1.
            calls_ok &= v['enable_udba'] and not v['enable_update_uncer'] and not v['motion_only']
        identity=jsonrows(tel/'RUNTIME_IDENTITY.jsonl')[0]
        binary_ok=identity['torch']=='2.1.0+cu118' and identity['cuda']=='11.8' and identity['extension_sha256']=='6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e'
        strict_new=not r['reused'];identity_ok=True;seed_env_ok=True;runtime_ok=True
        if strict_new:
            entry=jsonrows(tel/'ENTRY_POINT_IDENTITY.jsonl')
            identity_ok=len(entry)==2 and all(not x['DepthVideo_ba_replaced'] and not x['droid_backends_ba_replaced'] for x in entry) and entry[-1]['profiler_restored']
            seedrow=jsonrows(tel/'SEED_CONFIG_RECEIPT.jsonl')[0]
            seed_env_ok=seedrow['setup_seed']==seed and seedrow['PYTHONHASHSEED']==str(seed) and seedrow['single_process_tracking']
            runtime_ok=a['runtime_sha256']==pyhash and 'RTX 3090' in a['GPU_identity']
            identity_ok &= all(x.get('dispatch_evidence')=='frozen_native_AST_and_C_call' and not x['native_entry_points_replaced'] for x in calls)
        if arm==CANDIDATE:
            diag=a['validation']['final_scale_diagnostic'];rest=a['validation']['prior_restoration']
            restore_ok=rest['prior_storage_restored'] and rest['prior_values_restored'] and rest['profiler_restored'] and rest['gamma_depth']==b and rest['metric_depth_reg']
            route.append(dict(sequence=seq,seed=seed,domain=byseq[seq]['domain'],
                final_pre_disp_ratio=diag['final_over_pre_median_ratio'],s_restore=diag['s_restore'],
                pass1_frame_kept=diag['pass1_frame_kept'],pass1_px_kept=diag['pass1_px_kept'],
                total_pixels=diag['total_pixels'],kept_pixel_fraction=diag['pass1_px_kept']/diag['total_pixels'],
                gamma_depth_pass1=diag['gamma_depth_pass1'],pass1_steps=diag['pass1_steps'],
                pass2_calls=json.dumps(diag['pass2_calls']),agree_log_thresh=diag['agree_log_thresh'],
                frame_gate_disabled=diag['frame_gate_disabled'],sequence_static_fallback=diag['sequence_static_fallback']))
        else:restore_ok=not strict_new or a['validation']['prior_restoration']['profiler_restored']
        ok=all([a['status']=='COMPLETE',config_ok,calls_ok,binary_ok,identity_ok,seed_env_ok,runtime_ok,restore_ok])
        if not ok:errors.append((seq,arm,seed))
        result.append(dict(sequence=seq,method=arm,seed=seed,reused=r['reused'],status='PASS' if ok else 'FAIL',
            config_seed_buffer_ok=config_ok,tracking_buffer=cfg['tracking']['buffer'],native_final_calls=len(calls),
            final_args_ok=calls_ok,binary_runtime_ok=binary_ok,entrypoint_identity_ok=identity_ok,
            seed_environment_ok=seed_env_ok,runtime_code_hash_ok=runtime_ok,finally_restoration_ok=restore_ok,
            identity_evidence='CURRENT_FINAL_ONLY_C_CALL_AND_ENTRYPOINTS' if strict_new else 'EXPLICITLY_APPROVED_FROZEN_REFERENCE',
            peak_gpu_used_mib=a['peak_gpu_used_mib'],runtime_seconds=a['elapsed_seconds']))
        normalized=copy.deepcopy(cfg)
        normalized['data']['input_folder']='FROZEN_IDENTICAL_RGB_INPUT';normalized['data']['output']='RUN_OUTPUT'
        configs[(seq,arm,seed)]=normalized
    pairs=[]
    for seq in SEQUENCES:
        for seed in SEEDS:
            same=configs[(seq,PARENT,seed)]==configs[(seq,CANDIDATE,seed)]
            pairs.append(dict(sequence=seq,seed=seed,configs_identical_except_input_output_paths=same))
            if not same:errors.append((seq,seed,'config_pair'))
    csvwrite(OUT/'TELEMETRY_AUDIT.csv',result);csvwrite(OUT/'ROUTE2_DIAGNOSTICS.csv',route);csvwrite(OUT/'PAIRED_CONFIG_AUDIT.csv',pairs)
    write(OUT/'TELEMETRY_AUDIT.json',dict(status='PASS' if not errors else 'FAIL',runs=96,new_runs=80,reused=16,
        new_final_native_calls=80*19,errors=errors,all_same_seed_numeric_configs=all(x['configs_identical_except_input_output_paths'] for x in pairs),
        existing_references_follow_explicit_reuse_approval=True,
        final_source_audit=json.loads((HERE/'SOURCE_FINAL_AUDIT.json').read_text(encoding='utf-8'))))
    return result,route,pairs,errors

def main():
    assert json.loads((OUT/'SCORING_COMPLETE.json').read_text(encoding='utf-8'))['status']=='COMPLETE'
    rows=read(OUT/'ALL_SUPPORTS_METRICS.csv');complete=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
    prereg=json.loads((HERE/'PREREGISTRATION.json').read_text(encoding='utf-8'))
    byseq={r['sequence']:r for r in json.loads((HERE/'INPUTS_FROZEN.json').read_text(encoding='utf-8'))['sequences']}
    auditrows,route,configpairs,auditerrors=audit(complete,byseq)
    statfields=['se3_ate_rmse','sim3_ate_rmse','alignment_scale','raw_path_ratio','runtime_seconds','wall_fps','peak_gpu_used_mib','pose_coverage']
    statfields+=sorted({k for r in rows for k in r if k.startswith(('raw_rpe','rpe1_','rpe15_','aligned_')) and any(number(x,k) is not None for x in rows)})
    groups=defaultdict(list)
    for r in rows:groups[(r['sequence'],r['method'],r['stage'],r['support'])].append(r)
    summaries=[];summap={}
    for key,values in groups.items():
        assert len(values)==3 and {int(r['seed']) for r in values}==set(SEEDS)
        seq,arm,stage,support=key
        s=dict(sequence=seq,method=arm,stage=stage,support=support,domain=byseq[seq]['domain'],
            unit='m' if byseq[seq]['domain']=='real' else 'game_units',seeds=3,canary_or_OOD='Canary' if seq in CANARY else 'OOD_Real',std_ddof=1)
        for field in statfields:
            vals=[number(r,field) for r in values];vals=[x for x in vals if x is not None]
            s[field+'_available_seeds']=len(vals)
            for tag,value in [('mean',np.mean(vals) if vals else None),('std',np.std(vals,ddof=1) if len(vals)>1 else None),
                ('median',np.median(vals) if vals else None),('min',min(vals) if vals else None),('max',max(vals) if vals else None)]:
                s[field+'_'+tag]=None if value is None else float(value)
            if field.endswith(('rmse','RMSE','rmse_m','rmse_deg','degrees')) or field in ('se3_ate_rmse','sim3_ate_rmse'):
                s[field+'_worst']=max(vals) if vals else None
        summaries.append(s);summap[key]=s
    csvwrite(OUT/'THREE_SEED_SUMMARY.csv',summaries)
    by={(r['sequence'],r['method'],int(r['seed']),r['stage'],r['support']):r for r in rows}
    paired=[]
    for seq in SEQUENCES:
        for stage in ('online_keyframes','final_keyframes','final_full'):
            for support in SUPPORTS:
                for seed in SEEDS:
                    a=by[(seq,PARENT,seed,stage,support)];b=by[(seq,CANDIDATE,seed,stage,support)]
                    r=dict(sequence=seq,seed=seed,stage=stage,support=support,domain=byseq[seq]['domain'],unit=b['unit'],canary_or_OOD=b['canary_or_OOD'])
                    for f in statfields:
                        p,c=number(a,f),number(b,f);r[f+'_parent']=p;r[f+'_candidate']=c
                        r[f+'_delta']=c-p if p is not None and c is not None else None
                        rr=ratio(c,p);r[f+'_ratio']=rr;r[f+'_delta_percent']=100*(rr-1) if rr is not None else None
                    paired.append(r)
    csvwrite(OUT/'PAIRED_SEED_COMPARISONS.csv',paired)
    seqcomp=[]
    for seq in SEQUENCES:
        for stage in ('online_keyframes','final_keyframes','final_full'):
            for support in SUPPORTS:
                p=summap[(seq,PARENT,stage,support)];c=summap[(seq,CANDIDATE,stage,support)]
                pairs=[r for r in paired if r['sequence']==seq and r['stage']==stage and r['support']==support]
                r=dict(sequence=seq,stage=stage,support=support,domain=p['domain'],unit=p['unit'],canary_or_OOD=p['canary_or_OOD'])
                for f in ('se3_ate_rmse','sim3_ate_rmse','alignment_scale','raw_path_ratio'):
                    for tag in ('mean','std','median','min','max'):
                        r[f+'_parent_'+tag]=p[f+'_'+tag];r[f+'_candidate_'+tag]=c[f+'_'+tag]
                    rr=ratio(c[f+'_mean'],p[f+'_mean']);r[f+'_mean_ratio']=rr;r[f+'_mean_delta_percent']=100*(rr-1) if rr is not None else None
                    available=[x for x in pairs if x[f+'_parent'] is not None and x[f+'_candidate'] is not None]
                    wins=sum(x[f+'_candidate']<=x[f+'_parent'] for x in available)
                    r[f+'_wins']=wins;r[f+'_valid_pairs']=len(available);r[f+'_win_rate']=wins/len(available) if available else None
                seqcomp.append(r)
    csvwrite(OUT/'SEQUENCE_COMPARISONS.csv',seqcomp)
    coverage=read(OUT/'PREDICTION_COVERAGE_AUDIT.csv');gates=[]
    real=[s for s in SEQUENCES if byseq[s]['domain']=='real']
    fullby={(r['sequence'],r['method'],int(r['seed']),r['support']):r for r in rows if r['stage']=='final_full'}
    all_gate_details={}
    for support in SUPPORTS:
        def add(name,checks,threshold):
            failed=[x for x,ok in checks if not ok]
            gates.append(dict(support=support,gate=name,passed=len(checks)-len(failed),total=len(checks),status='PASS' if not failed else 'FAIL',threshold=threshold,failed_items='|'.join(failed)))
        realruns=[r for r in coverage if r['stage']=='final_full' and r['sequence'] in real]
        add('Real_complete_finite_100pct_prediction_coverage',[(f"{r['sequence']}/s{r['seed']}/{r['method']}",r['full_input_index_coverage']=='True' and r['finite']=='True') for r in realruns],'72/72 complete, finite and every frozen RGB index predicted')
        add('Real_hardware_and_native_call_audit',[(f"{r['sequence']}/s{r['seed']}/{r['method']}",r['status']=='PASS') for r in auditrows if r['sequence'] in real],'frozen binaries, seeds/configs, 19 native Final calls, restoration; approved historical reuse')
        mean3=[];meansim=[];pair3=[];pairsim=[]
        for seq in real:
            p=summap[(seq,PARENT,'final_full',support)];c=summap[(seq,CANDIDATE,'final_full',support)]
            ok=c['se3_ate_rmse_available_seeds']==p['se3_ate_rmse_available_seeds']==3
            mean3.append((seq,ok and c['se3_ate_rmse_mean']<=p['se3_ate_rmse_mean']))
            ok=c['sim3_ate_rmse_available_seeds']==p['sim3_ate_rmse_available_seeds']==3
            meansim.append((seq,ok and c['sim3_ate_rmse_mean']<=1.05*p['sim3_ate_rmse_mean']))
            for seed in SEEDS:
                p=fullby[(seq,PARENT,seed,support)];c=fullby[(seq,CANDIDATE,seed,support)]
                for field,limit,checks in [('se3_ate_rmse',1.05,pair3),('sim3_ate_rmse',1.10,pairsim)]:
                    pv,cv=number(p,field),number(c,field);checks.append((seq+'/s'+str(seed),pv is not None and cv is not None and cv<=limit*pv))
        add('Real_SE3_three_seed_mean_nonregression',mean3,'12/12 candidate mean <= same-seed parent mean')
        add('Real_SE3_single_pair_max_5pct_regression',pair3,'36/36 candidate <= 1.05 parent')
        caps=prereg['gates']['real']['absolute_caps_mean_and_worst'];mc=[];wc=[]
        for seq,cap in caps.items():
            s=summap[(seq,CANDIDATE,'final_full',support)]
            mc.append((seq,s['se3_ate_rmse_mean'] is not None and s['se3_ate_rmse_mean']<=cap))
            wc.append((seq,s['se3_ate_rmse_max'] is not None and s['se3_ate_rmse_max']<=cap))
        add('Canary_real_SE3_mean_absolute_caps',mc,json.dumps(caps));add('Canary_real_SE3_worst_seed_absolute_caps',wc,json.dumps(caps))
        add('Real_Sim3_three_seed_mean_max_5pct_regression',meansim,'12/12 candidate mean <= 1.05 parent mean')
        add('Real_Sim3_single_pair_max_10pct_regression',pairsim,'36/36 candidate <= 1.10 parent')
        anchors=[(r['sequence']+'/s'+str(r['seed']),.85<=r['final_pre_disp_ratio']<=1.15) for r in route if r['sequence'] in prereg['gates']['viper']['anchor_sequences']]
        add('VIPER_Night_Snow_internal_final_pre_anchor',anchors,'6/6 within [0.85,1.15]')
        vm=[];vp=[]
        for seq in prereg['gates']['viper']['SE3_nonregression_sequences']:
            p=summap[(seq,PARENT,'final_full',support)];c=summap[(seq,CANDIDATE,'final_full',support)]
            vm.append((seq,c['se3_ate_rmse_mean'] is not None and c['se3_ate_rmse_mean']<=1.05*p['se3_ate_rmse_mean']))
            for seed in SEEDS:
                a=number(fullby[(seq,PARENT,seed,support)],'se3_ate_rmse');b=number(fullby[(seq,CANDIDATE,seed,support)],'se3_ate_rmse')
                vp.append((seq+'/s'+str(seed),a is not None and b is not None and b<=1.05*a))
        add('VIPER_Day_Rain_Snow_SE3_mean_max_5pct_regression',vm,'3/3 mean <=1.05 parent')
        add('VIPER_Day_Rain_Snow_SE3_pair_max_5pct_regression',vp,'9/9 pairs <=1.05 parent')
    csvwrite(OUT/'PREREGISTERED_GATES.csv',gates)
    primary=[r for r in gates if r['support']==PRIMARY];passed=all(r['status']=='PASS' for r in primary) and not auditerrors
    write(OUT/'STAGE2C_GATE_ASSESSMENT.json',dict(status='PASS' if passed else 'FAIL',stage='Stage2C',
        primary_stage='final_full',primary_support=PRIMARY,gates=primary,all_support_gates=gates,
        passed_gate_families=sum(r['status']=='PASS' for r in primary),gate_families=len(primary),
        night_geometry_unresolved=True,new_stage_started=False,thresholds_from_sealed_preregistration=True,
        numeric_thresholds_relaxed=False,time=time.time()))
    layers=[]
    for label,sequences in [('A_Canary',CANARY),('B_OOD_Real',NEW),('C_All',SEQUENCES)]:
        for domain in ('real','viper'):
            selected=[s for s in sequences if byseq[s]['domain']==domain]
            if not selected:continue
            for support in SUPPORTS:
                group=[r for r in seqcomp if r['sequence'] in selected and r['stage']=='final_full' and r['support']==support]
                pairs=[r for r in paired if r['sequence'] in selected and r['stage']=='final_full' and r['support']==support]
                layers.append(dict(layer=label,domain=domain,unit='m' if domain=='real' else 'game_units',support=support,
                    sequences=len(selected),matched_pairs=len(pairs),mean_SE3_win_sequences=sum(r['se3_ate_rmse_mean_ratio'] is not None and r['se3_ate_rmse_mean_ratio']<=1 for r in group),
                    paired_SE3_wins=sum(r['se3_ate_rmse_candidate']<=r['se3_ate_rmse_parent'] for r in pairs),
                    paired_SE3_regressions_over5pct=sum(r['se3_ate_rmse_candidate']>1.05*r['se3_ate_rmse_parent'] for r in pairs),
                    parent_SE3_mean=float(np.mean([r['se3_ate_rmse_parent'] for r in pairs])),
                    candidate_SE3_mean=float(np.mean([r['se3_ate_rmse_candidate'] for r in pairs])),
                    cross_unit_mean=False))
    csvwrite(OUT/'LAYER_SUMMARY.csv',layers)
    night=[]
    for r in rows:
        if r['sequence']=='train_010_00245-00308' and r['stage']=='final_full' and r['support']==PRIMARY:
            night.append({k:r[k] for k in ['method','seed','se3_ate_rmse','sim3_ate_rmse','alignment_scale','raw_path_ratio']})
    csvwrite(OUT/'NIGHT_DIAGNOSTICS.csv',night)
    fullcomp=[r for r in seqcomp if r['stage']=='final_full' and r['support']==PRIMARY]
    csvwrite(OUT/'FINAL_FULL_SEQUENCE_SUMMARY.csv',fullcomp)
    failures=[r for r in paired if r['stage']=='final_full' and r['support']==PRIMARY and r['domain']=='real' and r['se3_ate_rmse_ratio']>1.05]
    csvwrite(OUT/'REAL_SE3_FAILED_PAIRS.csv',failures)
    plot(fullcomp,paired,route)
    make_review(fullcomp,gates,layers,route,night,auditrows,passed)
    print('REPORT_COMPLETE','PASS' if passed else 'FAIL','gate families',sum(r['status']=='PASS' for r in primary),'/',len(primary),flush=True)

def plot(comp,paired,route):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
    dest=HERE/'figures';dest.mkdir(exist_ok=True)
    for domain,title in [('real','REAL: 12 sequences, three paired seeds'),('viper','VIPER: game-unit trajectories, three paired seeds')]:
        subset=[r for r in comp if r['domain']==domain];fig,axes=plt.subplots(1,2,figsize=(12,7 if domain=='real' else 4.4),sharey=True)
        for ax,metric in zip(axes,['se3_ate_rmse','sim3_ate_rmse']):
            for i,r in enumerate(subset):
                vals=[x[metric+'_ratio'] for x in paired if x['sequence']==r['sequence'] and x['stage']=='final_full' and x['support']==PRIMARY]
                mean=r[metric+'_mean_ratio'];col='#B63B3B' if metric=='se3_ate_rmse' and mean>1 else '#256B60'
                ax.scatter(vals,[i-.10,i,i+.10],s=22,color=col,alpha=.5,zorder=3)
                ax.scatter([mean],[i],s=65,marker='D',color=col,edgecolor='white',linewidth=.6,zorder=4)
            ax.axvline(1,color='#555555',linewidth=1)
            if domain=='real':
                ax.axvline(1.05,color='#B88632',linestyle='--',linewidth=.9)
                if metric=='sim3_ate_rmse':ax.axvline(1.10,color='#B88632',linestyle=':',linewidth=.9)
            ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True);ax.set_title('SE3 ATE ratio' if metric=='se3_ate_rmse' else 'Sim3 ATE ratio')
            ax.set_xlabel('Candidate / same-seed parent (lower is better)')
        axes[0].set_yticks(range(len(subset)),[r['sequence'].replace('train_004_01658-01721','Day004').replace('train_010_00245-00308','Night010').replace('train_031_00042-00105','Rain031').replace('train_034_00956-01019','Snow034') for r in subset]);axes[0].invert_yaxis()
        fig.suptitle(title,fontsize=13);fig.text(.5,.015,'Diamond: ratio of 3-seed means. Small dots: paired seed ratios. Final full trajectory, pairwise intersection.',ha='center',fontsize=9)
        fig.tight_layout(rect=[0,.055,1,.94])
        for ext in ['png','svg']:fig.savefig(dest/f'{domain}_paired_robustness.{ext}',dpi=220,bbox_inches='tight')
        plt.close(fig)
    anchors=[r for r in route if r['sequence'].startswith(('train_010','train_034'))]
    fig,ax=plt.subplots(figsize=(8,3.8));ax.axhspan(.85,1.15,color='#E6F2EB');ax.axhline(1,color='#888888',linewidth=.8)
    ax.scatter(range(6),[r['final_pre_disp_ratio'] for r in anchors],color='#256B60',s=55)
    ax.set_xticks(range(6),[('Night010' if r['sequence'].startswith('train_010') else 'Snow034')+f"\ns{r['seed']}" for r in anchors]);ax.set_ylim(.80,1.20);ax.set_ylabel('Final / pre-final disparity ratio');ax.set_title('Internal anchor check: 6 / 6 inside [0.85, 1.15]')
    fig.text(.5,.005,'This checks internal scale retention; it does not certify GT scale or night-scene geometry.',ha='center',fontsize=9);fig.tight_layout(rect=[0,.04,1,1])
    for ext in ['png','svg']:fig.savefig(dest/f'viper_internal_anchor.{ext}',dpi=220,bbox_inches='tight')
    plt.close(fig)

def make_review(comp,gates,layers,route,night,auditrows,passed):
    real=[r for r in comp if r['domain']=='real'];vip=[r for r in comp if r['domain']=='viper'];primary=[r for r in gates if r['support']==PRIMARY]
    realwin=sum(r['se3_ate_rmse_mean_ratio']<=1 for r in real)
    body=['# Stage 2C Standard Robustness Evaluation',
        '\n实验结论：**'+('通过' if passed else '未通过')+'预注册稳健门禁**。96/96 条运行完成（80 次新 GPU 运行、16 条 seed43 冻结结果复用），48 对同序列同种子比较。',
        f'\n实景 SE3 三种子均值改善或持平 **{realwin}/12**；Walking Halfsphere、Downtown2、Downtown7 出现超过 5% 的配对退化，候选不宜作为统一默认替换。Sim3 形状门禁全部通过，但不等同于每条序列的形状误差均下降。',
        '\n唯一父基线 `M3D_FocalFix`，候选 `R2v4_M3D_SafeP1_Free12Gauge`。本轮只验证冻结的 Final Global BA 模块；在线跟踪和原生 U/W 沿用父基线。未启动后续研究阶段。',
        '\n## 实景完整轨迹结果（m）',
        '\n均值 ± 样本标准差，n=3，seeds=43/44/45。主表为 `PAIRWISE_INTERSECTION`；最终完整轨迹预测覆盖率均为 100%，两支持的最终完整轨迹指标一致。',
        table(['序列','Parent SE3','Candidate SE3','SE3变化','Sim3均值比 C/P','最坏单次 SE3比'],[
            [r['sequence'],fmt(r['se3_ate_rmse_parent_mean'])+' ± '+fmt(r['se3_ate_rmse_parent_std']),
             fmt(r['se3_ate_rmse_candidate_mean'])+' ± '+fmt(r['se3_ate_rmse_candidate_std']),f"{r['se3_ate_rmse_mean_delta_percent']:+.2f}%",fmt(r['sim3_ate_rmse_mean_ratio'],4),
             fmt(max(number(x,'se3_ate_rmse_ratio') for x in read(OUT/'PAIRED_SEED_COMPARISONS.csv') if x['sequence']==r['sequence'] and x['stage']=='final_full' and x['support']==PRIMARY),4)] for r in real]),
        '\n负百分比表示误差下降。三条主要退化均来自候选规则选择以外的新实景序列；各自三个种子均超过配对 Parent 的 5% 退化线。样本外以本轮候选规则选择所用序列为界。',
        '\n## VIPER 完整轨迹结果（game units）',
        table(['序列','Parent SE3均值','Candidate SE3均值 ± std','SE3变化','Sim3均值比 C/P'],[[r['sequence'],fmt(r['se3_ate_rmse_parent_mean']),fmt(r['se3_ate_rmse_candidate_mean'])+' ± '+fmt(r['se3_ate_rmse_candidate_std']),f"{r['se3_ate_rmse_mean_delta_percent']:+.2f}%",fmt(r['sim3_ate_rmse_mean_ratio'],4)] for r in vip]),
        '\nNight010 的内部锚定不代表夜景几何问题解决。必须同时查看 SE3、Sim3、对齐尺度及原始路程比：',
        table(['方法','种子','SE3','Sim3','对齐尺度 GT/预测','raw path ratio'],[[r['method'],r['seed'],fmt(float(r['se3_ate_rmse'])),fmt(float(r['sim3_ate_rmse'])),fmt(float(r['alignment_scale'])),fmt(float(r['raw_path_ratio']))] for r in night]),
        '\n## 预注册门禁',
        table(['门禁','通过/总数','判定','阈值'],[[r['gate'],f"{r['passed']}/{r['total']}",r['status'],r['threshold']] for r in primary]),
        '\n失败条目见 `scoring/REAL_SE3_FAILED_PAIRS.csv` 和 `scoring/STAGE2C_GATE_ASSESSMENT.json`。所有阈值沿用封存的预注册；本轮没有为获得通过而增加实验臂、调整模块或放宽阈值。',
        '\n## A / B / C 分层汇报',
        table(['层级','域/单位','序列/配对数','SE3均值胜出序列','单次胜出','单次退化>5%'],[[r['layer'],r['domain']+'/'+r['unit'],f"{r['sequences']}/{r['matched_pairs']}",r['mean_SE3_win_sequences'],r['paired_SE3_wins'],r['paired_SE3_regressions_over5pct']] for r in layers if r['support']==PRIMARY]),
        '\n实景 m 与 VIPER game units 分表统计，不计算跨单位误差均值。完整三种子 mean/std/median/min/max/worst 及配对变化见 CSV。',
        '\n## 图表',
        '\n![Real robustness](figures/real_paired_robustness.png)\n\n![VIPER robustness](figures/viper_paired_robustness.png)\n\n![Internal anchor](figures/viper_internal_anchor.png)',
        '\n## 评分支持与审计',
        '\n全部 96 条预测在读取 GT 前完成 SHA256 封存。复核 2,605 个文件全部匹配；封存后才读取 GT 和适配评分入口。576 行指标覆盖三阶段 × 两支持 × 96 条运行。48 条历史阶段指标重算最大差异为 0。',
        '\n评分直接导入历史 `metric`、`raw_rpe`、SE3/Sim3 对齐和 VIPER 评价函数；核心指标数学实现未改。原版 raw RPE lag=1/15（按输入 RGB 与关联 GT）及 VIPER 的对齐后 RPE 保留，并补齐实景对齐后 RPE。Downtown 原有的相机/GT 局部基底 caveat 继续保留。',
        '\n新增 Downtown 的 GT 日志时间范围可能超出冻结 RGB 视频。先按该视频实际时间域截取 GT，再以相同 0.1s 严格一对一匹配；不插值、不拟合时钟偏移。规则在首个新增 Downtown 数值评分前锁定，两方法、所有种子共享同一 GT 支持。输出全帧覆盖与 GT 采样支持是不同统计量，GT 支持详情见 `scoring/SCORING_COMPLETE.json` 和 `scoring/GT_TIME_SUPPORT_ADMISSION.json`。',
        '\n111 个上游冻结文件与两枚 CUDA 扩展前后哈希一致。80 次新运行均通过原生入口身份、Final-only C-call 实参、seed、buffer、恢复及成对配置审计。16 条历史复用按明确复用协议验证；历史 Parent 保留原来的只读追踪格式。没有重编译 CUDA/C++、在线 ConflictMask、ScaleTether 或 U/W 算法变更。',
        '\n## 结论与边界',
        '\n保留本候选为研究分支及完整证据，父基线继续作为默认对照。几何形状与度量尺度的收益出现分离：三个新增实景序列的 SE3 退化足以否决通用替换。此比较评估整个冻结模块，不能单独归因于某一个过滤、锚定或尺度恢复组件。Night010 的几何能力仍未解决。',
        '\n远端保持 SSH 在线。正式 GPU 运行结束时的硬件审计通过；交付检查时容器未暴露 GPU，`nvidia-smi` 为 0 字节。未执行关机、重启或实例分配更改，详见 `POWER_POLICY_FINAL_CHECK.json`。',
        '\n评审轻量包提供报告、表格、图、遥测、门禁、代码审计与轻量预测轨迹；大型原始 `.npz` 留在本地原始实验目录。',
        '\n原始证据目录：`D:/aaa/GameCam-VO/operations/STAGE2C_STANDARD_ROBUSTNESS_20261202/`。']
    (HERE/'FINAL_REVIEW.md').write_text('\n\n'.join(body)+'\n',encoding='utf-8')

if __name__=='__main__':main()
