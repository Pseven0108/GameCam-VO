"""Wait for protocol queue closure, then score and report on CPU only."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['OMP_NUM_THREADS']='4';os.environ['PYTHONDONTWRITEBYTECODE']='1'
import sys,time,traceback
from sentry_utils import *
def main():
    while not (ROOT/'SCHEDULE_COMPLETE.json').exists() and not (ROOT/'SCHEDULE_STOPPED.json').exists():
        if (ROOT/'EXPERIMENT_STOPPED.json').exists():raise RuntimeError('Engineering error; automatic scoring suppressed')
        time.sleep(10)
    if (ROOT/'SCHEDULE_STOPPED.json').exists():
        stopped=read(ROOT/'SCHEDULE_STOPPED.json')
        if stopped['status']!='STOP_INSUFFICIENT_INTERVENTION':
            print('NO_TRAJECTORIES_TO_SCORE',flush=True);return
    # The sealed reference imports fullseq_common from its own directory.
    # Explicitly supply that dependency path; no frozen scorer is patched.
    metric=path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')
    sys.path.insert(0,str(metric))
    files=[ROOT/'post_run_cpu.py',ROOT/'analyze_cpu.py',ROOT/'candidate/src/evaluation.py',metric/'offline_eval.py',metric/'fullseq_common.py']
    write(ROOT/'SCORING_CODE_LOCK.json',dict(files=[dict(path=str(f),sha256=sha(f)) for f in files],execution_code_changed=False))
    import audit_evidence_cpu
    audit_evidence_cpu.main()
    import analyze_cpu
    analyze_cpu.main()
    import make_review
    make_review.main()
    write(ROOT/'REVIEW_READY.json',dict(status='READY_FOR_REVIEW',GT_scored_after_queue_closed=True,remote_connections=0))
    print('CPU_REVIEW_READY',flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'POSTPROCESS_STOPPED.json',dict(traceback=traceback.format_exc(),scientific_runs_not_retried=True));raise
