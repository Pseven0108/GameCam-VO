"""GT-free waiting; then one offline scoring/audit pass after queue closure."""
import os,subprocess,sys,time,traceback
from dcs_utils import *
def main():
    while not any((ROOT/f).exists() for f in ['SCHEDULE_COMPLETE.json','SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json']):time.sleep(10)
    assert not (ROOT/'POST_CPU_START.json').exists()
    successful=[r for r in read(ROOT/'RUN_OUTCOMES.json') if r['exit_code']==0] if (ROOT/'RUN_OUTCOMES.json').exists() else []
    if not successful:
        write(ROOT/'POST_CPU_STOPPED.json',dict(status='NO_COMPLETE_TRAJECTORIES',GT_deserialized=False));return
    files=['analyze_cpu.py','audit_snapshots_cpu.py','candidate/src/evaluation.py','make_review.py']
    write(ROOT/'SCORING_CODE_LOCK.json',dict(files=[dict(path=f,sha256=sha(ROOT/f)) for f in files],GT_not_yet_deserialized=True))
    write(ROOT/'POST_CPU_START.json',dict(status='STARTED_AFTER_QUEUE_CLOSURE',successful=len(successful),remote_connections=0))
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1',TEMP=str(ROOT/'toolchain/tmp'),TMP=str(ROOT/'toolchain/tmp'))
    for script in ['analyze_cpu.py','audit_snapshots_cpu.py','make_review.py']:
        print('CPU_START',script,flush=True)
        with (ROOT/'logs'/('post_'+script.replace('.py','.log'))).open('x',encoding='utf-8') as f:
            code=subprocess.call([sys.executable,'-B',str(ROOT/script)],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
        if code:raise RuntimeError('CPU follow-up failed: '+script)
        print('CPU_COMPLETE',script,flush=True)
    write(ROOT/'POST_CPU_COMPLETE.json',dict(status='COMPLETE',scored=len(successful),remote_connections=0))
if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'POST_CPU_STOPPED.json',dict(status='STOPPED',traceback=traceback.format_exc()));raise
