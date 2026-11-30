"""Apply one bounded field at the existing native BA entry, preserving solver."""
from functools import wraps
import pathlib,json,time
import numpy as np
import torch
from dcs_math import fields,matched_uniform,native_u_weight
MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'
OTHER={'INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER','NATIVE_PREFLIGHT'}

def install(video,arm,out,protocol):
    original=video.ba;ns=original.__func__.__globals__;backend=ns['droid_backends'];counter=0
    out=pathlib.Path(out);samples=out/'gate_samples';samples.mkdir(exist_ok=False);log=out/'BA_CALLS.jsonl'
    class Proxy:
        def __getattr__(self,name):return getattr(backend,name)
        @torch.no_grad()
        def ba(self,*args):
            nonlocal counter
            assert len(args)==30;counter+=1
            stage=video._dcs_stage;assert stage==MAIN or stage in OTHER
            n=int(video.counter.value);controlled=stage==MAIN and not bool(args[23]) and arm in {'DCS_U','UNIFORM_U'}
            assert args[8].data_ptr()==video.dino_feats_resize.data_ptr()
            head=args[9].clone();newargs=args;started=time.perf_counter()
            row=dict(call=counter,stage=stage,arm=arm,keyframes=n,input_index=getattr(video,'_dcs_input_index',None),controlled=controlled,
                native_iterations=int(args[15]),update_uncertainty=bool(args[25]),source_UBA=bool(args[26]),bidirectional_UBA=bool(args[28]),
                motion_only=bool(args[23]),gamma_depth=float(args[20]),only_network_weight_may_change=True,actual_native_feature_buffer=True)
            if controlled:
                from lietorch import SE3
                a,mass,positive,coords,valid,q=fields(args,SE3(args[0][:n]).matrix(),protocol['dcs'])
                uniform,proof=matched_uniform(mass,a,args[11].long(),protocol['mass_relative_tolerance'])
                chosen=uniform if arm=='UNIFORM_U' else a
                if not (chosen==1).all():
                    changed=list(args);changed[5]=(args[5]*chosen[:,None]).contiguous();newargs=tuple(changed)
                counted=a[positive];applied=chosen[positive]
                row.update(positive_mass_edge_pixel_visits=int(positive.sum()),all_edge_pixel_visits=a.numel(),
                    spatial_changed_visits=int(((a<1-protocol['dcs']['changed_tolerance'])&positive).sum()),
                    actual_changed_visits=int(((chosen<1-protocol['dcs']['changed_tolerance'])&positive).sum()),
                    floor_visits=int(((a<=protocol['dcs']['factor_floor']+1e-7)&positive).sum()),
                    valid_factor_mean=float(counted.mean()) if counted.numel() else 1.,factor_min=float(chosen.min()),factor_max=float(chosen.max()),
                    entry_base_mass=float(mass.sum()),entry_spatial_mass=float((mass*a[:,None].double()).sum()),
                    entry_applied_mass=float((mass*chosen[:,None].double()).sum()),same_state_matching=proof,identity_fastpath=newargs is args,
                    raw_residual_rms=float(q[positive].mean().sqrt()) if counted.numel() else 0.)
                if counter in {20,60,100,140,180,220,260} or not any(samples.iterdir()):
                    np.savez_compressed(samples/f'ba_{counter:04d}.npz',ii=args[11].cpu().numpy(),jj=args[12].cpu().numpy(),
                        poses_w2c=args[0][:n].cpu().numpy(),disps=args[1][:n].cpu().numpy(),K=args[2].cpu().numpy(),
                        target=args[4].cpu().numpy(),original_weight=args[5].cpu().numpy(),source_U=args[6][args[11]].cpu().numpy(),
                        coords=coords.cpu().numpy(),Z_valid=valid.cpu().numpy(),positive_mass=positive.cpu().numpy(),
                        mass=mass.cpu().numpy(),spatial_factor=a.cpu().numpy(),uniform_factor=uniform.cpu().numpy(),applied_factor=chosen.cpu().numpy())
            row['adapter_seconds']=time.perf_counter()-started
            result=backend.ba(*newargs)
            assert all(a is b for i,(a,b) in enumerate(zip(args,newargs)) if i!=5)
            if not all(torch.isfinite(args[k][:n]).all() for k in [0,1,6,7]) or not torch.isfinite(args[9]).all():raise RuntimeError('Nonfinite native BA state')
            row.update(U_mean=float(args[6][:n].mean()),UBA_mean=float(native_u_weight(args[6][:n]).mean()),
                affine_update_l2=float((args[9]-head).norm()),negative_before_native_clamp=int((args[1][:n]<0).sum()))
            with log.open('a') as handle:handle.write(json.dumps(row,allow_nan=False)+'\n')
            return result
    proxy=Proxy()
    @wraps(original)
    def wrapper(*a,**kw):
        assert ns['droid_backends'] is backend;ns['droid_backends']=proxy
        try:return original(*a,**kw)
        finally:ns['droid_backends']=backend
    video.ba=wrapper
