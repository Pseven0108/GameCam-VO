"""Causal geometry agreement and scoped dispatch through the frozen CADP extension."""
import hashlib
import importlib.util
import inspect
import time
from pathlib import Path

import numpy as np
import torch

from protocol import (
    CADP_PATH, CADP_SHA256, CLEAN_SHORT_BUDGET_MAX, CLEAN_SHORT_BUDGET_TARGET,
    CLEAN_SHORT_MIN_MULTIPLIER, USE_SHORT_UNIT_FIELD,
    CONSISTENCY_AGREE_LOG_THRESH, CONSISTENCY_MAD_HI,
    CONSISTENCY_MAD_LO, CONSISTENCY_MIN_KEYFRAMES, CONSISTENCY_MIN_PIXELS,
    CONSISTENCY_Z90_HI, CONSISTENCY_Z90_LO, INIT_PHASES, NEW_ARMS,
    NORM_MIN_PIXELS, ONLINE_PHASES, PASSTHROUGH, RANGE_Z0,
    SAT_BUDGET_MAX, SAT_BUDGET_TARGET, SAT_GAMMA_ABSOLUTE_CAP, SAT_NORM_QUANTILE,
    SAT_RANGE_FACTOR_FLOOR, SAT_RANGE_Q50_MULTIPLIER, SAT_STRENGTH_SAT_C,
    SEL_BUDGET_MAX, SEL_BUDGET_TARGET, SEL_GAMMA_ABSOLUTE_CAP, SEL_NORM_QUANTILE,
    SEL_RANGE_FACTOR_FLOOR, SEL_RANGE_Q50_MULTIPLIER, SOFT_PURE,
)


def should_intervene(phase, motion_only, metric):
    if phase not in ONLINE_PHASES + PASSTHROUGH:
        raise RuntimeError(f'Unregistered BA phase {phase}')
    return phase in ONLINE_PHASES and not motion_only and bool(metric)


def adaptive_strength_dual(depth, a5):
    """Produce both frozen endpoint fields from the same A5 map."""
    depth = np.asarray(depth, dtype=np.float64)
    valid = np.isfinite(depth) & (depth > 1e-6)
    depths = depth[valid]
    q50 = float(np.quantile(depths, .50)) if depths.size else None

    def normalize(multiplier, floor, quantile, saturation=None):
        z0 = max(RANGE_Z0, multiplier * q50) if q50 is not None else RANGE_Z0
        weight = np.zeros_like(depth)
        distance = np.clip(1. / (1. + (depths / z0)**2), floor, 1.)
        weight[valid] = a5[valid] * distance
        ref = float(np.quantile(weight[valid], quantile)) if depths.size >= NORM_MIN_PIXELS else 1.
        normalized = np.clip(weight / max(ref, 1e-3), 0., 1.)
        if saturation is not None:
            normalized = np.where(valid, normalized * (1. + saturation) / (normalized + saturation), 0.)
        assert np.isfinite(normalized).all() and ((0. <= normalized) & (normalized <= 1.)).all()
        assert not normalized[~valid].any()
        return normalized.astype(np.float32), z0, ref

    w_sel, sel_z0, sel_ref = normalize(SEL_RANGE_Q50_MULTIPLIER, SEL_RANGE_FACTOR_FLOOR, SEL_NORM_QUANTILE)
    w_sat, sat_z0, sat_ref = normalize(SAT_RANGE_Q50_MULTIPLIER, SAT_RANGE_FACTOR_FLOOR,
                                      SAT_NORM_QUANTILE, SAT_STRENGTH_SAT_C)
    return w_sel, w_sat, dict(z_q50=q50, native_valid_pixels=int(depths.size),
        sel_range_z0=sel_z0, sat_range_z0=sat_z0, sel_norm_ref=sel_ref, sat_norm_ref=sat_ref)


def coefficient(native, flip, confidence, tta_valid, arm):
    from task011b_controller import coefficient_map, arm_config
    assert arm in NEW_ARMS
    a5, stats = coefficient_map(native, flip, confidence, tta_valid, arm_config('A5'))
    w_sel, w_sat, range_trace = adaptive_strength_dual(native, a5)
    return w_sel, w_sat, {**stats, **range_trace}


def _row_quantile(values, mask, counts, quantile):
    """Exact linear interpolation in each row's sorted valid prefix."""
    ordered = values.masked_fill(~mask, float('inf')).sort(dim=1).values
    position = (counts.clamp_min(1) - 1).to(torch.float64) * quantile
    index = position.to(torch.int64)
    lo = ordered.gather(1, index[:, None])[:, 0]
    hi = ordered.gather(1, position.ceil().to(torch.int64)[:, None])[:, 0]
    fraction = (position - index).to(values.dtype)
    return torch.lerp(lo, hi, fraction)


def _smoothstep(x):
    t = min(max(x, 0.), 1.)
    return t * t * (3. - 2. * t)


def agreement_factors(rho, z90):
    tau_agree = 1. - _smoothstep((rho - CONSISTENCY_MAD_LO) / (CONSISTENCY_MAD_HI - CONSISTENCY_MAD_LO))
    tau_range = _smoothstep((z90 - CONSISTENCY_Z90_LO) / (CONSISTENCY_Z90_HI - CONSISTENCY_Z90_LO))
    return tau_agree, tau_range


@torch.no_grad()
def causal_consistency_trust(disps, mono_disps, uncertainties):
    """Aggregate per-keyframe static-depth agreement on the supplied slots."""
    if disps.ndim != 3 or disps.shape != mono_disps.shape or disps.shape != uncertainties.shape:
        raise ValueError('Consistency inputs must share a [K, h, w] grid')
    d, m, u = (x.flatten(1) for x in (disps, mono_disps, uncertainties))
    k = d.shape[0]
    nonsky = torch.isfinite(m) & (m >= .020) & (m <= 5.)
    w_u = torch.clamp(1. / torch.clamp(45. * u - 35., min=.1), 0., 1.)
    static = nonsky & (w_u >= .5) & torch.isfinite(d) & (d > .020)
    lr = torch.log(d / m)
    agree = static & (lr.abs() <= CONSISTENCY_AGREE_LOG_THRESH)
    ns_count = nonsky.sum(dim=1)
    agree_count = agree.sum(dim=1)
    has_z90 = ns_count >= CONSISTENCY_MIN_PIXELS
    has_mad = agree_count >= CONSISTENCY_MIN_PIXELS
    if k >= CONSISTENCY_MIN_KEYFRAMES and d.shape[1] >= CONSISTENCY_MIN_PIXELS:
        z90s = _row_quantile(m.reciprocal(), nonsky, ns_count, .90)
        center = _row_quantile(lr, agree, agree_count, .50)
        mads = _row_quantile((lr - center[:, None]).abs(), agree, agree_count, .50)
        per_frame = torch.stack((mads.masked_fill(~has_mad, float('nan')),
                                 z90s.masked_fill(~has_z90, float('nan')))).cpu().numpy()
        valid_mads, valid_z90s = [row[np.isfinite(row)] for row in per_frame]
        n_mad, n_z90 = valid_mads.size, valid_z90s.size
    else:
        n_mad, n_z90 = torch.stack((has_mad.sum(), has_z90.sum())).cpu().tolist()

    warmup = min(n_mad, n_z90) < CONSISTENCY_MIN_KEYFRAMES
    rho = z90 = None
    tau = tau_agree = tau_range = 0.
    if not warmup:
        rho = float(np.median(valid_mads.astype(np.float64)))
        z90 = float(np.median(valid_z90s.astype(np.float64)))
        tau_agree, tau_range = agreement_factors(rho, z90)
        tau = min(max(tau_agree * tau_range, 0.), 1.)
    return tau, dict(consistency_tau=tau, consistency_tau_agree=tau_agree, consistency_tau_range=tau_range,
        consistency_rho=rho, consistency_z90=z90, consistency_valid_kf_mad=int(n_mad),
        consistency_valid_kf_z90=int(n_z90), consistency_confirmed_kf=k, consistency_warmup=warmup)


def simplex_weights(tau, tau_agree, tau_range):
    assert 0. <= tau_agree <= 1. and 0. <= tau_range <= 1.
    return 1. - tau_agree, tau_agree * (1. - tau_range), tau


def blend_budget_params(tau, *, tau_agree=None, tau_range=None,
                        clean_short_target=CLEAN_SHORT_BUDGET_TARGET,
                        clean_short_max=CLEAN_SHORT_BUDGET_MAX):
    assert 0. <= tau <= 1.
    if tau_agree is None or tau_range is None or tau_range == 1. or tau_agree == 0.:
        low = 1. - tau
        return (low * SEL_BUDGET_TARGET + tau * SAT_BUDGET_TARGET,
                low * SEL_BUDGET_MAX + tau * SAT_BUDGET_MAX,
                low * SEL_GAMMA_ABSOLUTE_CAP + tau * SAT_GAMMA_ABSOLUTE_CAP)
    conflict, short, long = simplex_weights(tau, tau_agree, tau_range)
    return (conflict * SEL_BUDGET_TARGET + short * clean_short_target + long * SAT_BUDGET_TARGET,
            conflict * SEL_BUDGET_MAX + short * clean_short_max + long * SAT_BUDGET_MAX,
            (1. - tau) * SEL_GAMMA_ABSOLUTE_CAP + tau * SAT_GAMMA_ABSOLUTE_CAP)


def minimum_budget_multiplier(tau_agree, tau_range, clean_short_min=CLEAN_SHORT_MIN_MULTIPLIER):
    if clean_short_min == 1. or tau_agree is None or tau_range is None or tau_range == 1. or tau_agree == 0.:
        return 1.
    short = tau_agree * (1. - tau_range)
    return (1. - short) * 1. + short * clean_short_min


def effective_gamma(base, mean_strength, tau, *, tau_agree=None, tau_range=None,
                    clean_short_target=CLEAN_SHORT_BUDGET_TARGET, clean_short_max=CLEAN_SHORT_BUDGET_MAX,
                    clean_short_min=CLEAN_SHORT_MIN_MULTIPLIER):
    budget_target, budget_max, gamma_cap = blend_budget_params(
        tau, tau_agree=tau_agree, tau_range=tau_range,
        clean_short_target=clean_short_target, clean_short_max=clean_short_max)
    floor = minimum_budget_multiplier(tau_agree, tau_range, clean_short_min)
    raw_multiplier = min(max(budget_target / max(mean_strength, 1e-4), floor), budget_max)
    return min(base * raw_multiplier, max(base, gamma_cap))


def budget_args(args, mean_strength, arm, *, tau=0., tau_agree=None, tau_range=None):
    assert arm in NEW_ARMS
    base = float(args[20])
    assert np.isfinite(base) and base > 0.
    if arm == SOFT_PURE:
        return args, 1.
    effective = effective_gamma(base, mean_strength, tau, tau_agree=tau_agree, tau_range=tau_range)
    changed = list(args)
    changed[20] = effective
    return tuple(changed), effective / base


def blend_strength(w_sel, w_sat, tau):
    return ((1. - tau) * w_sel + tau * w_sat).clamp(0., 1.)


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


def blended_slot_strength(timestamps, context, template, tau, *, tau_agree=None, tau_range=None):
    shape = template.shape[-2:]

    def align(key):
        fields = slot_fields(timestamps, context[key], shape)
        return torch.as_tensor(np.stack(fields), device=template.device)

    if (not USE_SHORT_UNIT_FIELD or tau_agree is None or tau_range is None
            or tau_range == 1. or tau_agree == 0.):
        if tau == 0.:
            return align('strength_sel_by_timestamp')
        if tau == 1.:
            return align('strength_sat_by_timestamp')
        return blend_strength(align('strength_sel_by_timestamp'), align('strength_sat_by_timestamp'), tau)

    conflict, short, long = simplex_weights(tau, tau_agree, tau_range)
    sel = align('strength_sel_by_timestamp')
    unit = align('strength_unit_by_timestamp')
    sat = align('strength_sat_by_timestamp')
    return (conflict * sel + short * unit + long * sat).clamp(0., 1.)


def load_candidate():
    path = Path(CADP_PATH)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == CADP_SHA256
    spec = importlib.util.spec_from_file_location('task011b_cadp_dr_c3414af6', str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install(arm, context, log, probe=None):
    from src.depth_video import DepthVideo

    native = DepthVideo.ba
    signature = inspect.signature(native)
    namespace = native.__globals__
    backend = namespace['droid_backends']
    candidate = load_candidate()
    context.setdefault('strength_sel_by_timestamp', {})
    context.setdefault('strength_sat_by_timestamp', {})
    context.setdefault('strength_unit_by_timestamp', {})
    context['native_video_ba'] = native
    active_video = None
    parity_done = budget_probe_done = False
    last_timestamps = None
    strength = None
    gate_stats = budget_stats = None
    tau = 0.
    calls = 0

    class Proxy:
        def __getattr__(self, name):
            return getattr(backend, name)

        def ba(self, *args):
            nonlocal parity_done, budget_probe_done, last_timestamps, strength, calls
            nonlocal tau, gate_stats, budget_stats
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
            refreshed = timestamps != last_timestamps
            gate_seconds = 0.
            if refreshed:
                # The newest slot may still be initialized to a flat disparity.
                # Use confirmed slots for the gate and for the budget statistic.
                k = max(n - 1, 0)
                mark = time.perf_counter()
                tau, gate_stats = causal_consistency_trust(args[1][:k], args[3][:k], args[6][:k])
                gate_seconds = time.perf_counter() - mark
                agreement, depth = gate_stats['consistency_tau_agree'], gate_stats['consistency_tau_range']
                strength = torch.zeros_like(video.disps)
                strength[:n].copy_(blended_slot_strength(timestamps, context, video.disps, tau,
                    tau_agree=agreement, tau_range=depth))
                sample = strength[:k][args[3][:k] > 0]
                mean = float(sample.mean().item()) if sample.numel() else 0.
                conflict, short, long = simplex_weights(tau, agreement, depth)
                target, limit, cap = blend_budget_params(tau, tau_agree=agreement, tau_range=depth)
                budget_stats = dict(mean_strength_valid=mean,
                    min_strength_valid=float(sample.min().item()) if sample.numel() else 0.,
                    max_strength_valid=float(sample.max().item()) if sample.numel() else 0.,
                    eligible_pixels=int(sample.numel()), strength_pixels=int(sample.numel()),
                    budget_target_eff=target, budget_max_eff=limit,
                    min_budget_multiplier_eff=minimum_budget_multiplier(agreement, depth), gamma_cap_eff=cap,
                    w_conflict=conflict, w_short=short, w_long=long)
                last_timestamps = timestamps
            modified, multiplier = budget_args(args, budget_stats['mean_strength_valid'], arm, tau=tau,
                tau_agree=gate_stats['consistency_tau_agree'], tau_range=gate_stats['consistency_tau_range'])
            if probe is not None and not budget_probe_done:
                endpoints = {}
                for label, endpoint, factors in (
                    ('conflict', 0., {}),
                    ('clean_short_a', 0., dict(tau_agree=1., tau_range=0.)),
                    ('clean_long', 1., {}),
                ):
                    field = torch.zeros_like(strength)
                    field[:n].copy_(blended_slot_strength(timestamps, context, video.disps, endpoint, **factors))
                    endpoints[label] = field
                endpoints['clean_short_b'] = endpoints['conflict']
                probe.verify_budget(args, modified, multiplier, candidate, endpoints)
                budget_probe_done = True
            result = candidate.ba(*modified, strength, True, False)
            log('ONLINE_BA_CALLS.jsonl', dict(call=calls, phase=phase, intervention=True, arm=arm,
                iterations=int(args[15]), motion_only=bool(args[23]), metric_depth_reg=bool(video.metric_depth_reg),
                gamma_data=float(args[18]), gamma_prior=float(args[19]), gamma_depth=float(args[20]),
                gamma_depth_base=float(args[20]), gamma_depth_effective=float(modified[20]), k_budget=multiplier,
                enable_update_uncer=bool(args[25]), enable_udba=bool(args[26]), geometry_enable=False,
                keyframe_input_indices=[int(x) for x in timestamps], original_U_and_geometric_weights_forwarded=True,
                dispatch='CADP_DR', consistency_refreshed=refreshed, consistency_gate_seconds=gate_seconds,
                **gate_stats, **budget_stats))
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

