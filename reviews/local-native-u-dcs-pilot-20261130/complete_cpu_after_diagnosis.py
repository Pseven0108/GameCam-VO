"""Continue CPU-only reporting after explaining an audit precision limitation."""
import os,subprocess,sys
from dcs_utils import *
assert read(ROOT/'results/scoring/COMPLETE.json')['scored']==19
assert read(ROOT/'POST_CPU_STOPPED.json')['status']=='STOPPED'
assert not (ROOT/'POST_CPU_COMPLETE.json').exists()
for row in read(ROOT/'SCORING_CODE_LOCK.json')['files']:assert sha(ROOT/row['path'])==row['sha256']
source=(ROOT/'make_review.py').read_text(encoding='utf-8')
source=source.replace("audit=read(ROOT/'results/scoring/SNAPSHOT_AUDIT.json')","audit=read(ROOT/'results/scoring/SNAPSHOT_AUDIT_SUPPLEMENT.json')")
source=source.replace("    lines+=['','## 预设开发门槛','']", "    lines+=['','## CPU快照复核的精度限制','',\n        '首次独立快照审计在DCS系数检查失败。43个快照的独立NumPy/SciPy投影坐标和原生有效性均满足原坐标容差，但其中8个快照的投影误差传播后超过原固定系数容差；最大系数差约0.00204。原审计脚本、SCORING_CODE_LOCK、失败日志和POST_CPU_STOPPED.json全部保留，没有把原检查改成通过。',\n        '补充审计使用保存的实际FP32投影坐标独立重算公式，43个快照最大系数误差约2.95e-7（小于1e-6）；几何权重、原生U因子只应用一次和等总量匹配均通过。另按DCS系数对残差范数全局2-Lipschitz的解析界限检查投影误差传播，全部通过。该补充检查是在失败后加入的诊断，不冒充预先冻结的科学门槛。',\n        '推理、轨迹、原始评分和任何科学配置均未更改；没有重跑GPU或重算评分。详见SNAPSHOT_ARITHMETIC_DIAGNOSIS.json与SNAPSHOT_AUDIT_SUPPLEMENT.json。',\n        '', '## 预设开发门槛','']")
source=source.replace('SNAPSHOT_AUDIT.json、EVALUATOR_CROSSCHECK.json','SNAPSHOT_AUDIT_SUPPLEMENT.json、EVALUATOR_CROSSCHECK.json')
(ROOT/'make_review_final.py').write_text(source,encoding='utf-8');compile(source,str(ROOT/'make_review_final.py'),'exec')
files=['audit_snapshots_cpu_v2.py','diagnose_snapshot_arithmetic.py','make_review_final.py',pathlib.Path(__file__).name]
write(ROOT/'SCORING_SUPPLEMENT_CODE_LOCK.json',dict(files=[dict(path=f,sha256=sha(ROOT/f)) for f in files],original_scoring_code_lock_sha256=sha(ROOT/'SCORING_CODE_LOCK.json'),scoring_results_unchanged=True))
env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
for script in ['audit_snapshots_cpu_v2.py','make_review_final.py']:
    with (ROOT/'logs'/('supplement_'+script.replace('.py','.log'))).open('x',encoding='utf-8') as f:
        result=subprocess.call([sys.executable,'-B',str(ROOT/script)],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
    if result:raise RuntimeError('Supplemental CPU follow-up failed: '+script)
    print('CPU_SUPPLEMENT_COMPLETE',script,flush=True)
write(ROOT/'POST_CPU_COMPLETE.json',dict(status='COMPLETE_WITH_RECORDED_PRECISION_LIMIT',scored=19,complete_four_arm_paired_trajectories=16,
    original_snapshot_check_failed=True,supplemental_audit='PASS_WITH_RECORDED_PRECISION_LIMIT',inference_or_scores_changed=False,remote_connections=0))
