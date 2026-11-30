"""Nonnegative DCS information scaling and frozen-native projection geometry."""
import torch

def native_u_weight(u):return (1/(45*u-35).clamp_min(.1)).clamp(0,1)

def projection(matrices,disps,K,ii,jj):
    h,w=disps.shape[-2:];fx,fy,cx,cy=K
    yy,xx=torch.meshgrid(torch.arange(h,device=disps.device,dtype=disps.dtype),torch.arange(w,device=disps.device,dtype=disps.dtype),indexing='ij')
    rays=torch.stack(((xx-cx)/fx,(yy-cy)/fy,torch.ones_like(xx)),-1)
    inv=matrices[ii].clone();inv[:,:3,:3]=matrices[ii,:3,:3].transpose(1,2)
    inv[:,:3,3]=-(inv[:,:3,:3]@matrices[ii,:3,3,None]).squeeze(-1)
    relative=matrices[jj]@inv
    self_edges=ii==jj
    relative[self_edges]=torch.eye(4,device=disps.device,dtype=disps.dtype)
    relative[self_edges,0,3]=-.1
    points=torch.einsum('eab,hwb->eahw',relative[:,:3,:3],rays)+disps[ii,None]*relative[:,:3,3,None,None]
    valid=points[:,2]>=.25
    inverse_z=torch.where(valid,points[:,2].reciprocal(),torch.zeros_like(points[:,2]))
    coords=torch.stack((fx*points[:,0]*inverse_z+cx,fy*points[:,1]*inverse_z+cy),1)
    if not torch.isfinite(coords).all():raise ValueError('Nonfinite projection')
    return coords,valid

def factor_from_squared(q,valid,lower=.1):
    if not torch.isfinite(q).all() or (q<0).any():raise ValueError('Invalid DCS squared residual')
    s=(2/(1+q)).clamp_max(1)
    return torch.where(valid,(s*s).clamp_min(lower),torch.ones_like(q))

def fields(args,matrices,settings):
    assert bool(args[26]) and not bool(args[28]),'Frozen source UBA configuration required'
    target,weight=args[4],args[5];ii,jj=args[11].long(),args[12].long()
    if not torch.isfinite(target).all() or not torch.isfinite(weight).all() or (weight<0).any():raise ValueError('Invalid native observations')
    coords,valid=projection(matrices,args[1],args[2],ii,jj)
    q=(target-coords).square().sum(1)/(settings['scale_BA_pixels']**2)
    a=factor_from_squared(q,valid,settings['factor_floor'])
    uba=native_u_weight(args[6][ii])
    mass=weight.double()*uba[:,None].double()*valid[:,None]
    positive=mass.sum(1)>0
    if not torch.isfinite(mass).all():raise ValueError('Invalid native geometric information')
    return a,mass,positive,coords,valid,q

def matched_uniform(mass,spatial,ii,tolerance=2e-6):
    uniform=torch.ones_like(spatial);rows=[]
    for source in torch.unique(ii).cpu().tolist():
        edges=ii==source;base=mass[edges].sum();desired=(mass[edges]*spatial[edges,None].double()).sum()
        coefficient=float(desired/base) if float(base)>0 else 1.
        uniform[edges]=coefficient
        actual=(mass[edges]*uniform[edges,None].double()).sum();error=abs(float(actual-desired))
        allowed=tolerance*max(float(desired),1.)
        if error>allowed:raise RuntimeError('Per-source geometric mass mismatch')
        rows.append(dict(source=int(source),base_mass=float(base),spatial_mass=float(desired),uniform_mass=float(actual),uniform_coefficient=coefficient,error=error,tolerance=allowed))
    return uniform,rows
