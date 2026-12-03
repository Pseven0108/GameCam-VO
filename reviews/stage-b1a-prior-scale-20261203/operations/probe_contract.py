"""Actual first-local-BA parity; cloned arguments only; no GT or geometry arm."""
import json
import random
from pathlib import Path
import numpy as np

def verify(args,native,candidate,out):
 import torch
 from b1_depth_adapter import rng_snapshot,rng_restore,rng_equal
 out=Path(out);assert not (out/'BA_PARITY_CONTRACT.json').exists()
 n=max(int(args[14]),int(args[11].max())+1,int(args[12].max())+1)
 data=[];views=[]
 for i,a in enumerate(args):
  if isinstance(a,torch.Tensor):
   a=a[:n] if i in (0,1,3,6,7,8) else a
   views.append((i,a));data.append(a.detach().clone().contiguous())
  else:data.append(a)
 rng=rng_snapshot(torch);outputs={};rows=[]
 try:
  for kind in ('native','control_disabled','strength_ones'):
   for repeat in range(2):
    state=[x.clone() if isinstance(x,torch.Tensor) else x for x in data]
    rng_restore(torch,rng)
    if kind=='native':result=native(*state)
    else:result=candidate.ba(*state,torch.ones_like(state[1]),kind=='strength_ones',False)
    torch.cuda.synchronize()
    fields={f'arg_{i}':x.detach().cpu().numpy().copy() for i,x in enumerate(state) if isinstance(x,torch.Tensor)}
    fields.update(dx=result[0].detach().cpu().numpy().copy(),dz=result[1].detach().cpu().numpy().copy())
    assert all(np.isfinite(x).all() for x in fields.values())
    outputs[kind,repeat]=fields
    # Retain all mutable state and updates, without exporting feature/weight data.
    np.savez_compressed(out/f'PARITY_{kind}_{repeat}.npz',
     **{k:v for k,v in fields.items() if k in ('arg_0','arg_1','arg_6','arg_7','arg_9','dx','dz')})
  for kind in ('native','control_disabled','strength_ones'):
   for field in outputs['native',0]:
    checks=[];worst=0.
    for i in range(2):
     for j in range(2):
      a,b=outputs['native',i][field],outputs[kind,j][field]
      diff=float(np.max(np.abs(a-b))) if a.size else 0.
      worst=max(worst,diff);checks.append(bool(np.allclose(a,b,rtol=1e-4,atol=1e-5)))
    rows.append(dict(kind=kind,field=field,max_abs=worst,passed=all(checks),rtol=1e-4,atol=1e-5))
  unchanged=all(torch.equal(a,data[i]) for i,a in views)
  passed=all(r['passed'] for r in rows) and unchanged
 finally:rng_restore(torch,rng)
 result=dict(status='PASS' if passed else 'FAIL',actual_first_local_input=True,
  n=n,iterations=int(args[15]),comparisons=rows,original_arguments_unchanged=unchanged,
  Tracker_RNG_restored=rng_equal(torch,rng),geometry_enable=False,
  CUDA_recompiled=False,GT_read=False)
 (out/'BA_PARITY_CONTRACT.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 assert passed,'Native repeat / extension disabled / ones parity failed'
 # Contract probe is deliberately separate from the 39 complete matrix runs.
 raise SystemExit(0)
