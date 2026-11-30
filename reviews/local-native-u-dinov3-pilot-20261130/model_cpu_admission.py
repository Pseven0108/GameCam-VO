"""Strict model import/identity admission on CPU, without image inference."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import torch
from dinov3_utils import *
from model_local import load_model
verify_lock()
torch.set_num_threads(4)
model,strict=load_model()
assert not torch.cuda.is_initialized()
write(ROOT/'results/DINOV3_CPU_IMPORT.json',dict(status='PASS',strict=strict,
    parameters=sum(p.numel() for p in model.parameters()),embed_dim=model.embed_dim,storage_tokens=model.n_storage_tokens,
    parameter_dtypes=sorted({str(p.dtype) for p in model.parameters()}),torch=torch.__version__,CUDA_initialized=False,GT_deserialized=False))
print('DINOV3_CPU_STRICT_LOAD_PASS',sum(p.numel() for p in model.parameters()),flush=True)
