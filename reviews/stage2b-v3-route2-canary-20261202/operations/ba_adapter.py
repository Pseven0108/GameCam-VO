"""Two final-only Route-2 experiments; the frozen online solver is untouched.

The frozen DROID-W calls its disparity prior ``mono_disps`` and reads the
depth coefficient from cfg['tracking']['uncertainty_params']['gamma_depth'].
These are the actual counterparts of disps_sens / gamma_metric_depth in
the approved algorithm. Only SLAM.backend is replaced by install().
"""
import torch

ARMS = ('R2v3_M3D_CleanPass1_FreePass2Gauge', 'R2v3_M3D_CleanMicroTail')
API_MAP = {'disps_sens': 'video.mono_disps',
           'gamma_metric_depth': "video.cfg['tracking']['uncertainty_params']['gamma_depth']"}


def clean_static(m_orig, d_pre, uncertainty):
    """Compute one fixed Pass-1 mask, including the two specified fallbacks."""
    w_uncer = torch.clamp(1.0 / torch.clamp(45.0 * uncertainty - 35.0, min=0.1), 0.0, 1.0)
    nonsky = torch.isfinite(m_orig) & (m_orig >= 0.020) & (m_orig <= 5.0)
    static_px = nonsky & (w_uncer >= 0.5)
    agree_px = static_px & torch.isfinite(d_pre) & (d_pre > 0.020) & (
        torch.abs(torch.log(m_orig.clamp_min(1e-6) / d_pre.clamp_min(1e-6))) <= 0.50)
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
        total_pixels=mask.numel(), nonsky_px=int(nonsky.sum()),
        static_px=int(static_px.sum()), agree_px=int(agree_px.sum()))


def micro_tail_mask(pass1_mask, m_orig, d_p1):
    mask = pass1_mask & torch.isfinite(d_p1) & (d_p1 > 0.020) & (
        torch.abs(torch.log(m_orig.clamp_min(1e-6) / d_p1.clamp_min(1e-6))) <= 0.40)
    fallback = int(mask.sum()) < 64
    return (pass1_mask.clone() if fallback else mask), fallback


def restore_similarity(video, n, d_p1, gauge_mask):
    """A single similarity gauge change preserves every projective residual."""
    valid_g = gauge_mask & torch.isfinite(video.disps[:n]) & (video.disps[:n] > 1e-4)
    count = int(valid_g.sum())
    scale = 1.0
    if count >= 64:
        scale = float(torch.median(video.disps[:n][valid_g] / d_p1[valid_g]).clamp(0.1, 10.0).item())
        with video.get_lock():
            video.disps[:n] /= scale
            video.disps_up[:n] /= scale
            video.poses[:n, :3] *= scale
            video.set_dirty(0, n)
    return dict(s_restore=scale, gauge_valid_pixels=count, gauge_applied=count >= 64)


def make_backend(backend_cls, empty_cache, font_color, arm, context, log):
    assert arm in ARMS

    @torch.no_grad()
    def backend(self):
        self.printer.print('Final Global BA Triggered! [Route2 v3]', font_color)
        v = self.video
        params = v.cfg['tracking']['uncertainty_params']
        orig_gamma = params['gamma_depth']
        orig_metric = v.metric_depth_reg
        orig_prior_tensor = v.mono_disps
        n = int(v.counter.value)
        assert n > 0
        m_orig = orig_prior_tensor[:n].clone()
        d_pre = v.disps[:n].clone()
        uncertainty = v.uncertainties[:n].clone()
        pass1_mask, stats = clean_static(m_orig, d_pre, uncertainty)
        original_context = {k: (k in context, context.get(k)) for k in
                            ('final_pass', 'final_anchor_active', 'route2_stats')}
        # Use an isolated full-buffer clone; original prior values and storage
        # remain available for restoration even when either dense BA raises.
        masked_prior = orig_prior_tensor.clone()
        masked_prior[:n] = torch.where(pass1_mask, m_orig, torch.zeros_like(m_orig))
        pre_med = float(d_pre.median())
        context['final_anchor_active'] = True
        context['route2_stats'] = stats
        gauge = dict(s_restore=1.0, gauge_valid_pixels=0, gauge_applied=False)
        try:
            v.mono_disps = masked_prior
            v.metric_depth_reg = True
            params['gamma_depth'] = min(float(orig_gamma), 0.001)
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_ENTER', arm=arm, n=n,
                pre_final_disp_med=pre_med, gamma_depth_config=float(orig_gamma),
                gamma_depth_pass1=params['gamma_depth'], **stats))
            self.ba = backend_cls(self.droid_net, v, self.cfg)
            empty_cache()
            context['final_pass'] = 1
            self.ba.dense_ba(7, enable_udba=self.cfg['tracking']['frontend']['enable_opt_dyn_mask'])
            d_p1 = v.disps[:n].clone()
            if arm == ARMS[0]:
                gauge_mask = pass1_mask & torch.isfinite(d_p1) & (d_p1 > 0.020)
                v.metric_depth_reg = False
                params['gamma_depth'] = 0.0
                v.mono_disps = orig_prior_tensor
                pass2_px = 0
                refilter_fallback = False
            else:
                pass2_mask, refilter_fallback = micro_tail_mask(pass1_mask, m_orig, d_p1)
                masked_prior[:n] = torch.where(pass2_mask, m_orig, torch.zeros_like(m_orig))
                v.metric_depth_reg = True
                params['gamma_depth'] = min(float(orig_gamma), 0.00008)
                pass2_px = int(pass2_mask.sum())
            context['route2_stats'] = dict(stats, pass2_px_kept=pass2_px,
                pass2_refilter_fallback=refilter_fallback)
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='PASS2_ENTER', arm=arm,
                gamma_depth=params['gamma_depth'], metric_depth_reg=bool(v.metric_depth_reg),
                **context['route2_stats']))
            empty_cache()
            context['final_pass'] = 2
            self.ba.dense_ba(12, enable_udba=self.cfg['tracking']['frontend']['enable_opt_dyn_mask'],
                             save_edges_weights=False)
            if arm == ARMS[0]:
                gauge = restore_similarity(v, n, d_p1, gauge_mask)
                log('BA_CALLS.jsonl', dict(event='GAUGE_RESTORE', phase='FINAL_GLOBAL_BA',
                    final_pass=2, **gauge, **stats))
            final = v.disps[:n]
            assert torch.isfinite(final).all(), 'Nonfinite final disparities'
            assert torch.isfinite(v.poses[:n]).all(), 'Nonfinite final poses'
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_EXIT', arm=arm,
                pre_final_disp_med=pre_med, pass1_disp_med=float(d_p1.median()),
                final_disp_med=float(final.median()),
                final_over_pre_median_ratio=float((final / d_pre.clamp_min(1e-6)).median()),
                final_median_over_pre_median=float(final.median()) / max(pre_med, 1e-6),
                gamma_depth_final=params['gamma_depth'], metric_depth_reg=bool(v.metric_depth_reg),
                **context['route2_stats'], **gauge))
            self.printer.print('Final Global BA Done! [Route2 v3]', font_color)
        finally:
            v.mono_disps = orig_prior_tensor
            params['gamma_depth'] = orig_gamma
            v.metric_depth_reg = orig_metric
            for key, (existed, value) in original_context.items():
                if existed:
                    context[key] = value
                else:
                    context.pop(key, None)
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_RESTORED',
                prior_storage_restored=v.mono_disps.data_ptr() == orig_prior_tensor.data_ptr(),
                prior_values_restored=bool(torch.allclose(v.mono_disps[:n], m_orig, equal_nan=True,
                                                          rtol=0, atol=0)),
                gamma_depth=float(params['gamma_depth']), metric_depth_reg=bool(v.metric_depth_reg)))

    return backend


def install(arm, context, log):
    from src.slam import SLAM
    from src.backend import Backend
    from src.utils.Printer import FontColor
    SLAM.backend = make_backend(Backend, torch.cuda.empty_cache, FontColor.TRACKER,
                                arm, context, log)
