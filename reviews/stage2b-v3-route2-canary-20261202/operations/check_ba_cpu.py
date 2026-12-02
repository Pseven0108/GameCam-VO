"""Synthetic tests of masks, gauge geometry, restoration and real native dispatch."""
import ast
import copy
import json
import sys
import types
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import torch
from ba_adapter import ARMS, clean_static, micro_tail_mask, restore_similarity, make_backend, install

HERE = Path(__file__).resolve().parent
CHECKS = []
torch.set_num_threads(2)


def check_masks():
    m=torch.ones(4,16,16);d=m.clone();u=torch.full_like(m,.7)
    u[3].fill_(.9);u[3].flatten()[:100]=.7
    u[0,0,0]=.83;m[0,0,1]=.019;m[0,0,2]=3.
    m[0,0,3]=float('nan');m[0,0,4]=float('inf');m[0,0,5]=5.01
    d[0,0,6]=float('nan');d[0,0,7]=.020
    original=m.clone()
    mask,s=clean_static(m,d,u)
    assert not mask[0,0,:8].any() and not mask[3].any()
    assert mask[1:].sum()==512 and s['frame_ok_raw']==[True,True,True,False]
    assert not s['frame_gate_disabled'] and not s['sequence_static_fallback']
    torch.testing.assert_close(m,original,equal_nan=True)
    CHECKS.append('CleanStatic_excludes_dynamic_sky_invalid_log_conflict_and_occluded_frames')
    m=torch.ones(2,8,8);mask,s=clean_static(m,m,torch.full_like(m,.7))
    assert mask.all() and s['frame_gate_disabled'] and not s['sequence_static_fallback']
    CHECKS.append('fewer_than_three_frames_disables_only_frame_gate')
    m=torch.ones(4,8,8);mask,s=clean_static(m,m*10,torch.full_like(m,.7))
    assert mask.all() and s['sequence_static_fallback']
    CHECKS.append('fewer_than_64_total_agree_pixels_uses_static_nonsky_fallback')
    m=torch.ones(4,4,4);mask,s=clean_static(m,m,torch.full_like(m,.7))
    assert mask.all() and s['frame_gate_disabled'] and s['ns_static_frac']==[0.]*4
    CHECKS.append('nonsky_denominator_below_64_is_zero')
    m=torch.ones(3,8,16);u=torch.full_like(m,.7)
    m[0,0,:4]=torch.tensor([.019999,.020,5.,5.0001]);d=m.clone()
    mask,s=clean_static(m,d,u)
    assert not mask[0,0,0] and not mask[0,0,1] and mask[0,0,2] and not mask[0,0,3]
    # m=.020 qualifies as nonsky; d=.020 fails the strictly greater geometric threshold.
    CHECKS.append('exact_mono_and_geometry_boundaries_are_not_interchanged')
    p1=torch.ones(4,8,16,dtype=torch.bool);m=torch.ones_like(p1,dtype=torch.float)
    d=m.clone();d[0,0,0]=torch.exp(torch.tensor(.41));d[0,0,1]=torch.exp(torch.tensor(.39))
    mask,fallback=micro_tail_mask(p1,m,d)
    assert not mask[0,0,0] and mask[0,0,1] and not fallback
    mask,fallback=micro_tail_mask(p1,m,d*10)
    assert mask.all() and fallback
    CHECKS.append('micro_tail_0_40_refilter_and_64_pixel_fallback')


def video():
    v=SimpleNamespace(mono_disps=torch.ones(6,8,16),disps=torch.ones(6,8,16),
        disps_up=torch.ones(6,16,32),uncertainties=torch.full((6,8,16),.7),
        counter=SimpleNamespace(value=4),poses=torch.zeros(6,7),metric_depth_reg=True,
        get_lock=nullcontext,cfg={'tracking':{'uncertainty_params':{
            'gamma_data':.01,'gamma_depth':.01,'gamma_prior':.03},
            'frontend':{'enable_opt_dyn_mask':True}}})
    v.dirty_calls=[];v.set_dirty=lambda start,end:v.dirty_calls.append((start,end))
    return v


def check_gauge():
    v=video();n=4;v.poses[:n,6]=1.
    v.poses[:n,:3]=torch.tensor([[0.,0.,0.],[.1,.2,-.1],[-.2,0.,.3],[.4,.1,.2]])
    p1=v.disps[:n].clone();v.disps[:n]*=2.;v.disps_up[:n]*=2.
    before_d=v.disps.clone();before_up=v.disps_up.clone();before_t=v.poses[:n,:3].clone()
    # Project one world point into multiple world-to-camera transforms before
    # and after the simultaneous map-depth / camera-translation scale change.
    point=torch.tensor([.2,-.3,2.],dtype=torch.float)
    angles=torch.tensor([0.,.3,-.5,.7]);R=torch.zeros(n,3,3)
    R[:,0,0]=angles.cos();R[:,0,2]=angles.sin();R[:,1,1]=1
    R[:,2,0]=-angles.sin();R[:,2,2]=angles.cos()
    projected=(R@point)+before_t
    ray_before=projected[:,:2]/projected[:,2:]
    out=restore_similarity(v,n,p1,torch.ones_like(p1,dtype=torch.bool))
    assert out['s_restore']==2. and out['gauge_applied']
    torch.testing.assert_close(v.disps[:n],before_d[:n]/2)
    torch.testing.assert_close(v.disps_up[:n],before_up[:n]/2)
    torch.testing.assert_close(v.poses[:n,:3],before_t*2)
    torch.testing.assert_close(v.disps[n:],before_d[n:])
    projected_after=(R@(point*2))+v.poses[:n,:3]
    torch.testing.assert_close(projected_after[:,:2]/projected_after[:,2:],ray_before)
    assert v.dirty_calls==[(0,n)] and torch.equal(v.poses[:n,6],torch.ones(n))
    CHECKS.append('gauge_updates_low_high_disparities_and_w2c_translation_with_projective_invariance')
    for ratio,expected in [(.01,.1),(20.,10.)]:
        v=video();p1=v.disps[:4].clone();v.disps[:4]*=ratio
        out=restore_similarity(v,4,p1,torch.ones_like(p1,dtype=torch.bool))
        assert abs(out['s_restore']-expected)<1e-7
    v=video();before=v.disps.clone()
    out=restore_similarity(v,4,v.disps[:4].clone(),torch.zeros_like(v.disps[:4],dtype=torch.bool))
    assert not out['gauge_applied'] and torch.equal(v.disps,before) and not v.dirty_calls
    CHECKS.append('gauge_scale_clamp_and_sparse_support_skip')


def native_ba():
    path=HERE/'source_reference/src/depth_video.py'
    if not path.exists():
        path=Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source/src/depth_video.py')
    tree=ast.parse(path.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='DepthVideo')
    method=copy.deepcopy(next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='ba'))
    method.decorator_list=[]
    captures=[]
    def cuda(*args,**kwargs):
        captures.append(dict(gamma=args[20],gamma_prior=args[19],prior=args[3].clone(),
            prior_ptr=args[3].data_ptr(),update_u=args[25],use_u=args[26],motion_only=args[23]))
    ns=dict(torch=torch,droid_backends=SimpleNamespace(ba=cuda))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method],type_ignores=[])),str(path),'exec'),ns)
    return ns['ba'],captures


def native_video():
    v=video();v.ht=64;v.wd=128;v.down_scale=8
    v.uncertainty_aware=True
    v.intrinsics=torch.ones(6,4);v.zeros=torch.zeros_like(v.disps)
    v.temp_y_cdot=None;v.dino_feats_resize=None;v.affine_weights=torch.zeros(1)
    v.enable_affine_transform=True;v.enable_bidirectional_uncer=False;v.debug=False
    return v


def check_install_and_dispatch():
    # Inject only import dependencies. install must leave both the native
    # DepthVideo.ba and CUDA entry point identical, not wrap them as v2 did.
    native,captures=native_ba()
    module_names=['src','src.slam','src.backend','src.depth_video','src.utils',
                  'src.utils.Printer','droid_backends']
    old={n:sys.modules.get(n) for n in module_names}
    modules={n:types.ModuleType(n) for n in module_names}
    class FakeSLAM: backend=object()
    class FakeDV: ba=native
    modules['src.slam'].SLAM=FakeSLAM;modules['src.backend'].Backend=object
    modules['src.depth_video'].DepthVideo=FakeDV
    modules['src.utils.Printer'].FontColor=SimpleNamespace(TRACKER=None)
    cuda_marker=object();modules['droid_backends'].ba=cuda_marker
    sys.modules.update(modules)
    try:
        for arm in ARMS:
            install(arm,{},lambda *a:None)
            assert FakeDV.ba is native and modules['droid_backends'].ba is cuda_marker
            v=native_video();v.mono_disps[0,0,:3]=torch.tensor([.01,8.,float('nan')])
            original=v.mono_disps.clone();ptr=v.mono_disps.data_ptr()
            # Every online/initialization/filler call uses the unwrapped
            # AST-extracted upstream method, preserving invalid prior entries.
            for phase,motion in [('INITIALIZATION_FIRST_STAGE',False),
                ('INITIALIZATION_SECOND_STAGE',False),('FRONTEND_MAIN_LOOP_LOCAL_BA',False),
                ('TRAJECTORY_FILLER',True)]:
                v.disps.fill_(100.)
                native(v,torch.zeros(4,8,16,2),torch.ones(4,8,16,2),torch.ones(4,8,16),
                       torch.arange(4),torch.arange(4),t1=4,motion_only=motion,
                       enable_udba=True,enable_update_uncer=not motion)
                c=captures[-1]
                assert c['prior_ptr']==ptr and c['gamma']==.01 and c['gamma_prior']==.03
                assert c['motion_only']==motion and c['use_u'] and v.disps.max()==100.
                torch.testing.assert_close(c['prior'],original,equal_nan=True)
            assert not hasattr(v,'_kf_fe_steps')
    finally:
        for name,value in old.items():
            if value is None:sys.modules.pop(name,None)
            else:sys.modules[name]=value
    CHECKS.append('install_changes_only_SLAM_backend_no_online_initialization_or_filler_solver_changes')
    CHECKS.append('actual_upstream_online_dispatch_keeps_prior_pointer_values_gammas_U_and_native_clamp')


def check_backend():
    native,captures=native_ba()
    for arm in ARMS:
        for base in [.01,.001,.0007,.00002]:
            for old_metric in [True,False]:
                for failure in [None,1,2]:
                    v=native_video();v.metric_depth_reg=old_metric
                    v.cfg['tracking']['uncertainty_params']['gamma_depth']=base
                    original=v.mono_disps.clone();prior_obj=v.mono_disps
                    context={'phase':'FINAL_GLOBAL_BA','route2_stats':'previous'};logs=[];dense=[]
                    class FakeBackend:
                        def __init__(self,*args): pass
                        def dense_ba(self,count,**kwargs):
                            final_pass=context['final_pass']
                            dense.append((count,kwargs,v.metric_depth_reg))
                            assert kwargs['enable_udba'] and 'enable_update_uncer' not in kwargs
                            if final_pass==2:assert kwargs['save_edges_weights'] is False
                            if failure==final_pass:raise ValueError('injected failure')
                            for _ in range(count):
                                native(v,torch.zeros(4,8,16,2),torch.ones(4,8,16,2),
                                    torch.ones(4,8,16),torch.arange(4),torch.arange(4),
                                    t0=1,t1=4,enable_udba=True)
                    wrapper=make_backend(FakeBackend,lambda:None,None,arm,context,
                                         lambda name,row:logs.append((name,row)))
                    slam=SimpleNamespace(video=v,cfg=v.cfg,droid_net=None,
                        printer=SimpleNamespace(print=lambda *a:None))
                    start=len(captures)
                    try:wrapper(slam)
                    except ValueError:assert failure is not None
                    else:
                        assert failure is None
                        calls=captures[start:]
                        g2=0.0 if arm==ARMS[0] else min(base,.00008)
                        assert [c['gamma'] for c in calls]==[min(base,.001)]*7+[g2]*12
                        assert [x[0] for x in dense]==[7,12]
                        assert dense[0][2] and dense[1][2]==(arm==ARMS[1])
                        assert all(c['gamma_prior']==.03 and c['use_u'] and not c['update_u'] for c in calls)
                        assert all(c['prior_ptr']!=prior_obj.data_ptr() for c in calls[:7])
                        if arm==ARMS[0]:assert all(not c['prior'].any() for c in calls[7:])
                        else:assert all(c['prior_ptr']!=prior_obj.data_ptr() for c in calls[7:])
                    assert v.mono_disps is prior_obj
                    torch.testing.assert_close(v.mono_disps,original,equal_nan=True)
                    assert v.cfg['tracking']['uncertainty_params']['gamma_depth']==base
                    assert v.metric_depth_reg is old_metric
                    assert context=={'phase':'FINAL_GLOBAL_BA','route2_stats':'previous'}
                    assert logs[-1][1]['event']=='FINAL_RESTORED'
    CHECKS.append('frozen_CUDA_dispatch_exact_7_pass1_then_12_prior_free_or_micro_tail_calls')
    CHECKS.append('native_U_and_prior_regularization_unchanged_and_small_base_gamma_clipped')
    CHECKS.append('finally_restores_prior_storage_values_gamma_metric_and_context_after_either_pass_failure')


if __name__=='__main__':
    assert not torch.cuda.is_initialized()
    check_masks();check_gauge();check_install_and_dispatch();check_backend()
    assert not torch.cuda.is_initialized()
    data=dict(status='PASS',count=len(CHECKS),checks=CHECKS,device='cpu',
              torch=torch.__version__,CUDA_initialized=False,GT_access=False,
              integration='AST-extracted frozen DepthVideo.ba reaches actual CUDA argument layout')
    (HERE/'CPU_BA_CHECKS.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    print('CPU_BA_CHECKS_PASS',len(CHECKS),flush=True)
