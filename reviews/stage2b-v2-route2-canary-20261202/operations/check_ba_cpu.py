"""Synthetic CPU integration checks, including the frozen native ba method."""
import ast
import copy
import json
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import torch
from ba_adapter import ARMS, filter_prior, make_hooks
from control import HERE, write

checks = []
torch.set_num_threads(2)


def tensors(n=3):
    m = torch.ones(n, 8, 8)
    return m, m.clone(), torch.full_like(m, .7), torch.full((n, 2, 8, 8), .5), torch.arange(n)


def pure_checks():
    for phase in ['INITIALIZATION_FIRST_STAGE', 'INITIALIZATION_SECOND_STAGE']:
        for step in range(25):
            m, d, u, w, inv = tensors()
            d.fill_(.01)
            m[0, 0, :6] = torch.tensor([0., -1., 5., 5.01, float('nan'), float('inf')])
            before = m.clone()
            eff, stats = filter_prior(m, d, u, w, inv, [step]*3, True, True, phase, True)
            assert not stats['conflict'].any()
            assert eff[0, 0, 2] == 5 and not eff[0, 0, [0,1,3,4,5]].any()
            assert eff[1, 0, 0] == 1
            torch.testing.assert_close(m, before, equal_nan=True)
    checks.append('both_initialization_phases_steps_0_through_24_zero_conflict_and_physical_only')
    for step in range(5):
        m, d, u, w, inv = tensors()
        d.fill_(.5)
        eff, stats = filter_prior(m, d, u, w, inv, [step]*3, True, True,
                                 'FRONTEND_MAIN_LOOP_LOCAL_BA', True)
        assert bool(stats['conflict'].all()) == (step >= 3)
        assert torch.equal(eff, torch.zeros_like(m) if step >= 3 else m)
    checks.append('frontend_steps_0_1_2_keep_prior_step_3_enables_conflict')
    m, d, u, w, inv = tensors()
    d[0, 0, :3] = torch.tensor([.01999, .020, .025])
    m[0, 0, :3] = 1.6 * d[0, 0, :3]
    d[0, 1, 0] = .5
    u[0, 1, 0] = 2.
    d[0, 1, 1] = .5
    w[0, :, 1, 1] = .025
    eff, stats = filter_prior(m, d, u, w, inv, [3]*3, True, True,
                             'FRONTEND_MAIN_LOOP_LOCAL_BA', True)
    assert stats['conflict'][0, 0, 0] and not stats['conflict'][0, 0, 1:3].any()
    assert not stats['conflict'][0, 1, :2].any()
    checks.append('strict_sky_0_020_threshold_and_native_U_lowflow_retention')
    m, d, u, w, inv = tensors(2)
    d.fill_(.01)
    eff, stats = filter_prior(m, d, u, w, inv, [24]*2, True, True,
                             'FINAL_GLOBAL_BA', True)
    assert not stats['conflict'].any() and torch.equal(eff, m)
    checks.append('unchanged_at_least_three_frames_requirement')
    m, d, u, w, inv = tensors()
    d.fill_(.01)
    for phase in ['INITIALIZATION_FIRST_STAGE','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA']:
        eff, stats = filter_prior(m, d, u, w, inv, [99]*3, True, True, phase, False)
        assert not stats['conflict'].any() and torch.equal(eff, m)
    checks.append('FinalOnly_disables_all_conflict_at_all_phases')


def integration_checks():
    path = HERE/'source_reference/src/depth_video.py'
    if not path.exists():
        path = Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source/src/depth_video.py')
    tree = ast.parse(path.read_text(encoding='utf-8'))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'DepthVideo')
    method = copy.deepcopy(next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'ba'))
    method.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    sink = SimpleNamespace(ba=None)
    namespace = dict(torch=torch, droid_backends=sink)
    exec(compile(module, str(path), 'exec'), namespace)
    native = namespace['ba']
    captures, logs = [], []
    context = dict(phase='INITIALIZATION_FIRST_STAGE', timestamp=0)
    control = dict(mutate=False, fail_pass=None)

    def cuda(*args, **kwargs):
        captures.append(dict(gamma=args[20], gamma_prior=args[19],
                             motion_only=args[23], update_u=args[25], use_u=args[26],
                             prior=args[3].clone(), prior_ptr=args[3].data_ptr(),
                             phase=context['phase'], final_pass=context.get('final_pass')))
        if control['mutate']:
            args[1][0, 0, 0] = 100.

    class FakeBackend:
        def __init__(self, net, video, cfg):
            self.video = video
        def dense_ba(self, count, **kw):
            dense.append((count, kw))
            assert self.video.metric_depth_reg
            assert kw['enable_udba'] and 'enable_update_uncer' not in kw
            if count == 12:
                assert kw['save_edges_weights'] is False
            if control['fail_pass'] == context['final_pass']:
                raise ValueError('injected final pass failure')
            for _ in range(count):
                ba(*args, t0=1, t1=3, enable_udba=True)

    v = SimpleNamespace(mono_disps=torch.ones(8,8,8), mono_disps_up=torch.ones(8,64,64),
        disps=torch.full((8,8,8), .5), timestamp=torch.arange(8).float()*10,
        poses=torch.zeros(8,7), intrinsics=torch.ones(8,4), zeros=torch.zeros(8,8,8),
        uncertainties=torch.full((8,8,8), .7), uncertainty_aware=True,
        metric_depth_reg=True, counter=SimpleNamespace(value=3),
        ht=64, wd=64, down_scale=8, affine_weights=torch.zeros(1),
        temp_y_cdot=None, dino_feats_resize=None, enable_affine_transform=True,
        enable_bidirectional_uncer=False, debug=False, get_lock=nullcontext,
        cfg={'tracking':{'uncertainty_params':{'gamma_data':.01,'gamma_depth':.01,'gamma_prior':.03},
                         'frontend':{'enable_opt_dyn_mask':True}}})
    ba, dispatch, backend = make_hooks(native, cuda, FakeBackend, lambda:None, None,
        ARMS[1], context, lambda name, row:logs.append((name, row)))
    sink.ba = dispatch
    args = (v, torch.zeros(3,8,8,2), torch.ones(3,8,8,2), torch.ones(3,8,8),
            torch.arange(3), torch.arange(3))
    original, up_original = v.mono_disps.clone(), v.mono_disps_up.clone()
    for phase in ['INITIALIZATION_FIRST_STAGE', 'INITIALIZATION_SECOND_STAGE']:
        context['phase'] = phase
        for _ in range(24):
            ba(*args, t0=1, t1=3, enable_udba=True, enable_update_uncer=True)
            assert not v._kf_fe_steps
            assert logs[-1][1]['conflict_frac'] == 0.
            assert captures[-1]['prior_ptr'] != v.mono_disps.data_ptr()
            assert captures[-1]['gamma_prior'] == .03
            assert captures[-1]['use_u'] and captures[-1]['update_u']
    checks.append('frozen_native_ba_48_initialization_calls_do_not_increment_fe_counter')
    context['phase'] = 'FRONTEND_MAIN_LOOP_LOCAL_BA'
    for step in range(4):
        ba(*args, t0=1, t1=3, enable_udba=True)
        assert logs[-1][1]['steps_before'] == [step]*3
        assert logs[-1][1]['conflict_frac'] == (1. if step >= 3 else 0.)
    checks.append('frozen_native_dispatch_applies_conflict_only_after_three_completed_frontend_calls')
    assert torch.equal(original, v.mono_disps) and torch.equal(up_original, v.mono_disps_up)
    checks.append('frozen_prior_tensors_remain_unchanged')
    history, log_count = copy.deepcopy(v._kf_fe_steps), len(logs)
    context['phase'] = 'TRAJECTORY_FILLER'
    control['mutate'] = True
    ba(*args, t0=1, t1=3, motion_only=True)
    assert v._kf_fe_steps == history and len(logs) == log_count
    assert captures[-1]['prior_ptr'] == v.mono_disps.data_ptr()
    assert captures[-1]['motion_only'] and v.disps[0,0,0] == 100.
    checks.append('native_motion_only_filler_has_no_filter_extra_clamp_or_counter')
    context['phase'] = 'FRONTEND_MAIN_LOOP_LOCAL_BA'
    ba(*args, t0=1, t1=3)
    assert v.disps[0,0,0] == 50.
    control['mutate'] = False
    checks.append('non_motion_geometry_maximum_clamp_retained')
    v.timestamp[:3] = torch.tensor([0.,20.,30.])
    ba(*args, t0=1, t1=3)
    assert v._kf_fe_steps[20.] == 6 and v._kf_fe_steps[30.] == 1
    checks.append('timestamp_counter_survives_keyframe_slot_reassignment')
    slam = SimpleNamespace(video=v,cfg=v.cfg,droid_net=None,
                           printer=SimpleNamespace(print=lambda *a:None))
    context['phase'] = 'FINAL_GLOBAL_BA'
    for base in [.01, .001, .0007, .0002]:
        for old_metric in [True, False]:
            v.cfg['tracking']['uncertainty_params']['gamma_depth'] = base
            v.metric_depth_reg = old_metric
            dense = []
            start = len(captures)
            backend(slam)
            calls = captures[start:]
            assert [entry[0] for entry in dense] == [7,12]
            assert [entry['gamma'] for entry in calls] == [min(base,.001)]*7 + [min(base,.0004)]*12
            assert [entry['final_pass'] for entry in calls] == [1]*7 + [2]*12
            assert all(entry['gamma_prior']==.03 and entry['use_u'] and not entry['update_u'] for entry in calls)
            assert v.metric_depth_reg is old_metric
            assert v.cfg['tracking']['uncertainty_params']['gamma_depth'] == base
            assert 'final_pass' not in context
    checks.append('native_CUDA_argument_position_20_receives_exact_7_then_12_annealed_gammas')
    checks.append('small_base_gamma_clipped_correctly_and_native_final_U_flags_preserved')
    for fail_pass in [1,2]:
        control['fail_pass'] = fail_pass
        v.metric_depth_reg = False
        dense = []
        try:
            backend(slam)
        except ValueError:
            pass
        else:
            raise AssertionError('Expected injected error')
        assert v.metric_depth_reg is False
        assert v.cfg['tracking']['uncertainty_params']['gamma_depth'] == base
        assert 'final_pass' not in context and 'final_anchor_active' not in context
    checks.append('finally_restores_original_gamma_metric_and_context_after_either_final_pass_failure')


if __name__ == '__main__':
    assert not torch.cuda.is_initialized()
    pure_checks()
    integration_checks()
    assert not torch.cuda.is_initialized()
    write(HERE/'CPU_BA_CHECKS.json', dict(status='PASS', checks=checks, count=len(checks),
          device='cpu', torch=torch.__version__, CUDA_initialized=False, GT_access=False,
          integration='AST-extracted frozen upstream DepthVideo.ba; actual argument formatting'))
    print('CPU_BA_CHECKS_PASS',len(checks), flush=True)
