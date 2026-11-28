"""Instance-local prior-strength adapter; the installed CUDA code stays untouched."""
from functools import wraps
from pathlib import Path
import json
import numpy as np
import torch
from consistency import strength_for_state, matched_uniform_strength

MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'
OTHER={'INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER','ONLINE_GLOBAL_BA'}

def install(video, extension, *, gate_mode, a5_enabled, coefficients, log_path, endpoint_callback=None):
    if gate_mode not in {'none','spatial','uniform'}:raise ValueError('Unknown gate mode')
    consistency_enabled=gate_mode!='none'
    if getattr(video, '_local_consistency_installed', False):raise RuntimeError('Already installed')
    if (a5_enabled or consistency_enabled) and extension is None:raise ValueError('Missing A5 extension')
    out=Path(log_path)
    if out.exists():raise FileExistsError(out)
    evidence_dir=out.parent/'gate_evidence'
    if consistency_enabled:evidence_dir.mkdir(exist_ok=False)
    original=video.ba; namespace=original.__func__.__globals__; backend=namespace['droid_backends']
    calls=0;endpoint_done=False
    class Proxy:
        def __getattr__(self,key):return getattr(backend,key)
        @torch.no_grad()
        def ba(self,*args):
            nonlocal calls,endpoint_done
            if len(args)!=30:raise RuntimeError('Native signature changed')
            stage=getattr(video,'_local_scale_stage',None)
            if stage!=MAIN and stage not in OTHER:raise RuntimeError('Unknown/missing stage')
            active=stage==MAIN and not bool(args[23]) and video.metric_depth_reg
            if abs(float(args[20])-.01)>1e-12:raise RuntimeError('Prior alpha drift')
            if active and endpoint_callback is not None and not endpoint_done:
                endpoint_callback(args,backend,extension);endpoint_done=True
            n=int(video.counter.value);ts=video.timestamp[:n].detach().cpu()
            if not torch.isfinite(ts).all() or not torch.equal(ts,ts.round()):raise RuntimeError('Invalid timestamps')
            stamps=ts.long().tolist();calls+=1
            row=dict(call=calls,stage=stage,local_input_timestamp=getattr(video,'_local_input_timestamp',None),
                keyframes=n,keyframe_input_indices=stamps,consistency_active=bool(active and consistency_enabled),
                a5_active=bool(active and a5_enabled),native_iterations=int(args[15]),gamma_depth=float(args[20]))
            row['gate_mode']=gate_mode
            if active and (consistency_enabled or a5_enabled):
                strength=torch.ones_like(args[1])
                if a5_enabled:
                    strength.zero_()
                    for slot,stamp in enumerate(stamps):
                        value=coefficients[stamp]
                        if value.shape!=args[1][slot].shape or not torch.isfinite(value).all() or (value<0).any() or (value>1).any():raise RuntimeError('Invalid A5 field')
                        strength[slot]=value
                if consistency_enabled:
                    from lietorch import SE3
                    sources=torch.unique(torch.cat((torch.arange(args[13],args[14],device=args[11].device),args[11])),sorted=True)
                    source_list=sources.cpu().tolist()
                    if any(s<0 or s>=n for s in source_list):raise RuntimeError('Source out of range')
                    gate,proof=strength_for_state(args[1][:n],args[3][:n],SE3(args[0][:n]).matrix(),args[2],
                        args[11].cpu().tolist(),args[12].cpu().tolist(),stamps,source_list)
                    spatial,uniform,matching=matched_uniform_strength(strength[:n],gate,args[3][:n],source_list)
                    selected=spatial if gate_mode=='spatial' else uniform
                    proof_file=evidence_dir/f'call_{calls:05d}.npz'
                    if proof_file.exists():raise FileExistsError(proof_file)
                    np.savez_compressed(proof_file,
                        sources=np.asarray(source_list,dtype=np.int64),timestamps=np.asarray(stamps,dtype=np.int64),
                        source_a5=strength[sources].cpu().numpy(),
                        source_gate=gate[sources].cpu().numpy(),
                        source_support=(args[3][sources]>0).cpu().numpy(),
                        source_spatial=spatial[sources].cpu().numpy(),
                        source_uniform=uniform[sources].cpu().numpy(),
                        source_applied=selected[sources].cpu().numpy())
                    strength[:n]=selected
                    row['consistency_sources']=proof
                    row['same_state_matching']=matching
                    row['evidence_file']=str(proof_file.relative_to(out.parent))
                    row['two_view_pixel_visits']=sum(p['two_view_pixels'] for p in proof)
                    row['attenuated_pixel_visits']=sum(p['attenuated_pixels'] for p in proof)
                result=extension.ba(*args,strength.contiguous(),True,False)[:2]
                row['prior_strength_mean']=float(strength[:n].mean())
            else:result=backend.ba(*args)
            row.update(disparity_min=float(args[1][:n].min()),negative_before_clamp=int((args[1][:n]<0).sum()),
                clamp_below_1e5=int((args[1][:n]<1e-5).sum()),
                uncertainty_median=float(args[6][:n].median()))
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
    video.ba=wrapped;video._local_consistency_installed=True
