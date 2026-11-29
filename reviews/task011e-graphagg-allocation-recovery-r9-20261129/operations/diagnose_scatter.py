"""Bounded GPU operator diagnosis; never loads a model or changes sealed R8."""
from pathlib import Path
import json
import sys
import time

BASE = Path(__file__).resolve().parent
R8 = BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R8_20261129'
sys.path.insert(0, str(BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import PYTHON, atomic, remote

CODE = r'''
import contextlib,hashlib,inspect,json,math,subprocess,sys,time
from unittest.mock import patch
fixture=json.loads(sys.stdin.buffer.read())
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader,nounits'],text=True).strip()
assert '3090' in gpu and int(gpu.rsplit(',',1)[1].strip())>=23000,gpu
assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU busy'
import torch,torch_scatter
from torch_scatter import scatter_mean
from torch_scatter.utils import broadcast
torch.manual_seed(729)
torch.cuda.reset_peak_memory_stats()
records=[]
original_zeros=torch.zeros
def bounded_zeros(*args,**kwargs):
 size=args[0] if args else kwargs['size']
 if isinstance(size,int):size=(size,)
 byte_count=math.prod(size)*torch.empty((),dtype=kwargs.get('dtype',torch.float32)).element_size()
 if byte_count>256*1024**2:raise RuntimeError('DIAGNOSTIC_SIZE_GUARD: '+str(tuple(size))+' bytes='+str(byte_count))
 return original_zeros(*args,**kwargs)
for case in fixture:
 shape=case['source_shape'];values=case['index_values'];groups=max(values)+1
 ix=torch.tensor(values,device='cuda:0',dtype=torch.long)
 # Dyadic small values give exact half sums at this graph degree. Feature
 # values are synthetic; the recorded shape and compact inverse map are real.
 src=((torch.arange(math.prod(shape),device='cuda:0',dtype=torch.int32)%7)-3).to(torch.float16).reshape(shape)/64
 digest=hashlib.sha256(ix.cpu().numpy().tobytes()).hexdigest()
 assert digest==case['index_sha256']
 expanded=broadcast(ix,src,1)
 reductions=[];pairs=[]
 for repeat in range(12):
  reductions.append(dict(repeat=repeat,compact_max=int(ix.max()),expanded_max=int(expanded.max()),
                         compact_cpu_max=max(ix.cpu().tolist()),expanded_stride=list(expanded.stride())))
  out_default=None;error=None
  with patch.object(torch,'zeros',bounded_zeros):
   try:out_default=scatter_mean(src,ix,dim=1)
   except RuntimeError as exc:error=str(exc)
  out_explicit=scatter_mean(src,ix,dim=1,dim_size=groups)
  torch.cuda.synchronize()
  expected_shape=list(shape);expected_shape[1]=groups
  assert list(out_explicit.shape)==expected_shape
  assert torch.isfinite(out_explicit).all()
  if out_default is not None:
   max_error=float((out_default-out_explicit).abs().max())
   equal=torch.equal(out_default,out_explicit)
   assert equal,('explicit dim_size changes exact-sum result',max_error)
  else:max_error=None;equal=None
  pairs.append(dict(repeat=repeat,default_error=error,bitwise_equal=equal,max_abs_error=max_error))
  del out_default,out_explicit
 # Independent CPU float32 mean, then half rounding.
 cpu=src.cpu().float();reference=torch.zeros((1,groups,*shape[2:]),dtype=torch.float32)
 reference.index_add_(1,ix.cpu(),cpu)
 counts=torch.bincount(ix.cpu(),minlength=groups).reshape(1,groups,1,1,1)
 reference=(reference/counts).half()
 explicit=scatter_mean(src,ix,dim=1,dim_size=groups).cpu()
 assert torch.equal(explicit,reference),'Explicit shape fails CPU mathematical reference'
 records.append(dict(call_id=case['call_id'],source_shape=shape,index_sha256=digest,groups=groups,
                     source_is_synthetic=True,recorded_index_is_real=True,reductions=reductions,pairs=pairs,
                     cpu_float32_reference_bitwise_equal=True))
 del src,expanded,ix,cpu,reference,explicit
 torch.cuda.empty_cache()
result=dict(status='PASS',gpu=gpu,torch=torch.__version__,cuda=torch.version.cuda,
 scatter_version=torch_scatter.__version__,peak_bytes=torch.cuda.max_memory_allocated(),
 cases=records,original_default_unsafe_allocations=sum(p['default_error'] is not None for c in records for p in c['pairs']),
 all_default_explicit_completed_pairs_equal=all(p['bitwise_equal'] is not False for c in records for p in c['pairs']),
 scatter_source_sha256=hashlib.sha256(inspect.getsource(scatter_mean).encode()).hexdigest(),
 no_model_loaded=True,no_BA_called=True,when_unix=time.time())
print(json.dumps(result))
'''

def main():
    evidence=json.loads((R8/'reports/R8_GRAPHAGG_FAILURE.json').read_text(encoding='utf-8'))
    fixture=[event for event in evidence['last_diagnostics'] if event['event']=='scatter_mean_preflight']
    assert any(event['call_id']==60 for event in fixture)
    atomic(BASE/'reports/DIAGNOSTIC_FIXTURE.json',fixture)
    (BASE/'reports/DIAGNOSTIC_REMOTE_CODE.py').write_text(CODE,encoding='utf-8')
    result=json.loads(remote(CODE,json.dumps(fixture).encode(),timeout=240,python=PYTHON).decode())
    atomic(BASE/'reports/GPU_SCATTER_DIAGNOSTIC.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
