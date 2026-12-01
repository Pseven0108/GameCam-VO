"""Route 2 hooks around frozen DepthVideo.ba and SLAM.backend.

The original Python BA method still formats and dispatches every CUDA call.
Only its disps_sens argument is replaced by a separate full-buffer tensor;
native priors, U/W arguments and compiled code are never rewritten.
"""
import inspect
import math
from functools import wraps

ARMS = ('R2_M3D_PixelFinal', 'R2_DA3_PixelFinal', 'R2_DA3_ScaleTether')


def filter_prior(mono, disp, uncertainty, weight, inv_ii, steps,
                 enable_udba, uncertainty_aware, tether, state):
    """Pure tensor filter, usable on CPU with the same code as CUDA runs."""
    import torch
    n, h, w = mono.shape
    valid = torch.isfinite(mono) & (mono > 0) & (mono <= 5.)
    if enable_udba and uncertainty_aware:
        wu = (1. / (45. * uncertainty - 35.).clamp_min(.1)).clamp(0., 1.)
    else:
        wu = torch.ones_like(mono)
    edge = (weight[:, 0] + weight[:, 1]) * wu[inv_ii]
    summed = torch.zeros_like(mono)
    summed.index_add_(0, inv_ii, edge)
    deg = torch.bincount(inv_ii, minlength=n)
    mean = summed / deg.clamp_min(1)[:, None, None]
    active = (deg[:, None, None] > 0) & (mean > .05)
    scale = torch.ones(n, device=mono.device, dtype=mono.dtype)
    success = torch.zeros(n, device=mono.device, dtype=torch.bool)
    counts = torch.zeros(n, device=mono.device, dtype=torch.long)
    if tether:
        last = float(state.get('last_scale', 1.))
        for i in range(n):
            if int(steps[i]) < 2 or n < 12:
                scale[i] = last
                continue
            inlier = valid[i] & active[i] & (wu[i] >= .5) & (disp[i] > .025)
            counts[i] = inlier.sum()
            if int(counts[i]) >= 64:
                ratio = torch.median(disp[i][inlier] / mono[i][inlier]).clamp(.4, 2.5)
                value = float(ratio.item()) ** .8
                scale[i] = value
                success[i] = True
                last = value
            # A settled frame without 64 inliers explicitly falls back to 1.
        state['last_scale'] = last
    compare = scale[:, None, None] * mono
    divergence = torch.abs(torch.log(compare.clamp_min(1e-6) / disp.clamp_min(1e-6)))
    sky = (disp < .025) & (compare > 1.5 * disp)
    settled = torch.as_tensor([int(x) >= 2 and n >= 3 for x in steps],
                              device=mono.device, dtype=torch.bool)
    conflict = active & ((divergence > .5) | sky) & settled[:, None, None]
    effective = torch.where(valid & ~conflict, compare, torch.zeros_like(mono))
    return effective, dict(valid_phys=valid, conflict=conflict, active_flow=active,
                           scales=scale, scale_success=success,
                           scale_inliers=counts, w_uncer=wu, degrees=deg,
                           settled=settled)


def make_hooks(native_ba, cuda_ba, backend_cls, empty_cache, font_color,
               arm, context, log):
    """Dependency injection permits CPU tests of the real installed wrappers."""
    assert arm in ARMS
    signature = inspect.signature(native_ba)
    current = []

    def cuda_dispatch(*args, **kwargs):
        import torch
        if not current:
            return cuda_ba(*args, **kwargs)
        call = current[-1]
        v = call['video']
        if call['motion_only'] or not v.metric_depth_reg:
            return cuda_ba(*args, **kwargs)
        kx, inv = torch.unique(torch.cat([
            torch.arange(call['t0'], call['t1'], device=args[11].device),
            args[11].long()]), sorted=True, return_inverse=False), None
        assert len(kx) and int(kx.min()) >= 0 and int(kx.max()) < v.disps.shape[0]
        inv = torch.searchsorted(kx, args[11].long())
        ts = [round(float(x), 6) for x in v.timestamp[kx].detach().cpu().tolist()]
        steps = [v._kf_ba_steps.get(t, 0) for t in ts]
        mono, disp, u = v.mono_disps[kx], v.disps[kx], v.uncertainties[kx]
        assert torch.isfinite(disp).all(), 'Nonfinite geometry before Route2 BA'
        assert torch.isfinite(u).all(), 'Nonfinite native uncertainty'
        if not hasattr(v, '_r2_mono_buf'):
            v._r2_mono_buf = torch.zeros_like(v.mono_disps)
        effective, stats = filter_prior(mono, disp, u, args[5], inv, steps,
                                       call['enable_udba'], v.uncertainty_aware,
                                       arm == 'R2_DA3_ScaleTether', v._r2_scale_state)
        assert torch.isfinite(effective).all()
        v._r2_mono_buf.index_copy_(0, kx, effective)
        patched = list(args)
        assert args[3].data_ptr() == v.mono_disps.data_ptr()
        patched[3] = v._r2_mono_buf
        assert patched[3].shape == v.mono_disps.shape
        assert patched[3].data_ptr() != v.mono_disps.data_ptr()
        assert float(args[20]) == float(v.cfg['tracking']['uncertainty_params']['gamma_depth'])
        row = dict(event='BA_FILTER', phase=context.get('phase', 'UNMARKED'),
                   input_timestamp=context.get('timestamp', -1),
                   kx_count=len(kx), edges=len(args[11]),
                   masked_frac=float((~stats['valid_phys'] | stats['conflict']).float().mean()),
                   conflict_frac=float(stats['conflict'].float().mean()),
                   invalid_phys_frac=float((~stats['valid_phys']).float().mean()),
                   active_flow_frac=float(stats['active_flow'].float().mean()),
                   settled_frames=int(stats['settled'].sum()),
                   scale_min=float(stats['scales'].min()),
                   scale_med=float(stats['scales'].median()),
                   scale_max=float(stats['scales'].max()),
                   scale_observed_frames=int(stats['scale_success'].sum()),
                   gamma_depth=float(args[20]), gamma_prior=float(args[19]),
                   metric_depth_reg=bool(v.metric_depth_reg),
                   enable_udba=bool(args[26]), enable_update_uncer=bool(args[25]),
                   timestamp_keys=ts, steps_before=steps,
                   scales=stats['scales'].detach().cpu().tolist())
        result = cuda_ba(*patched, **kwargs)
        log('ROUTE2_FILTER_STATS.jsonl', row)
        call['kx'] = kx
        return result

    @wraps(native_ba)
    def wrapped_ba(*args, **kwargs):
        import torch
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        a = bound.arguments
        v = a['self']
        if a['motion_only']:
            # Exact native Filler behavior: no mask, state, counter or new clamp.
            return native_ba(*bound.args, **bound.kwargs)
        if not hasattr(v, '_kf_ba_steps'):
            v._kf_ba_steps = {}
            v._r2_scale_state = {'last_scale': 1.}
        t1 = a['t1']
        if t1 is None:
            t1 = int(torch.maximum(a['ii'].max(), a['jj'].max()).item()) + 1
        info = dict(video=v, t0=a['t0'], t1=t1, motion_only=False,
                    enable_udba=a['enable_udba'])
        versions = (v.mono_disps._version, v.mono_disps_up._version)
        current.append(info)
        try:
            result = native_ba(*bound.args, **bound.kwargs)
            v.disps.clamp_(min=1e-4, max=50.)
            assert torch.isfinite(v.disps).all(), 'Nonfinite geometry after Route2 BA'
            kx = info.get('kx')
            if kx is None:
                kx = torch.unique(torch.cat([torch.arange(a['t0'], t1, device=a['ii'].device), a['ii']]))
            for value in v.timestamp[kx].detach().cpu().tolist():
                key = round(float(value), 6)
                v._kf_ba_steps[key] = v._kf_ba_steps.get(key, 0) + 1
            assert versions == (v.mono_disps._version, v.mono_disps_up._version), 'Prior tensor mutated'
            return result
        finally:
            current.pop()

    def backend(self):
        import torch
        self.printer.print('Final Global BA Triggered! [Route2]', font_color)
        v = self.video
        params = v.cfg['tracking']['uncertainty_params']
        base_gamma = params['gamma_depth']
        old_metric = v.metric_depth_reg
        n = int(v.counter.value)
        pre = v.disps[:n].clone()
        pre_med = float(pre.median())
        v.metric_depth_reg = True
        params['gamma_depth'] = min(float(base_gamma), .002)
        context['final_anchor_active'] = True
        log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_ENTER',
            pre_final_disp_med=pre_med, gamma_depth_final=params['gamma_depth'],
            gamma_depth_config=float(base_gamma), metric_depth_reg=True))
        try:
            self.ba = backend_cls(self.droid_net, self.video, self.cfg)
            empty_cache()
            self.ba.dense_ba(7, enable_udba=self.cfg['tracking']['frontend']['enable_opt_dyn_mask'])
            empty_cache()
            self.ba.dense_ba(12, enable_udba=self.cfg['tracking']['frontend']['enable_opt_dyn_mask'], save_edges_weights=False)
            final = v.disps[:n]
            log('ROUTE2_FILTER_STATS.jsonl', dict(event='FINAL_EXIT',
                pre_final_disp_med=pre_med, final_disp_med=float(final.median()),
                final_over_pre_median_ratio=float((final / pre.clamp_min(1e-6)).median()),
                final_median_over_pre_median=float(final.median()) / max(pre_med, 1e-6),
                gamma_depth_final=params['gamma_depth'], metric_depth_reg=bool(v.metric_depth_reg)))
            self.printer.print('Final Global BA Done! [Route2]', font_color)
        finally:
            params['gamma_depth'] = base_gamma
            v.metric_depth_reg = old_metric
            context.pop('final_anchor_active', None)

    return wrapped_ba, cuda_dispatch, backend


def install(arm, context, log):
    import torch
    import droid_backends
    from src.depth_video import DepthVideo
    from src.slam import SLAM
    from src.backend import Backend
    from src.utils.Printer import FontColor
    ba, dispatch, backend = make_hooks(DepthVideo.ba, droid_backends.ba,
                                       Backend, torch.cuda.empty_cache,
                                       FontColor.TRACKER, arm, context, log)
    DepthVideo.ba = ba
    droid_backends.ba = dispatch
    SLAM.backend = backend
