"""Auxiliary fixed-pose depth+prior-shape update, isolated from native joint BA."""
import json
import numpy as np
import torch
from jdsa_math import bilinear_basis,solve

class AuxiliaryJDSA:
    def __init__(self,kind,geometry,evidence):
        if geometry is None:raise ValueError('Unverified geometry exporter missing')
        self.kind=kind;self.geometry=geometry;self.evidence=evidence
        self.params={};self.last_timestamp=None;self.grid=None
    @torch.no_grad()
    def apply(self,args,stamps,timestamp,strength,call):
        if timestamp is None:raise RuntimeError('Missing current RGB identity')
        sources=torch.unique(torch.cat((torch.arange(args[13],args[14],device=args[11].device),args[11])),sorted=True)
        ids=sources.cpu().tolist();h,w=args[1].shape[-2:]
        if any(s<0 or s>=len(stamps) for s in ids):raise RuntimeError('Invalid source identity')
        p0=args[3][sources].detach().cpu().double().numpy()
        Bs=[];before=[]
        if self.kind=='hi' and self.grid is None:self.grid=bilinear_basis(h,w,(2,2))
        for pos,slot in enumerate(ids):
            stamp=stamps[slot];p=p0[pos].ravel();m=p>0
            if stamp not in self.params:self.params[stamp]=np.array([1.,0.]) if self.kind=='splat' else np.ones(self.grid.shape[1])
            B=np.stack([p,np.ones_like(p)],axis=-1) if self.kind=='splat' else p[:,None]*self.grid
            B[~m]=0;Bs.append(B);before.append(self.params[stamp].copy())
        update=timestamp!=self.last_timestamp;proof=dict(jdsa_active=update,jdsa_reused_alignment=not update)
        if update:
            result=self.geometry.geometry_terms(args[0],args[1],args[2],args[4],args[5],args[6],args[11],args[12],args[13],args[14],bool(args[26]),bool(args[28]))
            Cg,bg,kx=result[:3]
            if not torch.equal(kx,sources):raise RuntimeError('Native geometry source identity mismatch')
            Cg,bg=[x.detach().cpu().double().numpy() for x in (Cg,bg)]
            d=args[1][sources].detach().cpu().double().numpy()
            eta=args[10].reshape(len(ids),h,w).detach().cpu().double().numpy()
            a=strength[sources].detach().cpu().double().numpy()
            proposals=[];accepted=[];new_disps=d.copy();conditions=[];floors=[]
            for pos,slot in enumerate(ids):
                r=solve(Cg[pos],bg[pos],d[pos],p0[pos],eta[pos],a[pos],Bs[pos],before[pos])
                m=p0[pos].ravel()>0;p=r['corrected_prior'];proposal=d[pos].ravel()+r['dz']
                accept=bool(np.isfinite(p).all() and np.isfinite(proposal).all() and (p[m]>0).all())
                proposals.append(r['new_parameters']);accepted.append(accept);conditions.append(r['condition'])
                floors.append(int((proposal<1e-5).sum()) if accept else 0)
                if accept:
                    self.params[stamps[slot]]=r['new_parameters'];new_disps[pos]=np.maximum(proposal,1e-5).reshape(h,w)
            args[1][sources]=torch.as_tensor(new_disps,dtype=args[1].dtype,device=args[1].device)
            dest=self.evidence/f'jdsa_{call:05d}.npz'
            np.savez_compressed(dest,source_slots=ids,source_timestamps=[stamps[s] for s in ids],
                Cg=Cg,bg=bg,disparity_before=d,disparity_after=new_disps,raw_prior=p0,eta=eta,strength=a,
                parameters_before=np.asarray(before),parameters_proposed=np.asarray(proposals),
                parameters_after=np.asarray([self.params[stamps[s]] for s in ids]),accepted=accepted,
                conditions=conditions,clamp_count=floors)
            proof.update(jdsa_sources=len(ids),jdsa_accepted_sources=sum(accepted),jdsa_rejected_sources=len(ids)-sum(accepted),
                jdsa_condition_max=max(conditions),jdsa_clamp_count=sum(floors),jdsa_evidence=str(dest.name))
            self.last_timestamp=timestamp
        corrected=args[3].clone()
        for pos,slot in enumerate(ids):
            p=(Bs[pos]@self.params[stamps[slot]]).reshape(h,w)
            m=p0[pos]>0
            if not np.isfinite(p).all() or (p[m]<=0).any():raise RuntimeError('Invalid persisted prior alignment')
            corrected[slot]=torch.as_tensor(p,dtype=corrected.dtype,device=corrected.device)
        updated=list(args);updated[3]=corrected
        return tuple(updated),proof
