"""Independent CPU mathematical admission before any new GPU execution."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import sys,compileall
from dcs_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
import numpy as np,torch
from scipy.spatial.transform import Rotation
from dcs_math import projection,factor_from_squared,matched_uniform,native_u_weight

def numpy_projection(mats,disps,K,ii,jj):
    h,w=disps.shape[-2:];yy,xx=np.mgrid[:h,:w];fx,fy,cx,cy=K
    rays=np.stack(((xx-cx)/fx,(yy-cy)/fy,np.ones_like(xx)),-1);coords=[];valid=[]
    for i,j in zip(ii,jj):
        transform=mats[j]@np.linalg.inv(mats[i])
        if i==j:transform=np.eye(4);transform[0,3]=-.1
        points=rays@transform[:3,:3].T+disps[i,...,None]*transform[:3,3]
        v=points[...,2]>=.25;invz=np.zeros((h,w));np.divide(1.,points[...,2],out=invz,where=v)
        coords.append(np.stack((fx*points[...,0]*invz+cx,fy*points[...,1]*invz+cy)))
        valid.append(v)
    return np.asarray(coords),np.asarray(valid)

def main():
    verify_lock();checks=[]
    def check(name,condition):
        assert bool(condition),name
        checks.append(name)
    q=torch.tensor([0.,.01,1.,4.,9.,100.],dtype=torch.float64);a=factor_from_squared(q,torch.ones_like(q,dtype=torch.bool))
    check('DCS native neutral region',torch.equal(a[:3],torch.ones(3,dtype=a.dtype)))
    check('DCS squared information at norm2',abs(float(a[3])-.16)<1e-14)
    check('DCS lower bound',torch.equal(a[-2:],torch.full((2,),.1,dtype=a.dtype)))
    check('DCS monotonic influence',(a[1:]<=a[:-1]).all())
    check('Invalid native projection is neutral',(factor_from_squared(q,torch.zeros_like(q,dtype=torch.bool))==1).all())
    for bad in [torch.tensor([float('nan')]),torch.tensor([-1.])]:
        try:factor_from_squared(bad,torch.ones_like(bad,dtype=torch.bool))
        except ValueError:checks.append('Reject invalid DCS input')
        else:raise AssertionError('Invalid DCS input accepted')
    mats=np.tile(np.eye(4),(4,1,1));mats[:,:3,:3]=Rotation.from_rotvec([[0,0,0],[.03,-.05,.08],[-.1,.02,.03],[.05,.02,-.04]]).as_matrix()
    mats[:,:3,3]=[[0,0,0],[.1,.05,-.2],[-.2,.1,-1.],[.05,-.2,.03]]
    disps=np.random.default_rng(43).uniform(.1,2,(4,7,9));K=np.array([40.,41.,4.,3.]);ii=np.array([0,1,0,2,3]);jj=np.array([1,0,2,2,3])
    c,v=projection(*[torch.as_tensor(x) for x in [mats,disps,K,ii,jj]])
    nc,nv=numpy_projection(mats,disps,K,ii,jj)
    check('Independent numpy projection agreement',np.allclose(c.numpy(),nc,atol=1e-11,rtol=1e-11))
    check('Native homogeneous validity exact',np.array_equal(v.numpy(),nv))
    check('Self-edge stereo x offset',np.allclose(c[3,0].numpy(),np.mgrid[:7,:9][1]-.1*K[0]*disps[2],atol=1e-11))
    check('Self-edge y identity',np.allclose(c[4,1].numpy(),np.mgrid[:7,:9][0],atol=1e-11))
    check('Exercise invalid projection',np.any(~nv))
    check('Exercise out-of-image valid geometry',bool(((c[:,0]<0)&v).any()))
    gen=torch.Generator().manual_seed(43);mass=torch.rand((5,2,7,9),generator=gen,dtype=torch.float64);mass[4]=0
    spatial=torch.rand((5,7,9),generator=gen).clamp_min(.1);ids=torch.tensor([0,1,0,2,3]);uniform,rows=matched_uniform(mass,spatial,ids)
    for r in rows:check('Per-source mass matching '+str(r['source']),r['error']<=r['tolerance'])
    check('Zero mass neutral uniform factor',bool((uniform[4]==1).all()))
    check('Uniform has no spatial variation',all(bool((uniform[ids==i]==uniform[ids==i].flatten()[0]).all()) for i in ids.unique()))
    neutral,_=matched_uniform(mass,torch.ones_like(spatial),ids)
    check('All-one factors passthrough',bool((neutral==1).all()))
    check('Native U not applied twice',np.allclose(native_u_weight(torch.tensor([.4,.8,1.])).numpy(),np.clip(1/np.maximum(45*np.array([.4,.8,1.])-35,.1),0,1),atol=2e-7))
    run=(ROOT/'candidate/scripts/run_arm.py').read_text()
    check('No history or candidate feature substitutions','History' not in run and 'DINOV3_U' not in run and 'ANYUP_U' not in run)
    check('No GT reader in inference','offline_gt' not in run and 'gt_c2w' not in run)
    for f in ROOT.rglob('*.py'):compile(f.read_text(encoding='utf-8'),str(f),'exec')
    check('All local scripts compile',True)
    check('CPU CUDA disabled',not torch.cuda.is_initialized() and not torch.cuda.is_available())
    write(ROOT/'results/CPU_TESTS.json',dict(status='PASS',checks=checks,count=len(checks),CUDA_initialized=False,GT_deserialized=False))
    print('CPU_ADMISSION_PASS',len(checks))
if __name__=='__main__':main()
