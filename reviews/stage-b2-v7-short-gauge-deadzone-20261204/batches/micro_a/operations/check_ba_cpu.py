"""Synthetic tests of masks, gauge geometry, restoration and real native dispatch."""
import ast
import copy
import json
import sys
import types
import math
import os
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
import torch
from ba_adapter import ARMS, SCHEDULES, clean_static, filter_reliable_anchors, restore_similarity, effective_gauge_deadzone, make_backend, install, masked_strength, consensus_pass1_gamma
from final_telemetry import FinalKernelObserver
from protocol import (CLEAN_SHORT_BUDGET_TARGET, CLEAN_SHORT_BUDGET_MAX,
                      CLEAN_SHORT_MIN_MULTIPLIER, SOFT_ARMS, SOFT_GENTLE, USE_SHORT_UNIT_FIELD)
import online_prior

HERE = Path(__file__).resolve().parent
CHECKS = []
torch.set_num_threads(2)


def check_masks():
    m=torch.ones(4,16,16);d=m.clone();u=torch.full_like(m,.7)
    u[3].fill_(.9);u[3].flatten()[:100]=.7
    u[0,0,0]=.83;m[0,0,1]=.019;m[0,0,2]=4.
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
    m=torch.ones(4,8,16);d=m.clone();u=torch.full_like(m,.7)
    d[0,0,:4]=torch.exp(torch.tensor([.60,1.24,1.25,1.26]))
    mask,stats=clean_static(m,d,u)
    assert mask[0,0,0] and mask[0,0,1] and not mask[0,0,3]
    assert stats['agree_log_thresh']==1.25
    CHECKS.append('v4_agree_threshold_1_25_recovers_0_60_and_1_24_rejects_1_26')



def check_weighted_masks():
    base = torch.ones(8,16,16,dtype=torch.bool)
    strength = torch.linspace(0.,1.,256).reshape(1,16,16).repeat(8,1,1)
    depth = torch.linspace(4.,1.,256).reshape(1,16,16).repeat(8,1,1)
    top, stats = filter_reliable_anchors(base,strength,depth.reciprocal())
    assert stats['filter_mode']=='top25' and int(top.sum())==8*64
    assert stats['pass1_z_med_filtered']<stats['pass1_z_med_cs_raw']
    assert not (top & ~base).any() and not top[:,:12].any()
    CHECKS.append('Top25_per_frame_selects_exact_25_percent_for_unique_ranks_and_logs_depth')

    fewer=base[:2]
    mask,stats=filter_reliable_anchors(fewer,strength[:2],depth[:2].reciprocal())
    assert stats['filter_mode']=='top50' and stats['pass1_px_top25']==128
    assert stats['pass1_px_top50']==256 and int(mask.sum())==256
    CHECKS.append('fewer_than_256_top25_anchors_falls_back_to_top50')
    sparse=torch.zeros_like(base[:2]);sparse[0].flatten()[:20]=True
    sparse[1].flatten()[:15]=True
    keep,stats=filter_reliable_anchors(sparse,strength[:2],depth[:2].reciprocal())
    assert stats['filter_mode']=='cs_raw_fallback' and torch.equal(keep,sparse)
    assert stats['pass1_px_top25']==5 and stats['pass1_px_top50']==10 and stats['eligible_frames']==1
    empty,stats=filter_reliable_anchors(torch.zeros_like(fewer),strength[:2],depth[:2].reciprocal())
    assert not empty.any() and stats['pass1_z_med_filtered'] is None
    CHECKS.append('top50_below_64_restores_CS_and_frames_below_16_do_not_vote')
    ties,stats=filter_reliable_anchors(base,torch.ones_like(strength),depth.reciprocal())
    assert ties.all() and stats['filter_mode']=='top25'
    for invalid in (float('nan'),float('inf'),-1.,2.):
        broken=strength.clone();broken[0,0,0]=invalid
        try:
            filter_reliable_anchors(base,broken,depth.reciprocal())
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid confidence must never reach Final BA')
    top50, stats = filter_reliable_anchors(base, strength, depth.reciprocal(), top50=True)
    assert stats['filter_mode'] == 'top50' and top50.sum() == 8*128
    assert not (top50 & ~base).any()
    for mask in (base, top50):
        template = torch.zeros((base.shape[0]+2, *base.shape[1:]))
        weight = masked_strength(template, strength, mask)
        assert torch.equal(weight[:len(base)][mask], strength[mask])
        assert not weight[:len(base)][~base].any() and not weight[len(base):].any()
        assert torch.isfinite(weight).all() and (weight >= 0).all() and (weight <= 1).all()
    CHECKS.append('ties_are_inclusive_and_nonfinite_or_out_of_range_weights_are_rejected')
    CHECKS.append('top50_and_soft_strength_exactly_zero_outside_clean_static_and_inactive_slots')


def video():
    v=SimpleNamespace(mono_disps=torch.ones(6,8,16),disps=torch.ones(6,8,16),
        disps_up=torch.ones(6,16,32),uncertainties=torch.full((6,8,16),.7),
        counter=SimpleNamespace(value=4),poses=torch.zeros(6,7),timestamp=torch.tensor([3.,6.,9.,12.,-1.,-1.]),metric_depth_reg=True,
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
    out=restore_similarity(v,n,p1,torch.ones_like(p1,dtype=torch.bool),torch.ones_like(p1,dtype=torch.bool))
    assert out['s_restore']==2. and out['gauge_applied']
    torch.testing.assert_close(v.disps[:n],before_d[:n]/2)
    torch.testing.assert_close(v.disps_up[:n],before_up[:n]/2)
    torch.testing.assert_close(v.poses[:n,:3],before_t*2)
    torch.testing.assert_close(v.disps[n:],before_d[n:])
    projected_after=(R@(point*2))+v.poses[:n,:3]
    torch.testing.assert_close(projected_after[:,:2]/projected_after[:,2:],ray_before)
    assert v.dirty_calls==[(0,n)] and torch.equal(v.poses[:n,6],torch.ones(n))
    CHECKS.append('gauge_updates_low_high_disparities_and_w2c_translation_with_projective_invariance')
    for ratio,expected in [(.01,.05),(30.,20.)]:
        v=video();p1=v.disps[:4].clone();v.disps[:4]*=ratio
        out=restore_similarity(v,4,p1,torch.ones_like(p1,dtype=torch.bool),torch.ones_like(p1,dtype=torch.bool))
        assert abs(out['s_restore']-expected)<1e-7
    v=video();before=v.disps.clone()
    out=restore_similarity(v,4,v.disps[:4].clone(),torch.zeros_like(v.disps[:4],dtype=torch.bool),torch.ones_like(v.disps[:4],dtype=torch.bool))
    assert not out['gauge_applied'] and torch.equal(v.disps,before) and not v.dirty_calls
    CHECKS.append('gauge_scale_clamp_and_sparse_support_skip')
    for ratio, skip in [(.990,True),(1.029,False),(.905,False)]:
        v=video()
        n=4
        v.poses.copy_(torch.randn(v.poses.shape))
        p1=v.disps[:n].clone()
        v.disps[:n]*=ratio
        v.disps_up[:n]*=ratio
        before=[x.clone() for x in (v.disps,v.disps_up,v.poses)]
        out=restore_similarity(v,n,p1,torch.ones_like(p1,dtype=torch.bool),torch.ones_like(p1,dtype=torch.bool))
        assert out['deadzone_skipped'] is skip and out['gauge_applied'] is (not skip)
        assert math.isclose(out['s_restore_raw'],ratio,rel_tol=1e-6)
        if skip:
            assert out['applied_scale']==1. and not v.dirty_calls
            assert all(torch.equal(x, y) for x,y in zip((v.disps,v.disps_up,v.poses),before))
        else:
            assert v.dirty_calls==[(0,n)]
            scale=out['applied_scale']
            assert scale==out['s_restore']
            torch.testing.assert_close(v.disps[:n],before[0][:n]/scale)
            torch.testing.assert_close(v.disps_up[:n],before[1][:n]/scale)
            torch.testing.assert_close(v.poses[:n,:3],before[2][:n,:3]*scale)
    CHECKS.append('symmetric_log_deadzone_bitwise_skip_and_both_scale_directions')


def check_consensus():
    for t25,cs,source,applied in [
        (1.04,1.01,'top25',1.04),
        (.73,.94,'clean_static_consensus_fallback',.94),
        (.73,1.01,'clean_static_consensus_fallback',1.),
        (.99,1.01,'top25',1.),
    ]:
        v=video()
        p1=v.disps[:4].clone()
        mask_cs=torch.ones_like(p1,dtype=torch.bool)
        gauge=torch.zeros_like(mask_cs);gauge[:1]=True
        v.disps[:4].fill_(cs); v.disps[:4][gauge]=t25
        v.disps_up[:4].fill_(cs); v.poses[:4,:3].fill_(.25)
        before=[x.clone() for x in (v.disps,v.disps_up,v.poses)]
        row=restore_similarity(v,4,p1,gauge,mask_cs)
        assert math.isclose(row['s_t25'],t25,rel_tol=1e-6)
        assert math.isclose(row['s_cs'],cs,rel_tol=1e-6)
        assert row['gauge_selection_source']==source
        assert math.isclose(row['applied_scale'],applied,rel_tol=1e-6)
        if applied==1.:
            assert row['deadzone_skipped'] and not v.dirty_calls
            assert all(torch.equal(a,b) for a,b in zip(before,(v.disps,v.disps_up,v.poses)))
        else:
            assert row['gauge_applied'] and v.dirty_calls==[(0,4)]
            torch.testing.assert_close(v.disps[:4],before[0][:4]/applied)
            torch.testing.assert_close(v.disps_up[:4],before[1][:4]/applied)
            torch.testing.assert_close(v.poses[:4,:3],before[2][:4,:3]*applied)

    for strength in (0.,.32,.36,.50,1.):
        assert consensus_pass1_gamma(.01,strength)==.01
        assert .001<=consensus_pass1_gamma(.001,strength)<=.0015
    assert math.isclose(consensus_pass1_gamma(.001,.36),.001*.50/.36)
    CHECKS.append('consensus_guard_uses_top25_or_clean_static_and_respects_deadzone')
    for tau,target,limit,cap in ((0.,.50,1.50,.010),(.5,.875,1.625,.0125),(1.,1.25,1.75,.015)):
        for base in (.001,.01,.02):
            for strength in (0.,.42,.8,1.):
                expected=min(base*min(max(target/max(strength,1e-4),1.),limit),max(base,cap))
                assert consensus_pass1_gamma(base,strength,tau=tau)==expected
    for mean in (1.,.442,.468):
        short_mult=min(max(CLEAN_SHORT_BUDGET_TARGET/mean,CLEAN_SHORT_MIN_MULTIPLIER),CLEAN_SHORT_BUDGET_MAX)
        assert consensus_pass1_gamma(.001,mean,tau=0.,tau_agree=1.,tau_range=0.)==.001*short_mult
    assert consensus_pass1_gamma(.001,.442,tau=0.,tau_agree=0.,tau_range=0.)==.001*(.50/.442)
    CHECKS.append('online_and_final_budget_match_both_frozen_endpoints_and_simplex_interpolation')


def check_short_gauge_deadzone():
    assert effective_gauge_deadzone(0.)==.025
    assert effective_gauge_deadzone(.5)==.0125
    assert effective_gauge_deadzone(1.)==0.
    CHECKS.append('simplex_deadzone_endpoints_and_midpoint_exact')
    for ratio in (1.013,.991,1.):
        for deadzone in (0.,.025):
            v=video()
            n=4
            v.poses[:n,6]=1.
            v.poses[:n,:3]=torch.tensor([[.15,0.,.3],[-.1,.2,.05],[.05,-.2,.1],[.25,.3,.05]])
            point=torch.tensor([.30,-.25,2.])
            p1=v.disps[:n].clone()
            mask=torch.ones_like(p1,dtype=torch.bool)
            v.disps[:n]*=ratio
            v.disps_up[:n]*=ratio
            before=[x.clone() for x in (v.disps,v.disps_up,v.poses)]
            g=restore_similarity(v,n,p1,mask,mask,log_deadzone=deadzone)
            assert g['gauge_log_deadzone']==deadzone and g['gauge_log_deadzone_base']==.025
            skip=deadzone==.025 or ratio==1.
            assert g['deadzone_skipped'] is skip and g['gauge_applied'] is (not skip)
            if skip:
                assert g['applied_scale']==1. and not v.dirty_calls
                assert all(torch.equal(x,y) for x,y in zip((v.disps,v.disps_up,v.poses),before))
            else:
                scale=g['applied_scale']
                assert math.isclose(scale,ratio,rel_tol=1e-6) and v.dirty_calls==[(0,n)]
                torch.testing.assert_close(v.disps[:n],before[0][:n]/scale)
                torch.testing.assert_close(v.disps_up[:n],before[1][:n]/scale)
                torch.testing.assert_close(v.poses[:n,:3],before[2][:n,:3]*scale)
                assert torch.equal(v.poses[:n,3:],before[2][:n,3:])
                assert all(torch.equal(x[n:],y[n:]) for x,y in zip((v.disps,v.disps_up,v.poses),before))
                old=point+before[2][:n,:3]
                new=point*scale+v.poses[:n,:3]
                torch.testing.assert_close(old[:,:2]/old[:,2:],new[:,:2]/new[:,2:])
    CHECKS.append('zero_deadzone_restores_both_near_unity_scales_and_skips_exact_noop')

    for top,cs,want_scale,want_anchor in (
        (.73,1.01,1.01,'clean_static_consensus_fallback'),
        (.01,.01,.05,'top25'),
        (30.,30.,20.,'top25'),
    ):
        v=video()
        d_p1=v.disps[:4].clone()
        all_static=torch.ones_like(d_p1,dtype=torch.bool)
        rank_mask=torch.zeros_like(all_static)
        rank_mask[:1]=True
        v.disps[:4].fill_(cs)
        v.disps[:4][rank_mask]=top
        out=restore_similarity(v,4,d_p1,rank_mask,all_static,log_deadzone=0.)
        assert out['gauge_consensus_log_limit']==.05
        assert out['gauge_selection_source']==want_anchor and out['gauge_applied']
        assert math.isclose(out['applied_scale'],want_scale,rel_tol=1e-6)
    CHECKS.append('zero_deadzone_keeps_consensus_fallback_and_both_similarity_clamps')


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
    return ns['ba'],captures,cuda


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
    native,captures,kernel=native_ba()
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
    native,captures,kernel=native_ba()
    original_binding = native.__globals__['droid_backends']
    for arm in ARMS:
        soft = arm in SOFT_ARMS
        for base in [.01,.001,.0007,.00002]:
            for old_metric in [True,False]:
                for failure in (None,1,2):
                    class FakeDV:
                        ba = native
                    v=FakeDV()
                    v.__dict__.update(vars(native_video()))
                    v.set_dirty=lambda start,end:v.dirty_calls.append((start,end))
                    v.metric_depth_reg=old_metric
                    params=v.cfg['tracking']['uncertainty_params']
                    params['gamma_depth']=base
                    v.mono_disps[0,0,:4]=torch.tensor([.01,8.,float('nan'),1.])
                    v.uncertainties[0,0,3]=.9
                    original=v.mono_disps.clone()
                    prior_obj=v.mono_disps
                    expected_mask,_=clean_static(original[:4],v.disps[:4],v.uncertainties[:4])
                    strengths=np.linspace(0,1,128,dtype=np.float32).reshape(8,16)
                    cached={ts:strengths for ts in (3,6,9,12)}
                    short_case=base==.001 and arm==SOFT_GENTLE and not old_metric
                    solver_field=torch.from_numpy(np.ones_like(strengths) if short_case and USE_SHORT_UNIT_FIELD else strengths)
                    masked_mean=float(solver_field.expand_as(expected_mask)[expected_mask].mean())
                    expected_gamma=consensus_pass1_gamma(base,masked_mean,tau=0.,
                        tau_agree=1. if short_case else 0.,tau_range=0.) if arm==SOFT_GENTLE else base
                    context={'phase':'FINAL_GLOBAL_BA','route2_stats':'previous',
                        'strength_sel_by_timestamp':cached,'strength_sat_by_timestamp':{ts:1.-strengths for ts in cached},
                        'strength_unit_by_timestamp':{ts:np.ones_like(strengths) for ts in cached}}
                    logs=[];dense=[];weighted=[]
                    def log(file, row):
                        logs.append((file,row))

                    class Candidate:
                        def ba(self,*args):
                            assert len(args)==33 and args[31:]==(True,False)
                            assert args[6] is v.uncertainties
                            assert args[20]==expected_gamma and args[3] is v.mono_disps
                            confidence=args[30]
                            assert torch.equal(args[3][:4]>0,expected_mask)
                            assert torch.equal(confidence[:4],torch.where(expected_mask,solver_field,0.))
                            assert not confidence[4:].any() and not args[3][4:].any()
                            weighted.append(confidence)
                            if failure==1:raise ValueError('injected weighted kernel failure')
                            kernel(*args[:30])
                            return torch.zeros(1),torch.zeros(1)

                    class FakeBackend:
                        def __init__(self,*args):pass
                        def dense_ba(self,count,**kwargs):
                            final_pass=context['final_pass']
                            dense.append((count,kwargs,v.metric_depth_reg))
                            assert kwargs['enable_udba'] and 'enable_update_uncer' not in kwargs
                            if final_pass==2:assert kwargs['save_edges_weights'] is False
                            if failure==final_pass and not (soft and final_pass==1):
                                raise ValueError('injected backend failure')
                            for _ in range(count):
                                v.ba(torch.zeros(4,8,16,2),torch.ones(4,8,16,2),
                                     torch.ones(4,8,16),torch.arange(4),torch.arange(4),
                                     t0=1,t1=4,enable_udba=True)

                    module=types.ModuleType('src.depth_video');module.DepthVideo=FakeDV
                    with patch.dict(sys.modules,{'src':types.ModuleType('src'),'src.depth_video':module}), patch.object(
                            online_prior,'load_candidate',return_value=Candidate()):
                        wrapped_ba=online_prior.install(arm,context,log)
                    initial=dict(context)
                    wrapper=make_backend(FakeBackend,lambda:None,None,arm,context,log,native,kernel)
                    slam=SimpleNamespace(video=v,cfg=v.cfg,droid_net=None,printer=SimpleNamespace(print=lambda *a:None))
                    start=len(captures)
                    # Exercise the Final BA budget binding independently of scene size.
                    gate_override=patch('ba_adapter.causal_consistency_trust',return_value=(0.,dict(
                        consistency_tau=0.,consistency_tau_agree=1.,consistency_tau_range=0.,
                        consistency_confirmed_kf=v.counter.value,consistency_warmup=False))) if short_case else nullcontext()
                    try:
                        with gate_override, patch('ba_adapter.filter_reliable_anchors',wraps=filter_reliable_anchors) as gauge:
                            wrapper(slam)
                        assert torch.equal(gauge.call_args_list[0].args[1],torch.from_numpy(strengths).expand_as(expected_mask))
                    except ValueError:assert failure is not None
                    else:
                        assert failure is None
                        calls=captures[start:]
                        p1,p2,cap=SCHEDULES[arm]
                        assert [c['gamma'] for c in calls]==[expected_gamma if soft else min(base,cap)]*p1+[0.]*p2
                        assert [x[0] for x in dense]==[p1,p2]
                        assert [x[2] for x in dense]==[True,False]
                        assert all(c['gamma_prior']==.03 and c['use_u'] and not c['update_u'] for c in calls)
                        assert all(c['prior_ptr']!=prior_obj.data_ptr() for c in calls[:p1])
                        assert all(not c['prior'].any() for c in calls[p1:])
                        profiled=[r for name,r in logs if name=='BA_CALLS.jsonl' and 'call' in r]
                        assert len(profiled)==p1+p2==19 and len(weighted)==(7 if soft else 0)
                        assert [r['dispatch'] for r in profiled]==['CADP_DR_FINAL_PASS1' if soft else 'FROZEN_NATIVE']*7+['FROZEN_NATIVE']*12
                        assert [r['gamma_depth_effective'] for r in profiled]==[c['gamma'] for c in calls]
                        assert all(r['gamma_depth_base']==base for r in profiled)
                        assert [r['metric_depth_reg'] for r in profiled]==[True]*p1+[False]*p2
                        assert all(r['native_entry_points_replaced'] is False for r in profiled)
                    assert sys.getprofile() is None
                    assert FakeDV.ba is wrapped_ba and native.__globals__['droid_backends'] is original_binding
                    assert original_binding.ba is kernel
                    assert v.mono_disps is prior_obj
                    torch.testing.assert_close(v.mono_disps,original,equal_nan=True)
                    assert params['gamma_depth']==base and v.metric_depth_reg is old_metric
                    if failure is None:
                        assert context.pop('tau_final')==0.
                        assert context.pop('final_consistency_factors')==(float(short_case),0.)
                        enter,=[r for name,r in logs if name=='ROUTE2_FILTER_STATS.jsonl' and r['event']=='FINAL_ENTER']
                        assert enter['consistency_confirmed_kf']==v.counter.value
                        assert enter['consistency_warmup']==(not short_case)
                        assert enter['consistency_tau']==0. and enter['gamma_cap_eff']==.010
                        assert enter['w_short']==float(short_case)
                        assert enter['budget_target_eff']==(CLEAN_SHORT_BUDGET_TARGET if short_case else .50)
                        assert enter['budget_max_eff']==(CLEAN_SHORT_BUDGET_MAX if short_case else 1.5)
                        g,=[r for name,r in logs if name=='BA_CALLS.jsonl' and r.get('event')=='GAUGE_RESTORE']
                        assert g['gauge_log_deadzone']==(0. if short_case else .025)
                        assert g['gauge_log_deadzone_base']==.025 and g['final_w_short']==float(short_case)
                    assert context==initial
                    end=logs[-1][1]
                    assert end['event']=='FINAL_RESTORED' and end['DepthVideo_ba_restored']
                    assert end['native_binding_restored'] and end['soft_context_restored']
    CHECKS.append('Final_enter_gate_includes_all_slots_and_keeps_budget_for_native_pass2')
    CHECKS.append('gauge_anchor_ranking_keeps_v4_reliability_in_short_unit_pass1')
    CHECKS.append('frozen_AST_dispatch_19_native_or_seven_weighted_twelve_native')
    CHECKS.append('native_U_unchanged_and_top50_gamma_cap_vs_soft_base_gamma')
    CHECKS.append('finally_restores_prior_gamma_metric_handles_profiler_and_context_on_success_and_failure')


def check_final_profile():
    v=video();logs=[];context=dict(orig_gamma=.01,final_pass=1,final_role='PASS1_ANCHOR',route2_stats={})
    def native(self,enable_udba=True,enable_update_uncer=False,motion_only=False):
        return math.fabs(self.cfg['tracking']['uncertainty_params']['gamma_depth'])
    watcher=FinalKernelObserver(native,math.fabs,v,context,lambda name,row:logs.append(row))
    old=sys.getprofile();sys.setprofile(watcher)
    try:assert native(v)==.01
    finally:sys.setprofile(old)
    assert len(watcher.calls)==1 and watcher.calls[0]['dispatch_evidence']=='frozen_native_AST_and_C_call'
    assert watcher.calls[0]['gamma_depth_effective']==.01 and watcher.calls[0]['metric_depth_reg']
    CHECKS.append('Final_only_C_call_profiling_observes_builtin_invocation_without_replacing_entry')
    path=HERE/'source_reference/src/depth_video.py'
    if not path.exists():path=Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source/src/depth_video.py')
    tree=ast.parse(path.read_text(encoding='utf-8'))
    method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='ba')
    calls=[n for n in ast.walk(method) if isinstance(n,ast.Call) and ast.unparse(n.func)=='droid_backends.ba']
    assert len(calls)==2
    for call in calls:
        assert ast.unparse(call.args[20])=="self.cfg['tracking']['uncertainty_params']['gamma_depth']"
        assert ast.unparse(call.args[19])=="self.cfg['tracking']['uncertainty_params']['gamma_prior']"
        assert ast.unparse(call.args[25])=='enable_update_uncer'
        assert ast.unparse(call.args[26])=='enable_udba'
    assert {ast.unparse(c.args[3]) for c in calls}=={'self.zeros','self.mono_disps'}
    CHECKS.append('both_frozen_native_branches_bind_actual_CUDA_argument_20_and_prior_buffer_as_profiled')


def check_observer_source():
    source=(HERE/'observer.py').read_text(encoding='utf-8')
    targets=[]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node,ast.Assign):targets.extend(ast.unparse(t) for t in node.targets)
    assert 'DepthVideo.ba' not in targets and 'droid_backends.ba' not in targets
    assert 'sys.setprofile' not in source and 'native_ba=DepthVideo.ba' not in source
    assert 'will_update=initialized and self.t1 < self.video.counter.value' in source
    path=HERE/'source_reference/src/frontend.py'
    if not path.exists():path=Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source/src/frontend.py')
    assert 'elif self.is_initialized and self.t1 < self.video.counter.value:' in path.read_text(encoding='utf-8')
    CHECKS.append('observer_installs_no_online_BA_or_CUDA_hook_and_uses_exact_native_frontend_update_condition')


def probe_compiled_binding_cpu():
    if os.name=='nt':return
    path=Path('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/source/DROID-W')
    if not path.exists():return
    sys.path.insert(0,str(path))
    import droid_backends
    fn=droid_backends.ba;events=[]
    def profile(frame,event,arg):
        if event in ('c_call','c_exception') and arg is fn:events.append(event)
    old=sys.getprofile();sys.setprofile(profile)
    try:
        try:fn()
        except TypeError:pass
        else:raise AssertionError('The CPU probe must be rejected before execution')
    finally:sys.setprofile(old)
    assert events==['c_call','c_exception'] and not torch.cuda.is_initialized()
    CHECKS.append('remote_real_pybind_binding_emits_C_profile_events_on_CPU_argument_rejection_no_kernel_execution')


if __name__=='__main__':
    from gt_guard import install as guard_gt
    guard_gt()
    assert not torch.cuda.is_initialized()
    check_masks();check_weighted_masks();check_gauge();check_consensus();check_short_gauge_deadzone();check_install_and_dispatch();check_backend();check_final_profile();check_observer_source();probe_compiled_binding_cpu()
    assert not torch.cuda.is_initialized()
    data=dict(status='PASS',count=len(CHECKS),checks=CHECKS,device='cpu',
              torch=torch.__version__,CUDA_initialized=False,GT_access=False,
              integration='AST-extracted frozen DepthVideo.ba reaches actual CUDA argument layout')
    (HERE/'CPU_BA_CHECKS.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    print('CPU_BA_CHECKS_PASS',len(CHECKS),flush=True)
