"""Read-only native BA observer with causal, pre-update diagnostic scalars."""
import functools
import inspect
import json
import numpy as np
import torch


def summarize(values):
    values = np.asarray(values, dtype=float).reshape(-1)
    values = values[np.isfinite(values)]
    if not len(values):
        return dict(count=0, median=None, mean=None, rmse=None, p90=None)
    return dict(count=len(values), median=float(np.median(values)), mean=float(np.mean(values)),
                rmse=float(np.sqrt(np.mean(values*values))), p90=float(np.percentile(values, 90)))


@torch.no_grad()
def before_update(video, values):
    n = int(video.counter.value)
    if not n:
        return dict(keyframes=0)
    prior = video.mono_disps[n-1].detach().cpu().numpy()
    current = video.disps[n-1].detach().cpu().numpy()
    valid = np.isfinite(prior) & (prior > 0) & np.isfinite(current) & (current > 0)
    log_difference = np.log(current[valid])-np.log(prior[valid])
    row = dict(keyframes=n, newest_timestamp=int(video.timestamp[n-1]),
        prior_map_log_discrepancy=summarize(log_difference),
        uncertainty=summarize(video.uncertainties[n-1].detach().cpu().numpy()))
    ii, jj = values['ii'], values['jj']
    count = int(ii.numel())
    if count:
        # Fixed graph positions; no RNG draws and no changes to BA inputs.
        pick = torch.linspace(0, count-1, min(8, count), device=ii.device).long()
        coordinates, validity = video.reproject(ii[pick], jj[pick])
        h, w = prior.shape
        target = values['target'].detach().reshape(-1, h, w, 2)[pick]
        weight = values['weight'].detach().reshape(-1, h, w, 2)[pick]
        coordinates = coordinates.detach().reshape(-1, h, w, 2)
        mask = validity.detach().reshape(-1, h, w) > 0
        residual = torch.linalg.vector_norm(target-coordinates, dim=-1)
        mask = mask & torch.isfinite(residual) & torch.isfinite(weight).all(dim=-1)
        row.update(sampled_edges=len(pick), sampled_graph_positions=pick.cpu().tolist(),
            geometric_valid_fraction=float(mask.float().mean()),
            reprojection_residual_lowres_pixels=summarize(residual[mask].cpu().numpy()),
            graph_weight=summarize(weight[mask].cpu().numpy()))
    return row


def install(video, out):
    original = video.ba
    signature = inspect.signature(original)
    calls = [0]

    @functools.wraps(original)
    def wrapped(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        values = bound.arguments
        diagnostic = before_update(video, values)
        result = original(*args, **kwargs)
        n = int(video.counter.value)
        stamps = video.timestamp[:n].detach().cpu().long().tolist()
        now = int(video._pilot_input)
        if max(stamps) > now:
            raise RuntimeError('Future timestamp in native BA')
        if video._pilot_stage != 'TRAJECTORY_FILLER' and any(b <= a for a,b in zip(stamps, stamps[1:])):
            raise RuntimeError('Unordered native online keyframes')
        if not all(torch.isfinite(t[:n]).all() for t in [video.poses, video.disps, video.uncertainties]):
            raise RuntimeError('Native BA nonfinite state')
        calls[0] += 1
        row = dict(call=calls[0], stage=video._pilot_stage, input_timestamp=now,
            keyframe_timestamps=stamps, t0=int(values['t0']),
            t1=int(values['t1']) if values['t1'] is not None else None,
            edges=int(values['ii'].numel()), iterations=int(values['iters']),
            motion_only=bool(values['motion_only']), update_U=bool(values['enable_update_uncer']),
            udba=bool(values['enable_udba']),
            gamma_depth=float(video.cfg['tracking']['uncertainty_params']['gamma_depth']),
            intervention='NONE_NATIVE_BA_UNCHANGED', native_metric_depth_reg=bool(video.metric_depth_reg),
            pre_update=diagnostic, diagnostics_are_state_conditioned=True)
        with (out/'BA_CALLS.jsonl').open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(row, allow_nan=False)+'\n')
        return result

    video.ba = wrapped
    return calls
