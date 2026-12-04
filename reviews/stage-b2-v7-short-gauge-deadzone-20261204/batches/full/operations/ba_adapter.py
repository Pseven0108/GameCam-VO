"""B1d Final BA with an independent Top25 similarity gauge."""
import math
import sys

import torch
from final_telemetry import FinalKernelObserver
from online_prior import (blend_budget_params, blended_slot_strength, causal_consistency_trust,
                          effective_gamma, minimum_budget_multiplier, simplex_weights)
from protocol import (CLEAN_SHORT_GAUGE_LOG_DEADZONE, GAUGE_LOG_DEADZONE,
                      NEW_ARMS, SCHEDULES, SOFT_ARMS, SOFT_GENTLE, USE_SHORT_UNIT_FIELD)

ARMS = NEW_ARMS

def clean_static(m_orig, d_pre, uncertainty):
    """Compute one fixed Pass-1 mask, including the two specified fallbacks."""
    w_uncer = torch.clamp(1.0 / torch.clamp(45.0 * uncertainty - 35.0, min=0.1), 0.0, 1.0)
    nonsky = torch.isfinite(m_orig) & (m_orig >= 0.020) & (m_orig <= 5.0)
    static_px = nonsky & (w_uncer >= 0.5)
    agree_px = static_px & torch.isfinite(d_pre) & (d_pre > 0.020) & (
        torch.abs(torch.log(m_orig.clamp_min(1e-6) / d_pre.clamp_min(1e-6))) <= 1.25)
    ns_count = nonsky.sum((1, 2))
    static_count = static_px.sum((1, 2))
    ns_static_frac = torch.where(ns_count >= 64, static_count / ns_count.clamp_min(1), 0.0)
    frame_ok_raw = ns_static_frac >= 0.45
    frame_fallback = int(frame_ok_raw.sum()) < 3
    frame_ok = torch.ones_like(frame_ok_raw) if frame_fallback else frame_ok_raw
    mask = agree_px & frame_ok[:, None, None]
    sequence_fallback = int(mask.sum()) < 64
    if sequence_fallback:
        mask = static_px.clone()
    return mask, dict(ns_static_frac=ns_static_frac.detach().cpu().tolist(),
        frame_ok_raw=frame_ok_raw.detach().cpu().tolist(),
        frame_gate_disabled=frame_fallback, sequence_static_fallback=sequence_fallback,
        pass1_frame_kept=int(mask.flatten(1).any(1).sum()), pass1_px_kept=int(mask.sum()),
        total_pixels=mask.numel(), agree_log_thresh=1.25, nonsky_px=int(nonsky.sum()),
        static_px=int(static_px.sum()), agree_px=int(agree_px.sum()))


def filter_reliable_anchors(mask_cs, strength, mono_disparity, *, top50=False):
    """Select anchors within CleanStatic per frame, preserving ties at the quantile."""
    if mask_cs.shape != strength.shape or mask_cs.shape != mono_disparity.shape:
        raise ValueError('Prior weight grid differs from the active Final BA slots')
    if not torch.isfinite(strength).all() or (strength < 0).any() or (strength > 1).any():
        raise ValueError('Invalid online reliability supplied to Final BA')

    raw_counts = mask_cs.flatten(1).sum(1)
    frames = (raw_counts >= 16).nonzero().flatten().cpu().tolist()

    def select(quantile):
        filtered = torch.zeros_like(mask_cs)
        for k in frames:
            candidate = mask_cs[k]
            cutoff = torch.quantile(strength[k][candidate], quantile)
            filtered[k] = candidate & (strength[k] >= cutoff)
        return filtered

    weighted = None if top50 else select(.75)
    top25_count = None if top50 else int(weighted.sum().item())
    top50_count = None
    mode = 'top25'
    if top50 or top25_count < 256:
        mode = 'top50'
        weighted = select(.50)
        top50_count = int(weighted.sum().item())
        if top50_count < 64:
            weighted = mask_cs
            mode = 'cs_raw_fallback'

    def median_depth(mask):
        disparity = mono_disparity[mask]
        if not disparity.numel():
            return None
        assert torch.isfinite(disparity).all() and (disparity > 0).all()
        return float(disparity.reciprocal().median().item())

    assert not (weighted & ~mask_cs).any()
    stats = dict(filter_mode=mode, pass1_px_cs_raw=int(raw_counts.sum().item()),
                 pass1_px_kept=int(weighted.sum().item()), pass1_px_top25=top25_count,
                 pass1_px_top50=top50_count, pass1_frame_kept=int(weighted.flatten(1).any(1).sum().item()),
                 pass1_z_med_cs_raw=median_depth(mask_cs), pass1_z_med_filtered=median_depth(weighted),
                 eligible_frames=len(frames))
    return weighted, stats


def masked_strength(template, strength, mask):
    """Scatter the prior weights into active slots with exact zeros elsewhere."""
    out = torch.zeros_like(template)
    out[:len(mask)] = torch.where(mask, strength, 0.)
    sample = out[:len(mask)]
    assert torch.isfinite(sample).all() and (sample >= 0).all() and (sample <= 1).all()
    assert not sample[~mask].any()
    return out


def effective_gauge_deadzone(w_short):
    assert 0. <= w_short <= 1.
    if w_short == 0.:
        return GAUGE_LOG_DEADZONE
    return (1. - w_short) * GAUGE_LOG_DEADZONE + w_short * CLEAN_SHORT_GAUGE_LOG_DEADZONE


def restore_similarity(video, n, d_p1, gauge_anchors, mask_cs, *, log_deadzone=GAUGE_LOG_DEADZONE):
    """Use CleanStatic consensus when the two valid gauge estimates disagree."""
    live = video.disps[:n]
    finite = torch.isfinite(live) & (live > 1e-4)

    def estimate(mask):
        valid = mask & finite
        count = int(valid.sum())
        if count < 64:
            return count, None, None
        denominator = d_p1[valid]
        assert torch.isfinite(denominator).all() and (denominator > 0).all()
        raw = torch.median(live[valid] / denominator)
        return count, float(raw.item()), float(raw.clamp(.05,20.).item())

    count_t25, raw_t25, s_t25 = estimate(gauge_anchors)
    count_cs, raw_cs, s_cs = estimate(mask_cs)
    disagreement = abs(math.log(s_t25 / s_cs)) if s_t25 is not None and s_cs is not None else None
    fallback = disagreement is not None and disagreement > .05
    count, raw, scale = (count_cs, raw_cs, s_cs) if fallback else (count_t25, raw_t25, s_t25)
    source = 'clean_static_consensus_fallback' if fallback else 'top25'
    applied = 1.
    deadzone = False
    if scale is None:
        scale = 1.
    else:
        deadzone = abs(math.log(scale)) <= log_deadzone
        if not deadzone:
            with video.get_lock():
                video.disps[:n] /= scale
                video.disps_up[:n] /= scale
                video.poses[:n, :3] *= scale
                video.set_dirty(0, n)
            applied = scale
    return dict(s_restore_raw=raw, s_restore=scale, applied_scale=applied,
                gauge_valid_pixels=count, gauge_applied=raw is not None and not deadzone,
                deadzone_skipped=deadzone, gauge_log_deadzone=log_deadzone, gauge_log_deadzone_base=GAUGE_LOG_DEADZONE,
                gauge_selection_source=source, gauge_t25_valid_pixels=count_t25,
                gauge_cs_valid_pixels=count_cs, s_t25=s_t25, s_cs=s_cs,
                s_t25_raw=raw_t25, s_cs_raw=raw_cs, gauge_abs_log_disagreement=disagreement,
                gauge_consensus_log_limit=.05)


def consensus_pass1_gamma(base, mean_strength, *, tau=0., tau_agree=None, tau_range=None):
    """Use the same budget interpolation as online Local BA."""
    return effective_gamma(float(base), mean_strength, tau, tau_agree=tau_agree, tau_range=tau_range)


def make_backend(backend_cls, empty_cache, font_color, arm, context, log,
                 native_ba, kernel):
    pass1_steps, free_steps, gamma_limit = SCHEDULES[arm]
    soft = arm in SOFT_ARMS
    consensus = arm == SOFT_GENTLE
    namespace = native_ba.__globals__

    @torch.no_grad()
    def backend(self):
        self.printer.print('Final Global BA Triggered! [B1d]', font_color)
        v = self.video
        params = v.cfg['tracking']['uncertainty_params']
        orig_gamma = params['gamma_depth']
        orig_metric = v.metric_depth_reg
        orig_prior = v.mono_disps
        orig_method = getattr(type(v), 'ba', None)
        orig_binding = namespace['droid_backends']
        assert orig_binding.ba is kernel
        assert 'soft_final_plan' not in context
        n = int(v.counter.value)
        assert n > 0
        m_orig = orig_prior[:n].clone()
        d_pre = v.disps[:n].clone()
        mask_cs, stats = clean_static(m_orig,d_pre,v.uncertainties[:n].clone())
        timestamps = v.timestamp[:n].detach().cpu().tolist()
        tau_final, gate_stats = causal_consistency_trust(d_pre, m_orig, v.uncertainties[:n])
        agreement, depth = gate_stats['consistency_tau_agree'], gate_stats['consistency_tau_range']
        gauge_strength = blended_slot_strength(timestamps, context, m_orig, tau_final)
        strength = gauge_strength if (not USE_SHORT_UNIT_FIELD or depth == 1. or agreement == 0.) else blended_slot_strength(
            timestamps, context, m_orig, tau_final, tau_agree=agreement, tau_range=depth)
        conflict, short, long = simplex_weights(tau_final, agreement, depth)
        target, limit, cap = blend_budget_params(tau_final, tau_agree=agreement, tau_range=depth)
        stats.update(gate_stats, budget_target_eff=target, budget_max_eff=limit,
                     min_budget_multiplier_eff=minimum_budget_multiplier(agreement, depth), gamma_cap_eff=cap,
                     w_conflict=conflict, w_short=short, w_long=long)
        gauge_anchors, gauge_stats = filter_reliable_anchors(mask_cs, gauge_strength, m_orig)
        if soft:
            mask = mask_cs
            z = m_orig[mask].reciprocal()
            median_depth = float(z.median()) if z.numel() else None
            stats.update(filter_mode='clean_static_soft', pass1_px_cs_raw=int(mask.sum()),
                         pass1_z_med_cs_raw=median_depth, pass1_z_med_filtered=median_depth)
        else:
            mask, selection = filter_reliable_anchors(mask_cs, strength, m_orig, top50=True)
            stats.update(selection)
        stats.update(gauge_filter_mode=gauge_stats['filter_mode'],
                     gauge_anchor_px=gauge_stats['pass1_px_kept'],
                     gauge_top25_px=gauge_stats['pass1_px_top25'],
                     gauge_top50_px=gauge_stats['pass1_px_top50'])
        assert not (mask & ~mask_cs).any()
        weight = masked_strength(v.disps, strength, mask)
        selected = weight[:n][mask]
        stats.update(strength_mask_bounded=True, strength_zero_outside_clean_static=True,
                     strength_positive_px=int((selected > 0).sum()),
                     strength_mean=float(selected.mean()) if selected.numel() else 0.,
                     pass1_unit_strength_pixels=int((selected == 1.).sum()))
        isolated = torch.zeros_like(orig_prior) if soft else orig_prior.clone()
        isolated[:n] = torch.where(mask, m_orig, 0.)
        keys = ('final_pass','final_role','orig_gamma','route2_stats','soft_final_plan')
        before = {k: context[k] for k in keys if k in context}
        profile_before = sys.getprofile()
        gamma = float(orig_gamma) if soft else min(float(orig_gamma), gamma_limit)
        if consensus:
            gamma = consensus_pass1_gamma(orig_gamma, stats['strength_mean'], tau=tau_final,
                                          tau_agree=agreement, tau_range=depth)
        schedule = dict(pass1_steps=pass1_steps, pass2_calls=[free_steps],
                        gamma_depth_pass1=gamma, gamma_pass1_multiplier=gamma/float(orig_gamma))

        def log_final_call(name, row):
            if row.get('dispatch') == 'CADP_DR_FINAL_PASS1':
                row = dict(row, gamma_depth_base=float(orig_gamma),
                           gamma_pass1_multiplier=schedule['gamma_pass1_multiplier'])
            log(name,row)

        profiler = FinalKernelObserver(native_ba, kernel, v, context, log_final_call)
        pre_med = float(d_pre.median())
        try:
            # The frozen dispatcher verifies this expected in-scope CUDA argument.
            context.update(orig_gamma=gamma if soft else orig_gamma, route2_stats=stats)
            v.mono_disps = isolated
            v.metric_depth_reg = True
            params['gamma_depth'] = gamma
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_ENTER', arm=arm, n=n,
                gamma_depth_config=float(orig_gamma), pre_final_disp_med=pre_med, **schedule, **stats))
            self.ba = backend_cls(self.droid_net, v, self.cfg)
            empty_cache()
            sys.setprofile(profiler)
            context.update(final_pass=1, final_role='PASS1_ANCHOR')
            if soft:
                context['soft_final_plan'] = dict(video=v, strength=weight, observer=profiler)
            udba = self.cfg['tracking']['frontend']['enable_opt_dyn_mask']
            self.ba.dense_ba(pass1_steps, enable_udba=udba)
            context.pop('soft_final_plan', None)
            assert namespace['droid_backends'] is orig_binding and orig_binding.ba is kernel
            d_p1 = v.disps[:n].clone()
            gauge_mask = gauge_anchors & torch.isfinite(d_p1) & (d_p1 > .020)

            v.metric_depth_reg = False
            params['gamma_depth'] = 0.
            v.mono_disps = orig_prior
            context.update(final_pass=2, final_role='PASS2_FREE', orig_gamma=orig_gamma)
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FREE_PASS_ENTER', final_pass=2,
                final_role='PASS2_FREE', steps=free_steps, metric_depth_reg=False,
                gamma_depth_effective=0., **schedule))
            empty_cache()
            self.ba.dense_ba(free_steps, enable_udba=udba, save_edges_weights=False)

            dispatch = 'CADP_DR_FINAL_PASS1' if soft else 'FROZEN_NATIVE'
            assert [row['dispatch'] for row in profiler.calls] == [dispatch]*pass1_steps + ['FROZEN_NATIVE']*free_steps
            deadzone_eff = effective_gauge_deadzone(short) if consensus else GAUGE_LOG_DEADZONE
            gauge = restore_similarity(v, n, d_p1, gauge_mask, mask_cs if consensus else gauge_mask,
                                       log_deadzone=deadzone_eff)
            log('BA_CALLS.jsonl', dict(event='GAUGE_RESTORE', phase='FINAL_GLOBAL_BA', final_pass=2,
                **gauge, **schedule, final_w_short=short, pass1_frame_kept=stats['pass1_frame_kept'],
                pass1_px_kept=stats['pass1_px_kept'], gauge_anchor_mask='INDEPENDENT_TOP25_CLEAN_STATIC',
                gauge_filter_mode=stats['gauge_filter_mode'], gauge_anchor_px=stats['gauge_anchor_px'],
                filter_mode=stats['filter_mode']))
            final = v.disps[:n]
            assert torch.isfinite(final).all() and torch.isfinite(v.disps_up[:n]).all()
            assert torch.isfinite(v.poses[:n]).all()
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_EXIT', arm=arm,
                pre_final_disp_med=pre_med, pass1_disp_med=float(d_p1.median()),
                final_disp_med=float(final.median()),
                final_over_pre_median_ratio=float((final/d_pre.clamp_min(1e-6)).median()),
                final_median_over_pre_median=float(final.median())/max(pre_med,1e-6),
                actual_kernel_calls=len(profiler.calls), gamma_depth_final=params['gamma_depth'],
                metric_depth_reg=bool(v.metric_depth_reg), **schedule, **stats, **gauge))
            self.printer.print('Final Global BA Done! [B1d]', font_color)
        finally:
            sys.setprofile(profile_before)
            v.mono_disps = orig_prior
            params['gamma_depth'] = orig_gamma
            v.metric_depth_reg = orig_metric
            for key in keys:
                context.pop(key, None)
            context.update(before)
            binding_restored = namespace['droid_backends'] is orig_binding and orig_binding.ba is kernel
            method_restored = getattr(type(v), 'ba', None) is orig_method
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_RESTORED',
                prior_storage_restored=v.mono_disps is orig_prior,
                prior_values_restored=bool(torch.allclose(v.mono_disps[:n],m_orig,equal_nan=True,rtol=0,atol=0)),
                gamma_depth=float(params['gamma_depth']), metric_depth_reg=bool(v.metric_depth_reg),
                profiler_restored=sys.getprofile() is profile_before,
                DepthVideo_ba_restored=method_restored, native_binding_restored=binding_restored,
                soft_context_restored='soft_final_plan' not in context, native_entry_points_replaced=False))
            assert binding_restored and method_restored
        context['tau_final'] = tau_final
        context['final_consistency_factors'] = (agreement, depth)
    return backend


def install(arm,context,log):
    import droid_backends
    from src.depth_video import DepthVideo
    from src.slam import SLAM
    from src.backend import Backend
    from src.utils.Printer import FontColor
    SLAM.backend=make_backend(Backend,torch.cuda.empty_cache,FontColor.TRACKER,
                              arm,context,log,DepthVideo.ba,droid_backends.ba)


