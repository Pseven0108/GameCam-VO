"""Synthetic CPU checks of masks, native argument plumbing and backend hooks."""
import copy
import json
from contextlib import nullcontext
from types import SimpleNamespace
import torch
from ba_adapter import filter_prior, make_hooks
from control import HERE, write

checks = []


def passed(name):
    checks.append(name)


def tensors(n=3, h=8, w=8):
    m = torch.ones(n,h,w)
    d = m.clone()
    u = torch.full_like(m, .7)
    weights = torch.full((n,2,h,w), .5)
    return m,d,u,weights,torch.arange(n)


def main():
    m,d,u,w,inv = tensors()
    m[0,0,:4] = torch.tensor([0.,-1.,6.,float('nan')])
    d[0,1,0] = .01
    before=m.clone()
    eff,s=filter_prior(m,d,u,w,inv,[0,1,0],True,True,False,{})
    assert torch.equal(eff[0,0,:4],torch.zeros(4)) and eff[0,1,0]==1
    torch.testing.assert_close(m,before,equal_nan=True)
    assert not s['conflict'].any()
    passed('warmup_only_physical_filter_and_no_prior_mutation')

    m,d,u,w,inv=tensors();d[0,0,0]=.5;d[0,0,1]=.02;m[0,0,1]=.031
    d[0,0,2]=.5;u[0,0,2]=2.;w[0,:,0,3]=0.;d[0,0,3]=.5
    eff,s=filter_prior(m,d,u,w,inv,[2,2,2],True,True,False,{})
    assert eff[0,0,0]==0 and eff[0,0,1]==0
    assert eff[0,0,2]==1 and eff[0,0,3]==1
    assert s['w_uncer'][0,0,2]<.1
    passed('settled_log_conflict_sky_rule_and_dynamic_lowflow_retention')

    m,d,u,w,inv=tensors(2);d.fill_(.01)
    eff,s=filter_prior(m,d,u,w,inv,[3,3],True,True,False,{})
    assert torch.equal(eff,m)
    passed('fewer_than_three_frames_skips_conflict')

    m,d,u,w,inv=tensors(12);d.fill_(2.)
    eff,s=filter_prior(m,d,u,w,inv,[2]*12,True,True,True,{})
    torch.testing.assert_close(s['scales'],torch.full((12,),2.**.8))
    assert s['scale_success'].all() and (s['scale_inliers']==64).all()
    passed('tether_two_to_power_point_eight_with_64_inliers')
    eff,s=filter_prior(m[:,:,:7],d[:,:,:7],u[:,:,:7],w[:,:,:,:7],inv,[2]*12,True,True,True,{'last_scale':1.3})
    assert torch.equal(s['scales'],torch.ones(12))
    passed('settled_tether_under64_falls_back_to_one')
    eff,s=filter_prior(m,d,u,w,inv,[0]*12,True,True,True,{'last_scale':1.3})
    torch.testing.assert_close(s['scales'],torch.full((12,),1.3))
    passed('new_keyframes_inherit_latest_valid_scale')

    captured=[];logs=[];holder={}
    def cuda(*a,**k):
        captured.append(a)
        a[1][0,0,0]=100.
        return 'native-return'
    def native(self,target,weight,eta,ii,jj,t0=1,t1=None,iters=2,lm=1e-4,ep=.1,gamma=.02,tao=.1,lr=.01,weight_decay=.0002,motion_only=False,enable_update_uncer=False,enable_udba=False,visualization_stage=False):
        p=self.cfg['tracking']['uncertainty_params']
        holder['dispatch'](self.poses,self.disps,self.intrinsics[0],self.mono_disps if self.metric_depth_reg else self.zeros,target,weight,self.uncertainties,None,None,None,eta,ii,jj,t0,t1,iters,lm,ep,p['gamma_data'],p['gamma_prior'],p['gamma_depth'],lr,weight_decay,motion_only,False,enable_update_uncer,enable_udba,False,False,False)
        self.disps.clamp_(min=1e-5)
        return 'native-return'
    v=SimpleNamespace(mono_disps=torch.ones(8,8,8),mono_disps_up=torch.ones(8,64,64),
        disps=torch.ones(8,8,8),timestamp=torch.arange(8).float()*10,
        poses=torch.zeros(8,7),intrinsics=torch.ones(8,4),zeros=torch.zeros(8,8,8),
        uncertainties=torch.full((8,8,8),.7),uncertainty_aware=True,
        metric_depth_reg=True,counter=SimpleNamespace(value=3),
        cfg={'tracking':{'uncertainty_params':{'gamma_data':.01,'gamma_depth':.01,'gamma_prior':.03},'frontend':{'enable_opt_dyn_mask':True}}})
    ba,dispatch,backend=make_hooks(native,cuda,None,lambda:None,None,
        'R2_DA3_PixelFinal',{},lambda n,r:logs.append((n,r)))
    holder['dispatch']=dispatch
    m0=v.mono_disps.clone();up0=v.mono_disps_up.clone()
    args=(v,torch.zeros(3,2,8,8),torch.ones(3,2,8,8),torch.ones(3,8,8),torch.arange(3),torch.arange(3))
    assert ba(*args,t0=1,t1=3,enable_udba=True,enable_update_uncer=True)=='native-return'
    assert captured[-1][3].shape==v.mono_disps.shape
    assert captured[-1][3].data_ptr()!=v.mono_disps.data_ptr()
    assert captured[-1][19]==.03 and captured[-1][20]==.01
    assert captured[-1][25] is True and captured[-1][26] is True
    assert v.disps[0,0,0]==50.
    assert torch.equal(m0,v.mono_disps) and torch.equal(up0,v.mono_disps_up)
    passed('native_cuda_full_buffer_distinct_prior_U_W_gamma_and_clamp')
    before_steps=copy.deepcopy(v._kf_ba_steps);before_logs=len(logs)
    ba(*args,t0=1,t1=3,motion_only=True)
    assert captured[-1][3].data_ptr()==v.mono_disps.data_ptr()
    assert captured[-1][23] is True
    assert v._kf_ba_steps==before_steps and len(logs)==before_logs
    assert v.disps[0,0,0]==100.
    passed('motion_only_exact_native_dispatch_no_extra_clamp_stats_or_steps')
    v.timestamp[:3]=torch.tensor([0.,20.,30.])
    ba(*args,t0=1,t1=3)
    assert v._kf_ba_steps[20.]==2 and v._kf_ba_steps[30.]==1
    passed('timestamp_keyed_history_survives_slot_deletion')

    class FakeBackend:
        fail=False
        def __init__(self,*args):pass
        def dense_ba(self,count,**kw):
            assert v.metric_depth_reg and v.cfg['tracking']['uncertainty_params']['gamma_depth']==min(config_gamma,.002)
            assert kw['enable_udba'] is True
            dense.append(count)
            if self.fail:raise ValueError('synthetic backend failure')
    slam=SimpleNamespace(video=v,cfg=v.cfg,droid_net=None,printer=SimpleNamespace(print=lambda *a:None))
    for config_gamma in [.01,.001]:
        v.cfg['tracking']['uncertainty_params']['gamma_depth']=config_gamma
        dense=[]
        _,_,backend=make_hooks(native,cuda,FakeBackend,lambda:None,None,'R2_DA3_PixelFinal',{},lambda n,r:logs.append((n,r)))
        backend(slam)
        assert dense==[7,12] and v.metric_depth_reg
        assert v.cfg['tracking']['uncertainty_params']['gamma_depth']==config_gamma
    passed('final_backend_prior_on_soft_gamma_exact7_12_and_restore')
    FakeBackend.fail=True
    try:backend(slam)
    except ValueError:pass
    else:raise AssertionError('Expected injected error')
    assert v.metric_depth_reg and v.cfg['tracking']['uncertainty_params']['gamma_depth']==config_gamma
    passed('backend_gamma_restored_even_on_failure')
    write(HERE/'CPU_BA_CHECKS.json',dict(status='PASS',checks=checks,count=len(checks),device='cpu',torch=torch.__version__,GT_access=False))
    print('CPU_BA_CHECKS_PASS',len(checks),flush=True)


if __name__=='__main__':main()
