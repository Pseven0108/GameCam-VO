"""Coordinate and native-setter identity admission; no CUDA initialization."""
import os
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
import ast
import copy
import pathlib
import sys
import torch
import numpy as np
from anyup_utils import *
sys.path.insert(0,str(ROOT/'candidate/src'))
from feature_restore import native_grid, install
from ba_observer import u_weight


def native_setter_class():
    # Use the actual source setter and append/setitem implementations on a
    # CPU-only minimal state. Do not duplicate the code under test.
    source = path(SOURCE_WIN)/'src/depth_video.py'
    module = ast.parse(source.read_text())
    c = next(n for n in module.body if isinstance(n,ast.ClassDef) and n.name=='DepthVideo')
    methods = [n for n in c.body if isinstance(n,ast.FunctionDef)
               and n.name in ['__item_setter','__setitem__','append']]
    minimal = ast.Module(body=[ast.ClassDef(name='DepthVideo',bases=[],keywords=[],body=methods,decorator_list=[])],type_ignores=[])
    namespace = dict(torch=torch, F=torch.nn.functional)
    exec(compile(ast.fix_missing_locations(minimal),str(source),'exec'),namespace)
    return namespace['DepthVideo']


def fake_video():
    import contextlib
    import types
    v=native_setter_class()()
    v.counter=types.SimpleNamespace(value=0)
    v.get_lock=contextlib.nullcontext
    v.slice_h=slice(3,361,8);v.slice_w=slice(3,641,8)
    v.timestamp=torch.zeros(6)
    v.images=torch.zeros(6,3,360,640)
    v.poses=torch.zeros(6,7);v.disps=torch.ones(6,45,80)
    v.intrinsics=torch.zeros(6,4)
    v.dino_feats=torch.zeros(6,25,45,3)
    v.dino_feats_resize=torch.zeros(6,3,45,80)
    v.disps_up=torch.zeros(6,360,640)
    v.affine_weights=torch.tensor([.07,-.11,.04,.02])
    v.temp_y_cdot=torch.zeros(6,45,80);v.uncertainties=torch.ones(6,45,80)
    v.enable_affine_transform=True
    return v


def main():
    verify_lock()
    torch.set_num_threads(4)
    checks=[]
    def check(name, condition):
        assert condition, name
        checks.append(name)
    # Closed-form half-pixel coordinates, independently evaluated with NumPy.
    yy=np.clip((np.arange(360)+.5)*25/360-.5,0,24)[3::8]
    xx=np.clip((np.arange(640)+.5)*45/640-.5,0,44)[3::8]
    feature=torch.from_numpy((np.arange(25)[:,None]*100+np.arange(45)[None,:]).astype(np.float32))[...,None]
    grid=native_grid(feature)[0].numpy()
    check('native_half_pixel_coordinate_contract',np.allclose(grid,yy[:,None]*100+xx[None,:],atol=3e-4,rtol=0))
    check('native_grid_shape',grid.shape==(45,80))
    f=torch.arange(25*45*3,dtype=torch.float32).reshape(25,45,3)/3000
    for batched in [False,True]:
        a,b=fake_video(),fake_video()
        values=[f,f+.1]
        install(b,lambda i:native_grid(values[i]))
        if batched:
            item=(torch.tensor([0.,1.]),torch.zeros(2,3,360,640),None,None,None,None,None,None,None,torch.stack(values))
            a[0:2]=item;b[0:2]=item
        else:
            for i,value in enumerate(values):
                item=(i,torch.zeros(3,360,640),None,None,None,None,None,None,None,value)
                a.append(*item);b.append(*item)
        for name in ['timestamp','dino_feats','dino_feats_resize','temp_y_cdot','uncertainties','affine_weights','images']:
            check(f'identity_{"batch" if batched else "single"}_{name}',torch.equal(getattr(a,name),getattr(b,name)))
    check('native_UBA_formula',torch.allclose(u_weight(torch.tensor([.5,.8,1.,2.])),torch.tensor([1.,1.,.1,1/55.])))
    check('no_CUDA_initialized',not torch.cuda.is_initialized())
    # No offline GT is opened anywhere above; only cache hashes are read.
    write(ROOT/'results/CPU_TESTS.json',dict(status='PASS',tests=len(checks),checks=checks,CUDA_initialized=False,GT_deserialized=False))
    print('CPU_ADMISSION_PASS',len(checks),flush=True)


if __name__=='__main__':main()
