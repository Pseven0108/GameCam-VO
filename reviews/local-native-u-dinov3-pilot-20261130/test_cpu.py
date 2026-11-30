"""Check the real native setter, geometry and passthrough observer on CPU."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import ast
import contextlib
import types
import sys
import numpy as np
import torch
from dinov3_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from feature_observer import native_grid,install
from ba_observer import u_weight

def native_class():
    source=path(SOURCE_WIN)/'src/depth_video.py'
    c=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.ClassDef) and n.name=='DepthVideo')
    methods=[n for n in c.body if isinstance(n,ast.FunctionDef) and n.name in ['__item_setter','__setitem__','append']]
    m=ast.Module(body=[ast.ClassDef(name='DepthVideo',bases=[],keywords=[],body=methods,decorator_list=[])],type_ignores=[])
    ns=dict(torch=torch,F=torch.nn.functional)
    exec(compile(ast.fix_missing_locations(m),str(source),'exec'),ns)
    return ns['DepthVideo']

def fake(hw,channels=3):
    v=native_class()();v.counter=types.SimpleNamespace(value=0);v.get_lock=contextlib.nullcontext
    v.slice_h=slice(3,361,8);v.slice_w=slice(3,641,8)
    v.timestamp=torch.zeros(4);v.images=torch.zeros(4,3,360,640)
    v.poses=torch.zeros(4,7);v.disps=torch.ones(4,45,80);v.intrinsics=torch.zeros(4,4)
    v.dino_feats=torch.zeros(4,*hw,channels);v.dino_feats_resize=torch.zeros(4,channels,45,80)
    v.disps_up=torch.zeros(4,360,640);v.affine_weights=torch.tensor([.07,-.11,.04,.02])
    v.temp_y_cdot=torch.zeros(4,45,80);v.uncertainties=torch.ones(4,45,80);v.enable_affine_transform=True
    return v

def main():
    torch.set_num_threads(4);checks=[]
    def check(name,ok):
        assert ok,name
        checks.append(name)
    for h,w in [(25,45),(22,40)]:
        yy=np.clip((np.arange(360)+.5)*h/360-.5,0,h-1)[3::8]
        xx=np.clip((np.arange(640)+.5)*w/640-.5,0,w-1)[3::8]
        f=torch.from_numpy((np.arange(h)[:,None]*100+np.arange(w)[None,:]).astype(np.float32))[...,None]
        check(f'half_pixel_{h}x{w}',np.allclose(native_grid(f)[0].numpy(),yy[:,None]*100+xx[None,:],atol=4e-4,rtol=0))
        f=torch.arange(h*w*3,dtype=torch.float32).reshape(h,w,3)/3000
        for batched in [False,True]:
            a,b=fake((h,w)),fake((h,w))
            folder=ROOT/'results'/f'cpu_setter_{h}_{w}_{batched}'
            install(b,folder,'CPU_IDENTITY')
            values=[f,f+.1]
            if batched:
                item=(torch.tensor([0.,1.]),torch.zeros(2,3,360,640),None,None,None,None,None,None,None,torch.stack(values))
                a[0:2]=item;b[0:2]=item
            else:
                for i,value in enumerate(values):
                    item=(i,torch.zeros(3,360,640),None,None,None,None,None,None,None,value)
                    a.append(*item);b.append(*item)
            for name in ['timestamp','dino_feats','dino_feats_resize','temp_y_cdot','uncertainties','affine_weights','images']:
                check(f'passthrough_{h}_{w}_{batched}_{name}',torch.equal(getattr(a,name),getattr(b,name)))
    check('native_UBA_formula',torch.allclose(u_weight(torch.tensor([.5,.8,1.,2.])),torch.tensor([1.,1.,.1,1/55.])))
    seeds=[]
    for seed in [43,44,45]:
        heads=[]
        for h,w in [(25,45),(25,45),(22,40)]:
            torch.manual_seed(seed)
            torch.zeros(4,h,w,384) # Native zero-allocation does not consume RNG.
            affine=torch.empty(1,385);torch.nn.init.kaiming_normal_(affine[:,:-1],mode='fan_in',nonlinearity='linear');affine[:,-1].zero_()
            heads.append(affine)
        check(f'same_seed_head_{seed}',all(torch.equal(heads[0],v) for v in heads[1:]))
    # Execute owning process_image implementation, rather than copying preprocessing.
    source=path(SOURCE_WIN)/'src/utils/mono_priors/img_feature_extractors.py'
    function=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='process_image')
    ns=dict(torch=torch,F=torch.nn.functional,nn=torch.nn)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[])),str(source),'exec'),ns)
    from torchvision.transforms import Normalize
    image=torch.linspace(0,1,3*360*640).reshape(1,3,360,640)
    normalize=Normalize(mean=[.485,.456,.406],std=[.229,.224,.225])
    result=ns['process_image'](image,16,normalize,'cpu')
    direct=torch.nn.functional.interpolate(normalize(image).float(),size=(352,640),mode='bilinear')
    check('owning_normalize_resize',torch.equal(result,direct) and result.shape==(1,3,352,640))
    check('no_CUDA_initialized',not torch.cuda.is_initialized())
    write(ROOT/'results/CPU_TESTS.json',dict(status='PASS',tests=len(checks),checks=checks,CUDA_initialized=False,GT_deserialized=False))
    print('CPU_ADMISSION_PASS',len(checks),flush=True)

if __name__=='__main__':main()
