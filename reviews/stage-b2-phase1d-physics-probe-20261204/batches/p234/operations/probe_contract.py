"""Actual initial and Final Pass 1 BA parity; cloned arguments only; no GT or geometry arm."""
import json
import math
from pathlib import Path
import numpy as np
from protocol import BUDGET_MAX, GAMMA_ABSOLUTE_CAP, SOFT_GENTLE

def verify(args,native,candidate,out, *, final_pass1=False):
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
 result=dict(status='PASS' if passed else 'FAIL',actual_first_local_input=not final_pass1,
  actual_final_pass1_input=final_pass1,
  n=n,iterations=int(args[15]),comparisons=rows,original_arguments_unchanged=unchanged,
  Tracker_RNG_restored=rng_equal(torch,rng),geometry_enable=False,
  CUDA_recompiled=False,GT_read=False)
 (out/'BA_PARITY_CONTRACT.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 assert passed,'Native repeat / extension disabled / ones parity failed'

class Probe:
    def __init__(self, output):
        self.output = Path(output)

    def verify(self, args, native, candidate):
        verify(args, native, candidate, self.output)

    def verify_soft_final(self, args, native, candidate):
        output = self.output / 'soft_pass1_parity'
        output.mkdir()
        verify(args, native, candidate, output, final_pass1=True)

    def verify_budget(self, original, modified, strength, multiplier, candidate):
        import torch
        from b1_depth_adapter import rng_snapshot, rng_restore, rng_equal

        assert len(original) == len(modified) == 30
        assert all(original[i] is modified[i] for i in range(30) if i != 20)
        base = float(original[20])
        assert math.isclose(float(modified[20]), base * multiplier, rel_tol=1e-15, abs_tol=0.)
        assert 1. <= multiplier <= BUDGET_MAX
        assert float(modified[20]) <= max(base,GAMMA_ABSOLUTE_CAP)
        from online_prior import budget_args
        cap_args, cap_multiplier = budget_args(original, .50, SOFT_GENTLE)
        assert base == .01 and cap_args[20] == GAMMA_ABSOLUTE_CAP == .015
        assert all(original[i] is cap_args[i] for i in range(30) if i != 20)
        n = max(int(original[14]), int(original[11].max()) + 1, int(original[12].max()) + 1)
        live = {}
        state = list(cap_args)
        for i, value in enumerate(original):
            if isinstance(value, torch.Tensor):
                value = value[:n] if i in (0,1,3,6,7,8) else value
                frozen = value.detach().clone().contiguous()
                live[i] = (value, frozen)
                state[i] = frozen.clone()
        frozen_strength = strength[:n].clone()
        rng = rng_snapshot(torch)
        try:
            result = candidate.ba(*state, frozen_strength.clone().contiguous(), True, False)
            torch.cuda.synchronize()
            solved = (result[0], result[1], state[0], state[1], state[6], state[7], state[9])
            finite = all(bool(torch.isfinite(value).all()) for value in solved)
            delta_norms = [float(value.norm().item()) for value in result[:2]]
            unchanged = all(torch.equal(before, frozen) for before, frozen in live.values())
            unchanged = unchanged and torch.equal(strength[:n], frozen_strength)
            assert float(original[20]) == base and len(original)==30
        finally:
            rng_restore(torch, rng)
        passed = finite and unchanged and all(math.isfinite(norm) and norm > 0 for norm in delta_norms)
        receipt = dict(status='PASS' if passed else 'FAIL', actual_main_loop_input=True,
            gamma_depth_base=base, gamma_depth_configured_cap=GAMMA_ABSOLUTE_CAP,
            gamma_depth_effective=float(cap_args[20]), k_budget=cap_multiplier,
            live_online_gamma_depth_effective=float(modified[20]), live_online_k_budget=multiplier,
            finite_updates=finite, dx_norm=delta_norms[0], dz_norm=delta_norms[1],
            all_non_gamma_argument_identities_preserved=True, original_arguments_unchanged=unchanged,
            tracker_RNG_restored=rng_equal(torch,rng), GT_read=False)
        (self.output/'BA_BUDGET_CONTRACT.json').write_text(json.dumps(receipt,indent=2,allow_nan=False))
        assert passed, receipt
