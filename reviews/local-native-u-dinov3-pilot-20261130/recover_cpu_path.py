"""Supply the frozen scorer's sibling import path, leaving locked code intact."""
import os
import subprocess
import sys
from dinov3_utils import *
assert read(ROOT/'SCHEDULE_COMPLETE.json')['completed']==36
assert not (ROOT/'results/scoring').exists(),'No partial scoring outputs may be overwritten'
verify_lock(execution=True)
write(ROOT/'CPU_PATH_RECOVERY.json',dict(status='STARTED',reason='Frozen offline_eval imports sibling fullseq_common; add its parent to PYTHONPATH',
    first_failure_before_GT=True,locked_scoring_code_changed=False,GPU_reruns=0,remote_connections=0))
env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1',
    PYTHONPATH=str(path('D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics')),
    TEMP=str(ROOT/'toolchain/tmp'),TMP=str(ROOT/'toolchain/tmp'),MPLCONFIGDIR=str(ROOT/'toolchain/cache/matplotlib'))
for script in ['analyze_cpu.py','audit_features_cpu.py','make_review.py']:
    print('CPU_RECOVERY_START',script,flush=True)
    with (ROOT/'logs'/('recovered_'+script.replace('.py','.log'))).open('x',encoding='utf-8') as handle:
        code=subprocess.call([sys.executable,'-B',str(ROOT/script)],cwd=ROOT,env=env,stdout=handle,stderr=subprocess.STDOUT)
    if code:raise RuntimeError('CPU follow-up failed; preserve recovered log for '+script)
    print('CPU_RECOVERY_COMPLETE',script,flush=True)
verify_lock(execution=True)
write(ROOT/'POST_CPU_COMPLETE.json',dict(status='COMPLETE',scored=36,path_recovery=True,locked_code_unchanged=True,remote_connections=0))
