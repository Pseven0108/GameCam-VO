"""Bounded model-free native PyTorch memory probe; no kernels are rebuilt."""
import json
from pathlib import Path
from diagnose_snapshot_mismatch import BASE, remote, atomic, PYTHON

CODE=r'''
import json,subprocess,time,hashlib,os
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,memory.free,temperature.gpu','--format=csv,noheader'],text=True).strip()
processes=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
if '3090' not in gpu or processes:raise RuntimeError('Require idle authorized RTX3090')
import torch
start=time.time();results=[]
patterns=(0,1431655765,-1431655766,-1)
for round_id in range(3):
    for pattern in patterns:
        value=torch.full((64*1024**2,),pattern,dtype=torch.int32,device='cuda:0')
        guard=torch.zeros((500,45,80),dtype=torch.float32,device='cuda:0')
        torch.cuda.synchronize()
        for read_id in range(2):
            host=value.cpu();other=guard.cpu()
            mismatch=host!=pattern;g=other.view(torch.int32)!=0
            n=int(mismatch.sum());gn=int(g.sum())
            row=dict(round=round_id,pattern=pattern,read=read_id,mismatch_elements=n,guard_mismatch_elements=gn)
            if n:
                idx=torch.nonzero(mismatch,as_tuple=False).flatten()[:16]
                row['samples']=[dict(index=int(i),expected=pattern,actual=int(host[i])) for i in idx]
            if gn:
                flat=other.flatten().view(torch.int32);idx=torch.nonzero(g.flatten(),as_tuple=False).flatten()[:16]
                row['guard_samples']=[dict(index=int(i),actual_bits=int(flat[i])) for i in idx]
            results.append(row)
            if n or gn:break
        del value,guard,host,other,mismatch,g
        if results[-1]['mismatch_elements'] or results[-1]['guard_mismatch_elements']:break
    if results[-1]['mismatch_elements'] or results[-1]['guard_mismatch_elements']:break
result=dict(status='PASS' if not any(r['mismatch_elements'] or r['guard_mismatch_elements'] for r in results) else 'FAIL',
    GPU=gpu,torch_version=torch.__version__,allocated_pattern_bytes=256*1024**2,guard_bytes=7200000,
    model_loaded=False,baseline_or_extension_changed=False,seconds=time.time()-start,checks=results)
print(json.dumps(result))
'''

if __name__=='__main__':
    out=BASE/'evidence/MODEL_FREE_GPU_MEMORY_PROBE.json'
    if out.exists():raise FileExistsError(out)
    result=json.loads(remote(CODE,timeout=300,python=PYTHON))
    atomic(out,result)
    print(json.dumps(result,indent=2))
