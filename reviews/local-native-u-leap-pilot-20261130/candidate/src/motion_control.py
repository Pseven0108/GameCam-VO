"""Explicit sparse evidence and same-state geometric-weight budget control.

These are adapters, not learned models or calibrated dynamic probabilities.
They never change depth priors, target positions, native U or native BA code.
"""
import numpy as np
import torch
import torch.nn.functional as F

def to_tracker(xy,model_hw,tracker_hw=(360,640)):
    return (xy+.5)*np.array([tracker_hw[1]/model_hw[1],tracker_hw[0]/model_hw[0]])-.5

def admit_chunk(arrays,settings):
    xy=arrays['tracks'][0].astype(np.float64)
    vis=arrays['visibility'][0].astype(np.float64)
    cx=arrays['cov_x'][0].astype(np.float64);cy=arrays['cov_y'][0].astype(np.float64)
    dyn=arrays['dynamic'][0].astype(np.float64)
    if xy.shape[:-1]!=vis.shape or vis.shape!=cx.shape or cx.shape!=cy.shape or cy.shape!=dyn.shape:raise ValueError('LEAP shape mismatch')
    if not all(np.isfinite(a).all() for a in [xy,vis,cx,cy,dyn]):raise ValueError('Nonfinite LEAP evidence')
    if (cx<0).any() or (cy<0).any() or (vis<0).any() or (vis>1).any() or (dyn<0).any() or (dyn>1).any():raise ValueError('Out of range LEAP field')
    quality=np.sqrt(cx+cy)
    threshold=np.maximum(np.quantile(quality,settings['quality_quantile'],axis=1,keepdims=True),settings['quality_min_threshold'])
    native_xy=to_tracker(xy,arrays['input_hw'])
    inside=(native_xy[...,0]>=0)&(native_xy[...,0]<640)&(native_xy[...,1]>=0)&(native_xy[...,1]<360)
    valid=(vis>settings['visibility_threshold'])&(quality<threshold)&inside
    long=valid.sum(0)>=settings['min_visible_quality_observations']
    valid &= long[None]
    return dict(xy=native_xy,valid=valid,dynamic=dyn,quality=quality,threshold=threshold)

def sparse_pair(chunk,a,b,target,settings):
    """One cell per admitted track, no dilation or dense interpolation."""
    h,w=target.shape[:2]
    result=np.ones((h,w),np.float32);grid=chunk['xy'][a]/8
    cells=np.rint(grid).astype(np.int64)
    source_error=np.linalg.norm(grid-cells,axis=-1)
    good=chunk['valid'][a]&chunk['valid'][b]
    good&=(chunk['dynamic'][a]>=settings['dynamic_threshold_both_ends'])&(chunk['dynamic'][b]>=settings['dynamic_threshold_both_ends'])
    good&=(source_error<=settings['source_nearest_cell_max_distance'])
    good&=(cells[:,0]>=0)&(cells[:,0]<w)&(cells[:,1]>=0)&(cells[:,1]<h)
    before=int(good.sum());agree=0
    for j in np.flatnonzero(good):
        x,y=cells[j]
        predicted=chunk['xy'][b,j]/8
        if not np.isfinite(target[y,x]).all():raise ValueError('Nonfinite native target')
        if np.linalg.norm(predicted-target[y,x])>settings['max_target_disagreement_ba_pixels']:continue
        agree+=1;result[y,x]=settings['gate_on_admitted_dynamic']
    return result,dict(admitted_dynamic_tracks=before,target_agreeing_tracks=agree,attenuated_cells=int((result<1).sum()),tracks=len(grid))

def native_u_weight(u,enabled):
    return (1/(45*u-35).clamp_min(.1)).clamp(0,1) if enabled else torch.ones_like(u)

@torch.no_grad()
def entry_geometry_mass(args,matrices):
    poses,disps,K=args[0],args[1],args[2]
    ii,jj=args[11].long(),args[12].long();e,_,h,w=args[5].shape
    yy,xx=torch.meshgrid(torch.arange(h,device=disps.device,dtype=disps.dtype),torch.arange(w,device=disps.device,dtype=disps.dtype),indexing='ij')
    fx,fy,cx,cy=K
    rays=torch.stack(((xx-cx)/fx,(yy-cy)/fy,torch.ones_like(xx)),-1)
    inv=matrices[ii].clone()
    inv[:,:3,:3]=matrices[ii,:3,:3].transpose(1,2)
    inv[:,:3,3]=-(inv[:,:3,:3]@matrices[ii,:3,3,None]).squeeze(-1)
    relative=matrices[jj]@inv
    z=torch.einsum('ec,hwc->ehw',relative[:,2,:3],rays)+disps[ii]*relative[:,2,3,None,None]
    valid=z>=.25  # exact gate threshold from frozen projective_transform_kernel
    uba=native_u_weight(args[6][ii],bool(args[26]))
    if bool(args[28]):raise ValueError('This pilot only admits frozen source-only UBA')
    mass=args[5].double()*uba[:,None].double()*valid[:,None]
    if not torch.isfinite(mass).all() or (mass<0).any():raise ValueError('Invalid geometric mass')
    return mass,valid,uba

@torch.no_grad()
def matched_uniform(mass,spatial,ii,tolerance=2e-6):
    if mass.ndim!=4 or spatial.shape!=(mass.shape[0],*mass.shape[2:]) or len(ii)!=len(mass):raise ValueError('Mass shape mismatch')
    if not torch.isfinite(mass).all() or not torch.isfinite(spatial).all() or (mass<0).any() or (spatial<0).any() or (spatial>1).any():raise ValueError('Invalid matching field')
    uniform=torch.ones_like(spatial);rows=[]
    for source in torch.unique(ii).cpu().tolist():
        edges=ii==source
        original=mass[edges].sum();desired=(mass[edges]*spatial[edges,None].double()).sum()
        coefficient=float(desired/original) if float(original)>0 else 1.
        uniform[edges]=coefficient
        actual=(mass[edges]*uniform[edges,None].double()).sum()
        error=abs(float(actual-desired));tol=tolerance*max(float(desired),1.)
        if error>tol:raise RuntimeError('Entry mass match failed')
        rows.append(dict(source=int(source),base_mass=float(original),spatial_mass=float(desired),uniform_mass=float(actual),uniform_coefficient=coefficient,error=error,tolerance=tol))
    return uniform,rows

@torch.no_grad()
def sample_pi3(maps,xy,tracker_hw=(360,640)):
    # Native BA grid origin is stride*x; half-pixel resize, align_corners=False.
    h,w=maps.shape[-2:]
    p=(xy*8+.5)*xy.new_tensor([w/tracker_hw[1],h/tracker_hw[0]])-.5
    grid=2*(p+.5)/xy.new_tensor([w,h])-1
    return F.grid_sample(maps[:,None],grid,mode='bilinear',padding_mode='border',align_corners=False)[:,0]

class Evidence:
    def __init__(self,root,protocol):
        import json,pathlib,hashlib
        self.settings=protocol['leap'];self.chunks={};self.pi3={}
        root=pathlib.Path(root)
        rec=json.loads((root/'predictions/leap/COMPLETE.json').read_text())
        for row in rec['rows']:
            p=root/'predictions/leap'/row['path']
            if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('LEAP hash drift')
            with np.load(p,allow_pickle=False) as z:ch=admit_chunk(z,self.settings)
            for i in range(row['start'],row['end']):self.chunks[i]=(row['start'],ch)
        rec=json.loads((root/'predictions/pi3/COMPLETE.json').read_text())
        for row in rec['rows']:
            raw=row['path'].replace('D:\\','/mnt/d/').replace('D:/','/mnt/d/').replace('\\','/')
            import sys
            if sys.platform=='win32':raw=raw.replace('/mnt/d/','D:/')
            p=pathlib.Path(raw)
            if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Pi3 hash drift')
            with np.load(p,allow_pickle=False) as z:
                if int(z['target_rgb_id'])!=row['rgb_id']:raise ValueError('Pi3 identity drift')
                self.pi3[row['rgb_id']-1658]=torch.from_numpy(z['probability'].copy())
    def leap_gate(self,target,source_stamps,target_stamps):
        arrays=target.detach().permute(0,2,3,1).cpu().numpy();g=[];proof=[]
        for edge,(a,b) in enumerate(zip(source_stamps,target_stamps)):
            aa,ch=self.chunks[a];bb,_=self.chunks[b]
            if aa!=bb:
                gate=np.ones(arrays.shape[1:3],np.float32);row=dict(cross_chunk_neutral=True,admitted_dynamic_tracks=0,target_agreeing_tracks=0,attenuated_cells=0)
            else:gate,row=sparse_pair(ch,a-aa,b-aa,arrays[edge],self.settings)
            g.append(gate);proof.append(dict(source_stamp=a,target_stamp=b,**row))
        return torch.as_tensor(np.stack(g),device=target.device,dtype=target.dtype),proof
    def pi3_gate(self,target,source_stamps,target_stamps):
        _,_,h,w=target.shape
        yy,xx=torch.meshgrid(torch.arange(h,device=target.device),torch.arange(w,device=target.device),indexing='ij')
        xy=torch.stack((xx,yy),-1).float()[None].expand(len(target),-1,-1,-1)
        source=torch.stack([self.pi3[s] for s in source_stamps]).to(target.device)
        dest=torch.stack([self.pi3[s] for s in target_stamps]).to(target.device)
        a=sample_pi3(source,xy);b=sample_pi3(dest,target.permute(0,2,3,1))
        return ((1-a)*(1-b)).clamp_min(.1)
