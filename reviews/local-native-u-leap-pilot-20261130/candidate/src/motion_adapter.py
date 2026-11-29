"""Instance-local original BA interceptor. Only the network weight is replaced."""
from functools import wraps
from pathlib import Path
import json,time
import numpy as np
import torch
from motion_control import entry_geometry_mass,matched_uniform
MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'
OTHER={'INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}

def install(video,arm,evidence,out,protocol):
    out=Path(out);original=video.ba;namespace=original.__func__.__globals__;backend=namespace['droid_backends'];calls=0
    if getattr(video,'_motion_pilot_installed',False):raise RuntimeError('Duplicate install')
    log=out/'BA_CALLS.jsonl';sample_dir=out/'gate_samples';sample_dir.mkdir()
    class Proxy:
        def __getattr__(self,name):return getattr(backend,name)
        @torch.no_grad()
        def ba(self,*args):
            nonlocal calls
            if len(args)!=30:raise RuntimeError('Frozen native signature changed')
            stage=getattr(video,'_motion_stage',None)
            if stage!=MAIN and stage not in OTHER:raise RuntimeError('Unknown stage')
            calls+=1;n=int(video.counter.value);stamp=video.timestamp[:n].detach().cpu()
            if not torch.equal(stamp,stamp.round()):raise RuntimeError('Fractional input identity')
            stamp=stamp.long().tolist()
            active=stage==MAIN and not bool(args[23]) and arm!='BASE_U'
            row=dict(call=calls,arm=arm,stage=stage,keyframes=n,input_index=getattr(video,'_motion_input_index',None),controlled=active,
                native_iterations=int(args[15]),update_uncertainty=bool(args[25]),source_UBA=bool(args[26]),bidirectional_UBA=bool(args[28]),gamma_depth=float(args[20]))
            newargs=args;t=time.perf_counter()
            if active:
                from lietorch import SE3
                sources=[stamp[int(i)] for i in args[11].cpu().tolist()];targets=[stamp[int(j)] for j in args[12].cpu().tolist()]
                if arm=='PI3_U':gate=evidence.pi3_gate(args[4],sources,targets);proof=[]
                else:gate,proof=evidence.leap_gate(args[4],sources,targets)
                matrices=SE3(args[0][:n]).matrix()
                mass,zvalid,uba=entry_geometry_mass(args,matrices)
                uniform,matching=matched_uniform(mass,gate,args[11],protocol['mass_relative_tolerance'])
                chosen=uniform if arm=='UNIFORM_U' else gate
                applied=args[5]*chosen[:,None]
                if not torch.isfinite(applied).all():raise RuntimeError('Nonfinite weight')
                if (chosen==1).all():newargs=args
                else:
                    fresh=list(args);fresh[5]=applied.contiguous();newargs=tuple(fresh)
                row.update(gate_min=float(chosen.min()),gate_mean=float(chosen.mean()),spatial_attenuated_pixel_visits=int((gate<1).sum()),edge_pixel_visits=int(gate.numel()),
                    entry_base_mass=float(mass.sum()),entry_applied_mass=float((mass*chosen[:,None].double()).sum()),
                    same_state_matching=matching,motion_evidence=proof,
                    identity_fastpath=newargs is args,unsupported_cross_chunk_edges=sum(bool(p.get('cross_chunk_neutral',False)) for p in proof))
                # Fixed call-index samples, not selected by GT or trajectory score.
                if calls in {1,20,40,60,80,100,140,180,220,260,300} or not any(sample_dir.iterdir()):
                    np.savez_compressed(sample_dir/f'ba_{calls:04d}.npz',ii=args[11].cpu().numpy(),jj=args[12].cpu().numpy(),timestamps=np.asarray(stamp),
                        original_weight=args[5].cpu().numpy(),source_U=args[6][args[11]].cpu().numpy(),entry_Z_valid=zvalid.cpu().numpy(),
                        entry_mass=mass.cpu().numpy(),spatial_gate=gate.cpu().numpy(),uniform_gate=uniform.cpu().numpy(),applied_gate=chosen.cpu().numpy())
            row['adapter_seconds']=time.perf_counter()-t
            result=backend.ba(*newargs)
            row.update(native_u_median=float(args[6][:n].median()),negative_before_clamp=int((args[1][:n]<0).sum()))
            if not bool(args[23]):row.update(dx_l2=float(result[0].norm()),dz_l2=float(result[1].norm()))
            if not all(torch.isfinite(args[k][:n]).all() for k in [0,1,6,7,9]):raise RuntimeError('Nonfinite native state')
            with log.open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
            return result
    proxy=Proxy()
    @wraps(original)
    def wrapper(*args,**kwargs):
        if namespace['droid_backends'] is not backend:raise RuntimeError('Concurrent native interceptor')
        namespace['droid_backends']=proxy
        try:return original(*args,**kwargs)
        finally:namespace['droid_backends']=backend
    video.ba=wrapper;video._motion_pilot_installed=True
