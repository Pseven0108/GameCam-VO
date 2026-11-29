"""Bounded post-run CPU pipeline; waits for all24, never launches GPU jobs."""
import os
import subprocess
import sys
import time
import traceback
from anyup_utils import ROOT,read,write


def main():
    started=time.monotonic()
    while not (ROOT/'SCHEDULE_COMPLETE.json').exists():
        if any((ROOT/n).exists() for n in ['SCHEDULE_STOPPED.json','RESUME_STOPPED.json']):
            raise RuntimeError('GPU schedule stopped; do not open GT or score an incomplete schedule')
        if time.monotonic()-started>7200:
            raise RuntimeError('Bounded CPU follow-up wait expired; no GPU action taken')
        time.sleep(10)
    assert read(ROOT/'SCHEDULE_COMPLETE.json')['completed']==24
    assert not (ROOT/'POST_CPU_START.json').exists()
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1',
             TEMP=str(ROOT/'toolchain/tmp'),TMP=str(ROOT/'toolchain/tmp'),MPLCONFIGDIR=str(ROOT/'toolchain/cache/matplotlib'))
    write(ROOT/'POST_CPU_START.json',dict(status='STARTED_AFTER_ALL24',GPU_complete=True,remote_connections=0))
    for script in ['analyze_cpu.py','audit_features_cpu.py','make_review.py']:
        print('CPU_START',script,flush=True)
        with (ROOT/'logs'/('post_'+script.replace('.py','.log'))).open('x',encoding='utf-8') as handle:
            result=subprocess.call([sys.executable,'-B',str(ROOT/script)],cwd=ROOT,env=env,stdout=handle,stderr=subprocess.STDOUT)
        if result:raise RuntimeError('CPU follow-up failed; preserve logs for '+script)
        print('CPU_COMPLETE',script,flush=True)
    write(ROOT/'POST_CPU_COMPLETE.json',dict(status='COMPLETE',scored=24,remote_connections=0))
    print('REVIEW_READY',flush=True)


if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'POST_CPU_STOPPED.json',dict(status='STOPPED',traceback=traceback.format_exc()))
        raise
