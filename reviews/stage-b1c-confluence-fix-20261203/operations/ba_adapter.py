"""B1c Final BA adapter using the frozen CleanStatic candidates and online reliability."""
import sys

import numpy as np
import torch
from final_telemetry import FinalKernelObserver
from online_prior import slot_fields
from protocol import SCHEDULES, TOP25_ARMS

ARMS = TOP25_ARMS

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


def filter_reliable_anchors(mask_cs, strength, mono_disparity):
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

    weighted = select(.75)
    top25_count = int(weighted.sum().item())
    top50_count = None
    mode = 'top25'
    if top25_count < 256:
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


def restore_similarity(video, n, d_p1, gauge_mask):
    """A single similarity gauge change preserves every projective residual."""
    valid_g = gauge_mask & torch.isfinite(video.disps[:n]) & (video.disps[:n] > 1e-4)
    count = int(valid_g.sum())
    scale = 1.0
    if count >= 64:
        scale = float(torch.median(video.disps[:n][valid_g] / d_p1[valid_g]).clamp(0.05, 20.0).item())
        with video.get_lock():
            video.disps[:n] /= scale
            video.disps_up[:n] /= scale
            video.poses[:n, :3] *= scale
            video.set_dirty(0, n)
    return dict(s_restore=scale, gauge_valid_pixels=count, gauge_applied=count >= 64)


def make_backend(backend_cls, empty_cache, font_color, arm, context, log,
                 native_ba, kernel):
    assert arm in ARMS
    pass1_steps, free_steps, gamma_limit = SCHEDULES[arm]
    pass2_calls = [free_steps]
    assert pass1_steps + free_steps == 19

    @torch.no_grad()
    def backend(self):
        self.printer.print('Final Global BA Triggered! [B1c Top25]',font_color)
        v=self.video;params=v.cfg['tracking']['uncertainty_params']
        orig_gamma=params['gamma_depth'];orig_metric=v.metric_depth_reg;orig_prior=v.mono_disps
        n=int(v.counter.value);assert n>0
        m_orig=orig_prior[:n].clone();d_pre=v.disps[:n].clone()
        mask_cs,stats=clean_static(m_orig,d_pre,v.uncertainties[:n].clone())
        timestamps=v.timestamp[:n].detach().cpu().tolist()
        fields=slot_fields(timestamps,context['strength_by_timestamp'],m_orig.shape[-2:])
        strength=torch.as_tensor(np.stack(fields), device=m_orig.device)
        mask,selection=filter_reliable_anchors(mask_cs,strength,m_orig)
        stats.update(selection)
        isolated=orig_prior.clone();isolated[:n]=torch.where(mask,m_orig,torch.zeros_like(m_orig))
        keys=('final_pass','final_role','orig_gamma','route2_stats','final_kernel_calls')
        before={k:(k in context,context.get(k)) for k in keys}
        profile_before=sys.getprofile()
        profiler=FinalKernelObserver(native_ba,kernel,v,context,log)
        context.update(orig_gamma=orig_gamma,route2_stats=stats,final_kernel_calls=0)
        schedule=dict(pass1_steps=pass1_steps,pass2_calls=list(pass2_calls),
            gamma_depth_pass1=min(float(orig_gamma),gamma_limit))
        pre_med=float(d_pre.median())
        try:
            v.mono_disps=isolated;v.metric_depth_reg=True
            params['gamma_depth']=schedule['gamma_depth_pass1']
            log('ROUTE2_FILTER_STATS.jsonl',dict(event='FINAL_ENTER',arm=arm,n=n,
                gamma_depth_config=float(orig_gamma),pre_final_disp_med=pre_med,**schedule,**stats))
            self.ba=backend_cls(self.droid_net,v,self.cfg)
            empty_cache();sys.setprofile(profiler)
            context.update(final_pass=1,final_role='PASS1_ANCHOR')
            self.ba.dense_ba(pass1_steps,enable_udba=self.cfg['tracking']['frontend']['enable_opt_dyn_mask'])
            d_p1=v.disps[:n].clone()
            gauge_mask=mask & torch.isfinite(d_p1) & (d_p1>.020)
            v.metric_depth_reg=False;params['gamma_depth']=0.;v.mono_disps=orig_prior
            for i,steps in enumerate(pass2_calls):
                context.update(final_pass=i+2,final_role='PASS2_FREE' if len(pass2_calls)==1 else ('PASS2A_FREE' if i==0 else 'PASS2B_FREE'))
                log('ROUTE2_FILTER_STATS.jsonl',dict(event='FREE_PASS_ENTER',
                    final_pass=i+2,final_role=context['final_role'],steps=steps,
                    metric_depth_reg=False,gamma_depth_effective=0.,**schedule))
                empty_cache()
                kwargs=dict(enable_udba=self.cfg['tracking']['frontend']['enable_opt_dyn_mask'])
                if i==len(pass2_calls)-1:kwargs['save_edges_weights']=False
                self.ba.dense_ba(steps,**kwargs)
            assert len(profiler.calls)==pass1_steps+sum(pass2_calls)
            gauge=restore_similarity(v,n,d_p1,gauge_mask)
            log('BA_CALLS.jsonl',dict(event='GAUGE_RESTORE',phase='FINAL_GLOBAL_BA',
                final_pass=len(pass2_calls)+1,**gauge,**schedule,
                pass1_frame_kept=stats['pass1_frame_kept'],pass1_px_kept=stats['pass1_px_kept'],
                gauge_anchor_mask='FILTERED_PASS1_MASK',filter_mode=stats['filter_mode']))
            final=v.disps[:n]
            assert torch.isfinite(final).all() and torch.isfinite(v.poses[:n]).all()
            log('ROUTE2_FILTER_STATS.jsonl',dict(event='FINAL_EXIT',arm=arm,
                pre_final_disp_med=pre_med,pass1_disp_med=float(d_p1.median()),
                final_disp_med=float(final.median()),
                final_over_pre_median_ratio=float((final/d_pre.clamp_min(1e-6)).median()),
                final_median_over_pre_median=float(final.median())/max(pre_med,1e-6),
                actual_kernel_calls=len(profiler.calls),gamma_depth_final=params['gamma_depth'],
                metric_depth_reg=bool(v.metric_depth_reg),**schedule,**stats,**gauge))
            self.printer.print('Final Global BA Done! [B1c Top25]',font_color)
        finally:
            sys.setprofile(profile_before)
            v.mono_disps=orig_prior;params['gamma_depth']=orig_gamma;v.metric_depth_reg=orig_metric
            for key,(existed,value) in before.items():
                if existed:context[key]=value
                else:context.pop(key,None)
            log('ROUTE2_FILTER_STATS.jsonl',dict(event='FINAL_RESTORED',
                prior_storage_restored=v.mono_disps.data_ptr()==orig_prior.data_ptr(),
                prior_values_restored=bool(torch.allclose(v.mono_disps[:n],m_orig,equal_nan=True,rtol=0,atol=0)),
                gamma_depth=float(params['gamma_depth']),metric_depth_reg=bool(v.metric_depth_reg),
                profiler_restored=sys.getprofile() is profile_before,native_entry_points_replaced=False))
    return backend


def install(arm,context,log):
    import droid_backends
    from src.depth_video import DepthVideo
    from src.slam import SLAM
    from src.backend import Backend
    from src.utils.Printer import FontColor
    SLAM.backend=make_backend(Backend,torch.cuda.empty_cache,FontColor.TRACKER,
                              arm,context,log,DepthVideo.ba,droid_backends.ba)


