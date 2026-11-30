"""Scale native geometric information at one original BA boundary only."""
from functools import wraps
import pathlib,json,time
import numpy as np
import torch
from normal_math import normal_fields,matched_uniform,native_u_weight
from dsine_utils import ROOT,read,sha
MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'
OTHER={'INITIALIZATION','INITIALIZATION_SECOND_STAGE','FINAL_GLOBAL_BA','TRAJECTORY_FILLER','NATIVE_PREFLIGHT'}

class NormalCache:
    def __init__(self,name):
        self.folder=ROOT/'candidate/cache'/name
        self.receipt=read(self.folder/'RECEIPT.json')
        assert self.receipt['status']=='COMPLETE' and len(self.receipt['records'])==64
        self.normals=torch.zeros((64,360,640,3),dtype=torch.float32,device='cuda')
        self.smooth=torch.zeros((64,360,640),dtype=torch.bool,device='cuda')
        self.loaded=set()
    def ensure(self,timestamps,current):
        for index in torch.unique(timestamps).cpu().tolist():
            assert int(index)==index and 0<=index<=current
            index=int(index)
            if index in self.loaded:continue
            r=self.receipt['records'][index];assert r['index']==index
            f=self.folder/r['file'];assert sha(f)==r['sha256']
            with np.load(f,allow_pickle=False) as z:
                n=z['normal'];s=z['smooth']
                assert n.shape==(360,640,3) and n.dtype==np.float32 and s.shape==(360,640) and s.dtype==np.bool_
                self.normals[index].copy_(torch.from_numpy(n.copy()))
                self.smooth[index].copy_(torch.from_numpy(s.copy()))
            self.loaded.add(index)

def install(video,arm,out,protocol,name,synthetic_cache=None):
    original=video.ba;ns=original.__func__.__globals__;backend=ns['droid_backends'];counter=0;saved=0
    cache=NormalCache(name) if synthetic_cache is None else None
    normals,smooth=(cache.normals,cache.smooth) if cache is not None else synthetic_cache
    out=pathlib.Path(out);samples=out/'gate_samples';samples.mkdir(exist_ok=False);log=out/'BA_CALLS.jsonl'
    class Proxy:
        def __getattr__(self,name):return getattr(backend,name)
        @torch.no_grad()
        def ba(self,*args):
            nonlocal counter,saved
            assert len(args)==30;counter+=1
            stage=video._normal_stage;assert stage==MAIN or stage in OTHER
            n=int(video.counter.value);diagnostic=stage==MAIN and not bool(args[23]);controlled=diagnostic and arm in {'NORMAL_U','UNIFORM_U'}
            assert args[8].data_ptr()==video.dino_feats_resize.data_ptr()
            head=args[9].clone();newargs=args;started=time.perf_counter()
            row=dict(call=counter,stage=stage,arm=arm,keyframes=n,input_index=getattr(video,'_normal_input_index',None),controlled=controlled,
                diagnostic=diagnostic,native_iterations=int(args[15]),update_uncertainty=bool(args[25]),source_UBA=bool(args[26]),bidirectional_UBA=bool(args[28]),
                motion_only=bool(args[23]),gamma_depth=float(args[20]),only_network_weight_may_change=True,actual_native_feature_buffer=True)
            if diagnostic:
                from lietorch import SE3
                if cache is not None:cache.ensure(video.timestamp[:n],int(video._normal_input_index))
                data=normal_fields(args,SE3(args[0][:n]).matrix(),video.timestamp[:n],normals,smooth,int(video._normal_input_index),protocol['dsine'])
                a,mass,positive=data['factor'],data['mass'],data['positive']
                uniform,proof=matched_uniform(mass,a,args[11].long(),protocol['dsine']['mass_relative_tolerance'])
                chosen=uniform if arm=='UNIFORM_U' else a if arm=='NORMAL_U' else torch.ones_like(a)
                if controlled and not (chosen==1).all():
                    changed=list(args);changed[5]=(args[5]*chosen[:,None]).contiguous();newargs=tuple(changed)
                eligible=data['eligible']&positive;angles=data['angle'][eligible]
                bins=[0.,5.,10.,20.,30.,60.,90.,180.0001]
                hist=[int(((angles>=lo)&(angles<hi)).sum()) for lo,hi in zip(bins,bins[1:])]
                row.update(positive_mass_edge_pixel_visits=int(positive.sum()),all_edge_pixel_visits=a.numel(),
                    eligible_normal_visits=int(eligible.sum()),spatial_changed_visits=int(((a<1-protocol['dsine']['changed_tolerance'])&positive).sum()),
                    actual_changed_visits=int(((chosen<1-protocol['dsine']['changed_tolerance'])&positive).sum()),
                    floor_visits=int(((a<=protocol['dsine']['factor_floor']+1e-7)&positive).sum()),
                    valid_factor_mean=float(a[positive].mean()) if positive.any() else 1.,factor_min=float(chosen.min()),factor_max=float(chosen.max()),
                    angle_bins_degrees=bins,angle_histogram=hist,
                    entry_base_mass=float(mass.sum()),entry_spatial_mass=float((mass*a[:,None].double()).sum()),
                    entry_applied_mass=float((mass*chosen[:,None].double()).sum()),same_state_matching=proof,identity_fastpath=newargs is args,
                    latest_cache_timestamp=int(torch.maximum(data['source_times'].max(),data['target_times'].max())))
                if saved<3 and (saved==0 or counter in {60,100}):
                    saved+=1
                    payload=dict(ii=args[11],jj=args[12],poses_w2c=args[0][:n],timestamps=video.timestamp[:n],disps=args[1][:n],K=args[2],
                        target=args[4],original_weight=args[5],source_U=args[6][args[11]],coords=data['coords'],Z_valid=data['valid'],positive_mass=positive,
                        mass=mass,spatial_factor=a,uniform_factor=uniform,applied_factor=chosen,angle=data['angle'],normal_eligible=data['eligible'])
                    np.savez_compressed(samples/f'ba_{counter:04d}.npz',input_index=np.array(video._normal_input_index),**{k:v.cpu().numpy() for k,v in payload.items()})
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
