"""Small CUDA formula parity only; no model or BA simulation claims."""
import sys
import numpy as np
import torch
from pilot_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from motion_control import matched_uniform,native_u_weight,sample_pi3
rows=[]
torch.manual_seed(43)
for seed in [43,44,45]:
    torch.manual_seed(seed)
    mass=torch.rand(7,2,5,9);gate=torch.rand(7,5,9)*.5+.5;ii=torch.tensor([0,0,1,1,1,3,4])
    u,cpu=matched_uniform(mass,gate,ii);g,gpu=matched_uniform(mass.cuda(),gate.cuda(),ii.cuda())
    diff=float((u-g.cpu()).abs().max());assert diff<1e-6
    rows.append(dict(seed=seed,kind='same_state_matching',max_error=diff,sources=len(gpu)))
    x=torch.linspace(0,2,1000);diff=float((native_u_weight(x,True)-native_u_weight(x.cuda(),True).cpu()).abs().max());assert diff<1e-6
    rows.append(dict(seed=seed,kind='source_UBA_formula',max_error=diff))
    maps=torch.rand(3,7,11);coords=torch.rand(3,5,9,2)*4
    cpu=sample_pi3(maps,coords);gpu=sample_pi3(maps.cuda(),coords.cuda()).cpu();diff=float((cpu-gpu).abs().max());assert diff<2e-6
    rows.append(dict(seed=seed,kind='half_pixel_sampling',max_error=diff))
write(ROOT/'results/GPU_FORMULA_TESTS.json',dict(status='PASS',checks=rows,gpu=torch.cuda.get_device_name(),peak_allocated_bytes=torch.cuda.max_memory_allocated()))
print('GPU_FORMULAS_PASS',len(rows),flush=True)
