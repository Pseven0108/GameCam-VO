"""Analytic geometry/counterexample checks before either research GPU stage."""
import os,pathlib,sys
os.environ['CUDA_VISIBLE_DEVICES']='-1'
R=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(R/'candidate/src'))
from dsine_utils import *
import numpy as np,torch
from scipy.spatial.transform import Rotation
from normal_math import normal_fields,angular_factor,sample_full,matched_uniform
checks=[]
def check(name,condition):
    assert bool(condition),name;checks.append(name)
s=plan()['dsine'];h,w=45,80
angles=torch.tensor([0.,10.,20.,30.,180.]);check('frozen angular endpoints',torch.allclose(angular_factor(angles),torch.tensor([1.,1.,.75,.5,.5])))
mat=torch.eye(4).repeat(2,1,1);ts=torch.tensor([0.,1.]);norm=torch.zeros((2,360,640,3));norm[...,2]=1.;smooth=torch.ones((2,360,640),dtype=torch.bool)
yy,xx=torch.meshgrid(torch.arange(h),torch.arange(w),indexing='ij');target=torch.stack([xx,yy]).float()[None]
args=[None]*30;args[1]=torch.ones((2,h,w));args[2]=torch.tensor([40.,40.,40.,22.]);args[4]=target;args[5]=torch.ones_like(target)*.8
args[6]=torch.full((2,h,w),.8);args[11]=torch.tensor([0]);args[12]=torch.tensor([1]);args[26]=True;args[28]=False
def get():return normal_fields(args,mat,ts,norm,smooth,1,s)
d=get();check('stationary planar normal gives identity',torch.equal(d['factor'],torch.ones_like(d['factor'])))
rot=Rotation.from_euler('y',20,degrees=True).as_matrix().astype(np.float32);mat[1,:3,:3]=torch.from_numpy(rot);norm[1]=torch.from_numpy(rot[:,2]).view(1,1,3)
d=get();check('camera-rotation compensation preserves static plane',torch.all(d['factor']==1))
mat[1]=torch.eye(4);d=get();check('20-degree orientation change gives 0.75',torch.allclose(d['factor'],torch.full_like(d['factor'],.75),atol=2e-6))
norm[1]=torch.tensor([1.,0.,0.]);d=get();check('large disagreement bounded at 0.5',torch.all(d['factor']==.5))
smooth[1]=False;d=get();check('target discontinuity transparent',torch.all(d['factor']==1));smooth[1]=True
smooth[0]=False;d=get();check('source discontinuity transparent',torch.all(d['factor']==1));smooth[0]=True
args[4]=target.clone();args[4][:,0]=-1;d=get();check('out-of-bounds targets transparent',torch.all(d['factor']==1));args[4]=target
args[12]=torch.tensor([0]);d=get();check('self edges transparent',torch.all(d['factor']==1));args[12]=torch.tensor([1])
norm[1]=0;d=get();check('zero interpolated normals transparent',torch.all(d['factor']==1));norm[1,...,0]=1
try:normal_fields(args,mat,ts,norm,smooth,0,s)
except AssertionError:checks.append('future cache rejected')
else:raise AssertionError('future cache not rejected')
before=args[6].clone();d=get();check('native U array untouched by evidence calculation',torch.equal(before,args[6]))
mass=torch.rand((3,2,4,5),dtype=torch.float64);a=.5+.5*torch.rand((3,4,5));ii=torch.tensor([0,0,1]);uniform,rows=matched_uniform(mass,a,ii)
check('equal effective mass per source',all(r['error']<=r['tolerance'] for r in rows))
check('uniform coefficient constant within source',torch.all(uniform[:2]==uniform[0,0,0]) and torch.all(uniform[2]==uniform[2,0,0]))
check('uniform range bounded',uniform.min()>=.5 and uniform.max()<=1)
check('zero-mass source transparent',torch.all(matched_uniform(torch.zeros_like(mass),a,ii)[0]==1))
norm[0]=torch.tensor([0.,0.,1.]);norm[0,10,10]=torch.tensor([1.,0.,0.]);norm[0,10,11]=torch.tensor([0.,1.,0.]);
v,ok=sample_full(norm,smooth,torch.tensor([0]),torch.tensor([[[10.5]]]),torch.tensor([[[10.]]]))
check('half-pixel bilinear interpolation and renormalization',torch.allclose(v[0,0,0],torch.tensor([2**-.5,2**-.5,0.]),atol=1e-6))
check('normal sign inversion not hidden by absolute dot',angular_factor(torch.tensor([180.])).item()==.5)
write(R/'results/CPU_TESTS.json',dict(status='PASS',checks=checks,count=len(checks),GT_deserialized=False,CUDA_initialized=torch.cuda.is_initialized()))
print('CPU_ADMISSION_PASS',len(checks),flush=True)
