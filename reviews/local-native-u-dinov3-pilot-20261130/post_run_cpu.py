"""One bounded CPU follow-up after the queue closes; never launches GPU."""
import os
import subprocess
import sys
import time
import traceback
from dinov3_utils import ROOT,read,write

def main():
    started=time.monotonic()
    while not (ROOT/'SCHEDULE_COMPLETE.json').exists():
        if any((ROOT/n).exists() for n in ['SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json']):
            write(ROOT/'POST_CPU_STOPPED.json',dict(status='GPU_QUEUE_STOPPED_REVIEW_REQUIRED',remote_connections=0));return
        if time.monotonic()-started>14400:raise RuntimeError('CPU follow-up wait expired; no GPU action taken')
        time.sleep(10)
    assert read(ROOT/'SCHEDULE_COMPLETE.json')['completed']==36
    assert not (ROOT/'POST_CPU_START.json').exists()
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1',
        TEMP=str(ROOT/'toolchain/tmp'),TMP=str(ROOT/'toolchain/tmp'),MPLCONFIGDIR=str(ROOT/'toolchain/cache/matplotlib'))
    write(ROOT/'POST_CPU_START.json',dict(status='STARTED_AFTER_ALL36',GPU_complete=True,remote_connections=0))
    for script in ['analyze_cpu.py','audit_features_cpu.py','make_review.py']:
        print('CPU_START',script,flush=True)
        with (ROOT/'logs'/('post_'+script.replace('.py','.log'))).open('x',encoding='utf-8') as f:
            code=subprocess.call([sys.executable,'-B',str(ROOT/script)],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
        if code:raise RuntimeError('CPU follow-up failed; preserved log for '+script)
        print('CPU_COMPLETE',script,flush=True)
    write(ROOT/'POST_CPU_COMPLETE.json',dict(status='COMPLETE',scored=36,remote_connections=0))
    print('REVIEW_READY',flush=True)

if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'POST_CPU_STOPPED.json',dict(status='STOPPED',traceback=traceback.format_exc()))
        raise
