"""CPU watcher: wait for sealed runs and cached priors; never launch a model."""
import json,os,subprocess,sys,time,traceback
import numpy as np
from input_adapter import HERE,NATIVE,native_video

def required(seq,attempt):
 paths=[native_video(seq),*sorted((attempt/'observer/states').glob('*.npz')),attempt/'observer/frontend_state.npz',next((attempt/'outputs').glob('*/video.npz'))]
 stamps=set()
 for p in paths:
  with np.load(p,allow_pickle=False) as z:stamps.update(z['timestamps'].astype(int).tolist())
 return stamps

def main():
 done=[];env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1',MPLBACKEND='Agg')
 try:
  while len(done)<4:
   for seq in NATIVE:
    if seq in done:continue
    attempt=HERE/'received'/f'e1_{seq}_b560_s43_a01'
    if not (attempt/'LOCAL_RECEIPT.json').exists():continue
    missing=[t for t in required(seq,attempt) if not (HERE/'unidepth'/seq/f'{t:05d}.npz').exists()]
    if missing:continue
    for script,args in (('part2_scale.py',['--sequence',seq]),('score_part2.py',['--sequence',seq])):
     p=subprocess.run([sys.executable,'-u',str(HERE/script),*args],cwd=HERE,env=env,capture_output=True,text=True)
     log=HERE/'part2_scores'/(seq+'_'+script+'.log');log.parent.mkdir(exist_ok=True);log.write_text(p.stdout+p.stderr,encoding='utf-8')
     if p.returncode:raise RuntimeError(script+' failed: '+p.stderr[-2000:])
     print(p.stdout,flush=True)
    done.append(seq)
    (HERE/'SCALE_DIAGNOSTICS_PROGRESS.json').write_text(json.dumps(dict(completed=done,time_unix=time.time()),indent=2))
   if (HERE/'E1_SERIAL_BLOCKER.json').exists():raise RuntimeError('E1 serial run blocked; no additional work')
   if len(done)<4:time.sleep(20)
  (HERE/'SCALE_DIAGNOSTICS_COMPLETE.json').write_text(json.dumps(dict(status='ALL_FOUR_SCALE_DIAGNOSTICS_SEALED_AND_SCORED',completed=done,GT_fit=False,BA_feedback=False,time_unix=time.time()),indent=2))
 except BaseException as e:
  (HERE/'SCALE_DIAGNOSTICS_BLOCKER.json').write_text(json.dumps(dict(error=str(e),traceback=traceback.format_exc(),completed=done),indent=2));raise

if __name__=='__main__':main()
