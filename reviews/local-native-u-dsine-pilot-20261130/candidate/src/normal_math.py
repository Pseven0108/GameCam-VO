"""Frozen cross-frame surface-normal agreement, not a motion probability."""
import math
import torch
from native_geometry import projection, native_u_weight, matched_uniform

def angular_factor(angle,start=10.,end=30.,floor=.5):
    return 1.-(1.-floor)*((angle-start)/(end-start)).clamp(0.,1.)

def sample_full(normals,smooth,times,x,y):
    """Bilinear FP32 samples at zero-based full-resolution pixel centers."""
    h,w=normals.shape[1:3]
    valid=(x>=0)&(x<=w-1)&(y>=0)&(y<=h-1)&torch.isfinite(x)&torch.isfinite(y)
    sx=torch.nan_to_num(x).clamp(0,w-1);sy=torch.nan_to_num(y).clamp(0,h-1)
    x0=sx.floor().long();y0=sy.floor().long();x1=(x0+1).clamp_max(w-1);y1=(y0+1).clamp_max(h-1)
    dx=(sx-x0)[...,None];dy=(sy-y0)[...,None]
    t=times[:,None,None]
    v00=normals[t,y0,x0];v10=normals[t,y0,x1];v01=normals[t,y1,x0];v11=normals[t,y1,x1]
    n=(1-dy)*((1-dx)*v00+dx*v10)+dy*((1-dx)*v01+dx*v11)
    lengths=torch.linalg.vector_norm(n,dim=-1)
    finite=torch.isfinite(n).all(-1)&(lengths>1e-6)
    n=torch.nan_to_num(n)/lengths.clamp_min(1e-6)[...,None]
    valid=valid&finite&smooth[t,y0,x0]&smooth[t,y0,x1]&smooth[t,y1,x0]&smooth[t,y1,x1]
    return n,valid

def normal_fields(args,matrices,timestamps,normals,smooth,current_input,settings):
    assert bool(args[26]) and not bool(args[28]),'Frozen source-only native UBA required'
    target,weight=args[4],args[5];ii,jj=args[11].long(),args[12].long()
    assert torch.isfinite(target).all() and torch.isfinite(weight).all() and (weight>=0).all()
    times=timestamps.long()
    assert torch.equal(times.to(timestamps.dtype),timestamps)
    assert int(times.min())>=0 and int(times.max())<=current_input and int(times.max())<len(normals),'Future/invalid normal-cache access'
    coords,valid=projection(matrices,args[1],args[2],ii,jj)
    h,w=args[1].shape[-2:]
    assert (h,w)==(45,80)
    ns=normals[:,::8,::8][times[ii]]
    good_s=smooth[:,::8,::8][times[ii]]
    nt,good_t=sample_full(normals,smooth,times[jj],target[:,0]*8.,target[:,1]*8.)
    rotation=matrices[jj,:3,:3]@matrices[ii,:3,:3].transpose(-1,-2)
    rotated=torch.einsum('eab,ehwb->ehwa',rotation,ns)
    dot=(rotated*nt).sum(-1).clamp(-1.,1.)
    angle=torch.rad2deg(torch.acos(dot))
    eligible=good_s&good_t&(ii!=jj)[:,None,None]&valid
    a=torch.where(eligible,angular_factor(angle,settings['angle_start_degrees'],settings['angle_end_degrees'],settings['factor_floor']),torch.ones_like(angle))
    uba=native_u_weight(args[6][ii])
    mass=weight.double()*uba[:,None].double()*valid[:,None]
    positive=mass.sum(1)>0
    assert torch.isfinite(a).all() and torch.isfinite(mass).all()
    return dict(factor=a,mass=mass,positive=positive,coords=coords,valid=valid,angle=angle,eligible=eligible,
        source_times=times[ii],target_times=times[jj])
