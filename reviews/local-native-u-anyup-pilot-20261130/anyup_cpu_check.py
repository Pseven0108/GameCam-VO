"""Strict checkpoint import and feature-preservation check, CPU only."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import sys
import torch
from anyup_utils import *
sys.path.insert(0,str(ROOT/'upstream/anyup'))
from anyup.model import AnyUp
verify_lock()
torch.set_num_threads(4)
torch.manual_seed(0)
model=AnyUp().eval()
result=model.load_state_dict(torch.load(ROOT/'weights/anyup_paper.pth',map_location='cpu',weights_only=True),strict=True)
image=torch.linspace(-1,1,3*36*64).reshape(1,3,36,64)
feature=torch.arange(7,dtype=torch.float32)[None,:,None,None].expand(1,7,5,9).contiguous()
with torch.inference_mode():
    full=model(image,feature,q_chunk_size=1024)
    chunk=model(image,feature,q_chunk_size=127)
assert full.shape==(1,7,36,64) and torch.isfinite(full).all()
error=float((full-feature[:,:,0:1,0:1]).abs().max())
chunk_error=float((full-chunk).abs().max())
assert error<1e-5 and chunk_error<1e-5
assert not torch.cuda.is_initialized()
write(ROOT/'results/ANYUP_CPU_IMPORT.json',dict(status='PASS',strict_load=str(result),parameters=sum(p.numel() for p in model.parameters()),
      constant_feature_max_abs_error=error,chunking_max_abs_error=chunk_error,CUDA_initialized=False,GT_deserialized=False))
print('ANYUP_CPU_IMPORT_PASS',error,chunk_error,flush=True)
