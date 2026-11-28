"""Instance-local controls; the original extension and exported source are read-only."""
from functools import wraps
from pathlib import Path
import json
import numpy as np
import torch
MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'
OTHER={'INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER','ONLINE_GLOBAL_BA'}

def eligible(stage,motion_only,metric_depth_reg):
    if stage!=MAIN and stage not in OTHER:raise RuntimeError('Unknown/missing stage')
    return stage==MAIN and not motion_only and metric_depth_reg

def install(video,extension,*,strength_mode,coefficients,module_kind,log_path,endpoint_callback=None,geometry=None):
    if strength_mode not in {'none','spatial','uniform'}:raise ValueError('Unknown strength mode')
    if module_kind not in {'none','splat','hi','hi_shift'}:raise ValueError('Unknown auxiliary module')
    if getattr(video,'_local_module_installed',False):raise RuntimeError('Already installed')
    if strength_mode!='none' and extension is None:raise ValueError('Missing independent A5 extension')
    out=Path(log_path)
    if out.exists():raise FileExistsError(out)
    evidence=out.parent/'module_evidence';evidence.mkdir(exist_ok=False)
    original=video.ba;namespace=original.__func__.__globals__;backend=namespace['droid_backends']
    calls=0;endpoint_done=False;jdsa=None
    if module_kind!='none':
        from jdsa_controller import AuxiliaryJDSA
        jdsa=AuxiliaryJDSA(module_kind,geometry,evidence)
    class Proxy:
        def __getattr__(self,key):return getattr(backend,key)
        @torch.no_grad()
        def ba(self,*args):
            nonlocal calls,endpoint_done
            if len(args)!=30:raise RuntimeError('Native signature changed')
            stage=getattr(video,'_local_scale_stage',None)
            active=eligible(stage,bool(args[23]),video.metric_depth_reg)
            if abs(float(args[20])-.01)>1e-12:raise RuntimeError('Prior alpha drift')
            if active and endpoint_callback is not None and not endpoint_done:
                endpoint_callback(args,backend,extension);endpoint_done=True
            n=int(video.counter.value);ts=video.timestamp[:n].detach().cpu()
            if not torch.isfinite(ts).all() or not torch.equal(ts,ts.round()):raise RuntimeError('Invalid timestamps')
            stamps=ts.long().tolist();calls+=1
            row=dict(call=calls,stage=stage,local_input_timestamp=getattr(video,'_local_input_timestamp',None),
                keyframes=n,keyframe_input_indices=stamps,strength_mode=strength_mode,auxiliary_module=module_kind,
                strength_active=bool(active and strength_mode!='none'),jdsa_active=False,
                native_iterations=int(args[15]),gamma_depth=float(args[20]))
            strength=torch.ones_like(args[1]) if active else None
            if active and strength_mode!='none':
                for slot,stamp in enumerate(stamps):
                    value=coefficients[stamp]
                    if value.shape!=args[1][slot].shape or not torch.isfinite(value).all() or (value<0).any() or (value>1).any():raise RuntimeError('Invalid own-model strength')
                    if strength_mode=='uniform':
                        support=args[3][slot]>0
                        strength[slot]=float(value[support].double().mean()) if support.any() else 1.
                    else:strength[slot]=value
            native_args=args
            if active and jdsa is not None:
                native_args,proof=jdsa.apply(args,stamps,row['local_input_timestamp'],strength,calls)
                row.update(proof)
            if active and strength_mode!='none':
                result=extension.ba(*native_args,strength.contiguous(),True,False)[:2]
                row['prior_strength_mean']=float(strength[:n].mean())
            else:result=backend.ba(*native_args)
            row.update(disparity_min=float(args[1][:n].min()),negative_before_clamp=int((args[1][:n]<0).sum()),
                clamp_below_1e5=int((args[1][:n]<1e-5).sum()),uncertainty_median=float(args[6][:n].median()))
            if not bool(args[23]):row.update(dx_l2=float(result[0].norm()),dz_l2=float(result[1].norm()))
            if not all(torch.isfinite(args[i]).all() for i in [0,1,6,7,9]):raise RuntimeError('Nonfinite output')
            with out.open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
            return result
    proxy=Proxy()
    @wraps(original)
    def wrapped(*args,**kwargs):
        if namespace['droid_backends'] is not backend:raise RuntimeError('Concurrent interceptor')
        namespace['droid_backends']=proxy
        try:return original(*args,**kwargs)
        finally:namespace['droid_backends']=backend
    video.ba=wrapped;video._local_module_installed=True
