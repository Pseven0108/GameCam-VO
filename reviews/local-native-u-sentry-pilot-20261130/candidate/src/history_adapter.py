"""Native BA wrapper: change only observation weights at approved stage."""
import json,time,pathlib
from functools import wraps
import numpy as np,torch
from geometry_mass import entry_geometry_mass,matched_uniform,native_u_weight
MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'
OTHER={'INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
def install(video,arm,history,out,protocol):
    original=video.ba;ns=original.__func__.__globals__;backend=ns['droid_backends'];calls=0
    out=pathlib.Path(out);sample=out/'gate_samples';sample.mkdir();log=out/'BA_CALLS.jsonl'
    class Proxy:
        def __getattr__(self,name):return getattr(backend,name)
        @torch.no_grad()
        def ba(self,*args):
            nonlocal calls
            assert len(args)==30;calls+=1
            stage=video._history_stage;assert stage==MAIN or stage in OTHER
            n=int(video.counter.value);active=stage==MAIN and not bool(args[23]) and arm!='BASE_U'
            row=dict(call=calls,stage=stage,arm=arm,keyframes=n,input_index=getattr(video,'_history_input_index',None),controlled=active,
                native_iterations=int(args[15]),update_uncertainty=bool(args[25]),source_UBA=bool(args[26]),bidirectional_UBA=bool(args[28]),
                gamma_depth=float(args[20]),only_network_weight_may_change=True)
            newargs=args;started=time.perf_counter()
            if active:
                from lietorch import SE3
                mass,valid,uba=entry_geometry_mass(args,SE3(args[0][:n]).matrix())
                assert bool(args[26]) and not bool(args[28])
                stamps=video.timestamp[:n].detach().cpu();assert torch.equal(stamps,stamps.round())
                ii=args[11].long();spatial=torch.ones_like(uba);proof=[]
                for source in torch.unique(ii).cpu().tolist():
                    t=int(stamps[source]);raw=native_u_weight(args[6][source],True)
                    desired,rows=history.field(t,raw,arm!='PLAIN_HISTORY_U');proof.extend(rows)
                    factor=torch.where(raw>0,desired/raw.clamp_min(1e-30),torch.ones_like(raw))
                    assert torch.isfinite(factor).all() and (factor>=0).all()
                    spatial[ii==source]=factor
                uniform,match=matched_uniform(mass,spatial,ii,protocol['mass_relative_tolerance'])
                chosen=uniform if arm=='UNIFORM_U' else spatial
                if not (chosen==1).all():
                    a=list(args);a[5]=(args[5]*chosen[:,None]).contiguous();newargs=tuple(a)
                row.update(edge_pixel_visits=int(spatial.numel()),spatial_changed_visits=int((spatial!=1).sum()),
                    actual_changed_visits=int((chosen!=1).sum()),increased_visits=int((spatial>1).sum()),decreased_visits=int((spatial<1).sum()),
                    factor_min=float(chosen.min()),factor_max=float(chosen.max()),entry_base_mass=float(mass.sum()),
                    entry_applied_mass=float((mass*chosen[:,None].double()).sum()),same_state_matching=match,history=proof,
                    max_entry_UBA_abs_change=float((uba*(spatial-1)).abs().max()),identity_fastpath=newargs is args)
                if calls in {20,60,100,140,180,220,260} or not any(sample.iterdir()):
                    np.savez_compressed(sample/f'ba_{calls:04d}.npz',ii=ii.cpu().numpy(),timestamps=stamps.numpy(),
                        original_weight=args[5].cpu().numpy(),source_U=args[6][ii].cpu().numpy(),entry_Z_valid=valid.cpu().numpy(),
                        entry_mass=mass.cpu().numpy(),spatial_factor=spatial.cpu().numpy(),uniform_factor=uniform.cpu().numpy(),applied_factor=chosen.cpu().numpy())
            row['adapter_seconds']=time.perf_counter()-started
            result=backend.ba(*newargs)
            assert all(a is b for i,(a,b) in enumerate(zip(args,newargs)) if i!=5)
            assert all(torch.isfinite(args[k][:n]).all() for k in [0,1,6,7]) and torch.isfinite(args[9]).all()
            row.update(U_mean=float(args[6][:n].mean()),U_median=float(args[6][:n].median()),UBA_mean=float(native_u_weight(args[6][:n],True).mean()),
                negative_before_native_clamp=int((args[1][:n]<0).sum()))
            with log.open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
            return result
    proxy=Proxy()
    @wraps(original)
    def wrapped(*a,**k):
        assert ns['droid_backends'] is backend
        ns['droid_backends']=proxy
        try:return original(*a,**k)
        finally:ns['droid_backends']=backend
    video.ba=wrapped
