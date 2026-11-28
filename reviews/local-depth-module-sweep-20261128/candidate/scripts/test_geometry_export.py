"""Synthetic native-kernel check against independent float64 projective maths."""
import importlib.util,json,pathlib,hashlib
import numpy as np
from scipy.spatial.transform import Rotation
from runtime_local import ROOT,TASK,sha,write
import torch

def reference(poses,disps,K,target,weight,U,ii,jj,udba,bidirectional):
    H,W=disps.shape[-2:];fx,fy,cx,cy=K
    yy,xx=np.meshgrid(np.arange(H),np.arange(W),indexing='ij')
    rays=np.stack([(xx-cx)/fx,(yy-cy)/fy,np.ones((H,W))],-1)
    Cs=[];bs=[]
    def gate(x):return np.clip(1/np.maximum(45*x-35,.1),0,1)
    for edge,(i,j) in enumerate(zip(ii,jj)):
        if i==j:R=np.eye(3);t=np.array([-.1,0,0])
        else:
            Ri,Rj=Rotation.from_quat(poses[[i,j],3:]).as_matrix();R=Rj@Ri.T;t=poses[j,:3]-R@poses[i,:3]
        X=rays@R.T+disps[i,...,None]*t
        z=X[...,2];valid=z>=.25;iz=np.where(valid,1/z,0)
        pred=np.stack([fx*X[...,0]*iz+cx,fy*X[...,1]*iz+cy])
        J=np.stack([fx*(t[0]*iz-t[2]*X[...,0]*iz**2),fy*(t[1]*iz-t[2]*X[...,1]*iz**2)])
        weights=.001*weight[edge]*valid
        if udba:
            weights*=gate(U[i])
            if bidirectional:
                x,y=target[edge];inside=(x>=0)&(x<=W-1)&(y>=0)&(y<=H-1)
                xc,yc=np.clip(x,0,W-1),np.clip(y,0,H-1)
                x0,y0=np.floor(xc).astype(int),np.floor(yc).astype(int);x1=np.minimum(x0+1,W-1);y1=np.minimum(y0+1,H-1)
                dx,dy=xc-x0,yc-y0
                interp=U[j,y0,x0]*(1-dx)*(1-dy)+U[j,y0,x1]*dx*(1-dy)+U[j,y1,x0]*(1-dx)*dy+U[j,y1,x1]*dx*dy
                weights*=np.where(inside,gate(interp),1)
        Cs.append((weights*J**2).sum(0).ravel());bs.append((weights*J*(target[edge]-pred)).sum(0).ravel())
    return np.stack(Cs),np.stack(bs)

def main():
    report=TASK/'reports/GEOMETRY_NUMERICAL_TEST.json'
    if report.exists():raise FileExistsError(report)
    p=ROOT/'toolchain/build/geometry_sm120_001/local_module_geometry_c3414af6.so'
    spec=importlib.util.spec_from_file_location('local_module_geometry_c3414af6',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    rng=np.random.default_rng(4321);h,w=8,12;n=3
    poses=np.concatenate([rng.normal(0,.15,(n,3)),Rotation.from_rotvec(rng.normal(0,.15,(n,3))).as_quat()],1).astype(np.float32)
    disp=rng.uniform(.2,1.5,(n,h,w)).astype(np.float32);K=np.array([9.,9.,5.5,3.5],np.float32)
    U=rng.uniform(.7,1.05,(n,h,w)).astype(np.float32);ii=np.array([0,1,2,1],np.int64);jj=np.array([1,2,0,1],np.int64)
    target=rng.uniform(-.5,10,(4,2,h,w)).astype(np.float32);weight=rng.uniform(.1,1,(4,2,h,w)).astype(np.float32)
    inputs=[torch.as_tensor(x,device='cuda').contiguous() for x in [poses,disp,K,target,weight,U,ii,jj]]
    before=[x.cpu().numpy().copy() for x in inputs];rows=[]
    for udba,bidir in [(False,False),(True,False),(True,True)]:
        output=m.geometry_terms(*inputs,1,3,udba,bidir);torch.cuda.synchronize()
        cg,bg,kx,Ce,be=[x.cpu().numpy() for x in output]
        expectedC,expectedb=reference(*[x.astype(np.float64) if x.dtype!=np.int64 else x for x in [poses,disp,K,target,weight,U,ii,jj]],udba,bidir)
        for name,actual,expected in [('Cii',Ce,expectedC),('wi',be,expectedb),('Cg',cg,np.stack([expectedC[ii==k].sum(0) for k in kx])),('bg',bg,np.stack([expectedb[ii==k].sum(0) for k in kx]))]:
            ok=bool(np.allclose(actual,expected,atol=1e-6,rtol=1e-4));rows.append(dict(udba=udba,bidirectional=bidir,field=name,max_abs=float(np.abs(actual-expected).max()),passed=ok))
            if not ok:raise RuntimeError('Geometry export disagrees with independent projection: '+name)
    unchanged=all(np.array_equal(x.cpu().numpy(),a) for x,a in zip(inputs,before))
    if not unchanged:raise RuntimeError('Geometry export mutated input')
    write(report,dict(status='PASS',checks=len(rows),input_unchanged=unchanged,atol=1e-6,rtol=1e-4,comparisons=rows,module_sha256=sha(p)))
    print('GEOMETRY_NUMERICAL_TEST_PASS',len(rows),flush=True)
if __name__=='__main__':main()
