"""Concave strength saturation and scoped dispatch through the frozen CADP extension."""
import hashlib
import importlib.util
import inspect
from pathlib import Path

import numpy as np

from protocol import (
    BUDGET_MAX, BUDGET_TARGET, CADP_PATH, CADP_SHA256, GAMMA_ABSOLUTE_CAP, INIT_PHASES,
    NEW_ARMS, NORM_MIN_PIXELS, NORM_QUANTILE, ONLINE_PHASES, PASSTHROUGH,
    RANGE_FACTOR_FLOOR, RANGE_Q50_MULTIPLIER, RANGE_Z0, SOFT_PURE, STRENGTH_SAT_C,
)


def should_intervene(phase, motion_only, metric):
    if phase not in ONLINE_PHASES + PASSTHROUGH:
        raise RuntimeError(f'Unregistered BA phase {phase}')
    return phase in ONLINE_PHASES and not motion_only and bool(metric)


def adaptive_strength(depth, a5):
    depth = np.asarray(depth, dtype=np.float64)
    valid = np.isfinite(depth) & (depth > 1e-6)
    valid_count = int(valid.sum())
    q50 = float(np.quantile(depth[valid], .50)) if valid_count else None
    z0 = max(RANGE_Z0, RANGE_Q50_MULTIPLIER * q50) if q50 is not None else RANGE_Z0
    weight = np.zeros_like(depth)
    distance_factor = np.clip(1. / (1. + (depth[valid] / z0)**2), RANGE_FACTOR_FLOOR, 1.)
    weight[valid] = a5[valid] * distance_factor
    norm_ref = float(np.quantile(weight[valid], NORM_QUANTILE)) if valid_count >= NORM_MIN_PIXELS else 1.
    w_norm = np.clip(weight / max(norm_ref, 1e-3), 0., 1.)
    weight = np.where(valid, w_norm * (1. + STRENGTH_SAT_C) / (w_norm + STRENGTH_SAT_C), 0.)
    assert np.isfinite(weight).all() and ((weight >= 0) & (weight <= 1)).all()
    assert (weight[~valid] == 0).all()
    return weight.astype(np.float32), dict(z_q50=q50, range_z0=z0, native_valid_pixels=valid_count,
                                           range_factor_floor=RANGE_FACTOR_FLOOR, norm_ref=norm_ref,
                                           norm_quantile=NORM_QUANTILE, strength_sat_c=STRENGTH_SAT_C)


def coefficient(native, flip, confidence, tta_valid, arm):
    from task011b_controller import coefficient_map, arm_config
    assert arm in NEW_ARMS
    a5, stats = coefficient_map(native, flip, confidence, tta_valid, arm_config('A5'))
    weight, range_trace = adaptive_strength(native, a5)
    return weight, {**stats, **range_trace}


def budget_args(args, mean_strength, arm):
    assert arm in NEW_ARMS
    base = float(args[20])
    assert np.isfinite(base) and base > 0.
    if arm == SOFT_PURE:
        return args, 1.
    raw_multiplier = min(max(BUDGET_TARGET / max(mean_strength, 1e-4), 1.), BUDGET_MAX)
    effective = min(base * raw_multiplier, max(base, GAMMA_ABSOLUTE_CAP))
    changed = list(args)
    changed[20] = effective
    return tuple(changed), effective / base


def slot_fields(timestamps, fields, shape):
    out = []
    for timestamp in timestamps:
        ts = float(timestamp)
        if not ts.is_integer() or int(ts) not in fields:
            raise RuntimeError('No exact timestamp prior identity')
        value = fields[int(ts)]
        if tuple(value.shape) != tuple(shape):
            raise RuntimeError('Native sampling-grid mismatch')
        out.append(value)
    return out


def load_candidate():
    path = Path(CADP_PATH)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == CADP_SHA256
    spec = importlib.util.spec_from_file_location('task011b_cadp_dr_c3414af6', str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install(arm, context, log, probe=None):
    import torch
    from src.depth_video import DepthVideo

    native = DepthVideo.ba
    signature = inspect.signature(native)
    namespace = native.__globals__
    backend = namespace['droid_backends']
    candidate = load_candidate()
    fields = context.setdefault('strength_by_timestamp', {})
    context['native_video_ba'] = native
    active_video = None
    parity_done = budget_probe_done = False
    last_timestamps = None
    strength = None
    calls = 0

    class Proxy:
        def __getattr__(self, name):
            return getattr(backend, name)

        def ba(self, *args):
            nonlocal parity_done, budget_probe_done, last_timestamps, strength, calls
            assert len(args) == 30, 'Frozen binding signature drift'
            video = active_video
            phase = context['phase']
            plan = context.get('soft_final_plan')
            if plan is not None:
                assert phase == 'FINAL_GLOBAL_BA' and context['final_pass'] == 1
                assert video is plan['video'] and video.metric_depth_reg and not args[23]
                return plan['observer'].dispatch_soft(args, candidate, plan['strength'], probe)

            if phase in INIT_PHASES:
                assert probe is not None and not parity_done
                probe.verify(args, backend.ba, candidate)
                parity_done = True
                # This call still commits the exact native kernel. The clone
                # check above is limited to the isolated probe process.
                return backend.ba(*args)

            assert should_intervene(phase, args[23], video.metric_depth_reg)
            n = int(video.counter.value)
            timestamps = tuple(video.timestamp[:n].detach().cpu().tolist())
            if timestamps != last_timestamps:
                aligned = slot_fields(timestamps, fields, video.disps.shape[-2:])
                strength = torch.zeros_like(video.disps)
                strength[:n].copy_(torch.as_tensor(np.stack(aligned), device=video.device))
                last_timestamps = timestamps
            eligible = args[3][:n] > 0
            sample = strength[:n][eligible]
            mean = float(sample.mean().item()) if sample.numel() else 0.
            modified, multiplier = budget_args(args, mean, arm)
            if probe is not None and not budget_probe_done:
                probe.verify_budget(args, modified, strength, multiplier, candidate)
                budget_probe_done = True
            result = candidate.ba(*modified, strength, True, False)
            log('ONLINE_BA_CALLS.jsonl', dict(call=calls, phase=phase, intervention=True, arm=arm,
                iterations=int(args[15]), motion_only=bool(args[23]), metric_depth_reg=bool(video.metric_depth_reg),
                gamma_data=float(args[18]), gamma_prior=float(args[19]), gamma_depth=float(args[20]),
                gamma_depth_base=float(args[20]), gamma_depth_effective=float(modified[20]), k_budget=multiplier,
                enable_update_uncer=bool(args[25]), enable_udba=bool(args[26]), geometry_enable=False,
                keyframe_input_indices=[int(x) for x in timestamps], original_U_and_geometric_weights_forwarded=True,
                dispatch='CADP_DR', mean_strength_valid=mean,
                min_strength_valid=float(sample.min().item()) if sample.numel() else 0.,
                max_strength_valid=float(sample.max().item()) if sample.numel() else 0.,
                eligible_pixels=int(sample.numel()), strength_pixels=int(sample.numel())))
            calls += 1
            return result

    proxy = Proxy()

    def wrap(video, *args, **kwargs):
        nonlocal active_video
        assert namespace['droid_backends'] is backend, 'Competing BA dispatcher'
        bound = signature.bind(video, *args, **kwargs)
        bound.apply_defaults()
        phase = context['phase']
        motion_only = bool(bound.arguments['motion_only'])
        active = should_intervene(phase, motion_only, video.metric_depth_reg)
        parity_here = probe is not None and phase == INIT_PHASES[0] and not motion_only and not parity_done
        plan = context.get('soft_final_plan')
        soft_here = plan is not None and phase == 'FINAL_GLOBAL_BA' and context['final_pass'] == 1
        if soft_here:
            assert video is plan['video'] and video.metric_depth_reg and not motion_only
        if not active and not soft_here:
            log('ONLINE_PASSTHROUGH.jsonl', dict(phase=phase, motion_only=motion_only,
                metric_depth_reg=bool(video.metric_depth_reg), dispatch='FROZEN_NATIVE'))
            if not parity_here:
                return native(video, *args, **kwargs)
        active_video = video
        namespace['droid_backends'] = proxy
        try:
            return native(video, *args, **kwargs)
        finally:
            namespace['droid_backends'] = backend
            active_video = None

    DepthVideo.ba = wrap
    context.update(native_backend=backend, installed_video_ba=wrap, online_arm=arm)
    return wrap

