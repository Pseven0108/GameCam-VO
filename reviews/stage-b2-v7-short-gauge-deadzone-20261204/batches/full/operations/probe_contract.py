"""Actual initial and Final Pass 1 BA parity; cloned arguments only; no GT or geometry arm."""
import json
import math
import time
from pathlib import Path
import numpy as np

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

    def verify_budget(self, original, modified, multiplier, candidate, strengths):
        import torch
        from b1_depth_adapter import rng_snapshot, rng_restore, rng_equal
        from online_prior import effective_gamma

        assert len(original) == len(modified) == 30
        assert all(original[i] is modified[i] for i in range(30) if i != 20)
        base = float(original[20])
        assert base == .010 and .010 <= float(modified[20]) <= .015
        assert math.isclose(float(modified[20]), base * multiplier, rel_tol=1e-15, abs_tol=0.)
        n = max(int(original[14]), int(original[11].max()) + 1, int(original[12].max()) + 1)
        live = {}
        for i, value in enumerate(original):
            if isinstance(value, torch.Tensor):
                value = value[:n] if i in (0,1,3,6,7,8) else value
                live[i] = (value, value.detach().clone().contiguous())
        rng = rng_snapshot(torch)
        endpoints = []
        try:
            cases=(
                ('conflict',0.,0.,base,.50,1.00,1.00,1.00,.010),
                ('clean_short_a',1.,0.,.001,1.00,1.00,1.00,1.00,.001),
                ('clean_short_b',1.,0.,.001,.442,.20,1.00,.45,.001*(.20/.442)),
                ('clean_long',1.,1.,base,.50,1.00,1.00,1.00,.015),
            )
            for label,agree,depth,reference_gamma,mean,target,limit,floor,expected in cases:
                tau=agree*depth
                gamma=effective_gamma(reference_gamma,mean,tau,tau_agree=agree,tau_range=depth,
                    clean_short_target=target,clean_short_max=limit,clean_short_min=floor)
                assert gamma==expected
                state = list(original)
                state[20] = gamma
                for i,(_, snapshot) in live.items():
                    state[i] = snapshot.clone()
                strength = strengths[label][:n].contiguous()
                before_strength = strength.clone()
                unit_domain=None
                if label=='clean_short_a':
                    mono_valid=(state[3]>0.) & (state[3]<1e6)
                    assert int(mono_valid.sum())>0
                    assert torch.equal(strength,mono_valid.to(strength.dtype))
                    eta_factor=1.-strength[mono_valid]
                    assert torch.count_nonzero(eta_factor).item()==0
                    unit_domain=dict(valid_pixels=int(mono_valid.sum()),valid_eta_factor_max=float(eta_factor.max()))
                rng_restore(torch,rng)
                result = candidate.ba(*state,strength.clone(),True,False)
                torch.cuda.synchronize()
                solved = (result[0],result[1],state[0],state[1],state[6],state[7],state[9])
                finite = all(bool(torch.isfinite(x).all()) for x in solved)
                dx_norm,dz_norm=(float(x.norm().item()) for x in result[:2])
                assert finite and all(math.isfinite(x) and x>0 for x in (dx_norm,dz_norm))
                assert torch.equal(strength,before_strength)
                endpoints.append(dict(branch=label,tau=tau,tau_agree=agree,tau_range=depth,
                    gamma_depth_base=reference_gamma,gamma_cap=.015 if tau==1. else .010,
                    gamma_depth_effective=gamma,mean_strength_for_budget=mean,
                    k_budget=gamma/reference_gamma,unit_valid_domain=unit_domain,
                    finite_updates=finite,dx_norm=dx_norm,dz_norm=dz_norm))
            unchanged=all(torch.equal(value,snapshot) for value,snapshot in live.values())
            assert unchanged and float(original[20])==base
            parity=gate_device_parity(original[1].shape[-2:])
        finally:
            rng_restore(torch,rng)
        restored=rng_equal(torch,rng)
        assert restored
        receipt=dict(status='PASS',actual_main_loop_input=True,endpoints=endpoints,gamma_depth_base=base,
            live_online_gamma_depth_effective=float(modified[20]),live_online_k_budget=multiplier,
            all_non_gamma_argument_identities_preserved=True,original_arguments_unchanged=unchanged,
            tracker_RNG_restored=restored,CUDA_recompiled=False,GT_read=False,gate_device_parity=parity)
        (self.output/'BA_BUDGET_CONTRACT.json').write_text(json.dumps(receipt,indent=2,allow_nan=False))


def gate_device_parity(grid_shape):
    import torch
    from online_prior import causal_consistency_trust

    errors=[]
    records=[]
    for count,h,w in ((9,8,12),(12,8,12),(96,*grid_shape)):
        m=torch.full((count,h,w),.10)
        d=m*torch.exp(torch.linspace(-.102,.102,h*w).reshape(h,w))
        u=torch.full_like(m,.70)
        if count>=12:
            u[0]=.92
            m[1,0,0]=float('nan')
            d[2,0,1]=float('inf')
        inputs=(d,m,u)
        device_inputs=tuple(x.to('cuda:0') for x in inputs)
        a,stats_cpu=causal_consistency_trust(*inputs)
        b,stats_gpu=causal_consistency_trust(*device_inputs)
        errors.append(abs(a-b))
        for name in stats_cpu:
            x,y=stats_cpu[name],stats_gpu[name]
            if x is None or isinstance(x,(bool,int)):
                assert x==y
            else:
                errors.append(abs(x-y))
        laps=[]
        for _ in range(8):
            start=time.perf_counter()
            causal_consistency_trust(*device_inputs)
            laps.append((time.perf_counter()-start)*1000)
        records.append(dict(confirmed_keyframes=count,grid=[h,w],tau=b,
            median_refresh_ms=float(np.median(laps[1:]))))
    assert max(errors)<=1e-5
    return dict(status='PASS',max_abs_difference=max(errors),cases=records)
