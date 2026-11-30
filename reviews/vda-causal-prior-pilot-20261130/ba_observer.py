"""Read-only native BA logging. Does not substitute targets or native globals."""
import functools
import inspect
import json
import torch


def install(video,out):
    original=video.ba;signature=inspect.signature(original);calls=[0]
    @functools.wraps(original)
    def wrapped(*args,**kwargs):
        bound=signature.bind(*args,**kwargs);bound.apply_defaults();values=bound.arguments
        result=original(*args,**kwargs)
        n=int(video.counter.value)
        stamps=video.timestamp[:n].detach().cpu().long().tolist()
        now=int(video._pilot_input)
        if max(stamps)>now:raise RuntimeError('Future timestamp in native BA')
        if video._pilot_stage!='TRAJECTORY_FILLER' and any(b<=a for a,b in zip(stamps,stamps[1:])):
            raise RuntimeError('Unordered native online keyframes')
        if not all(torch.isfinite(t[:n]).all() for t in [video.poses,video.disps,video.uncertainties]):
            raise RuntimeError('Native BA nonfinite state')
        calls[0]+=1
        row=dict(call=calls[0],stage=video._pilot_stage,input_timestamp=now,keyframe_timestamps=stamps,
          t0=int(values['t0']),t1=int(values['t1']) if values['t1'] is not None else None,
          edges=int(values['ii'].numel()),iterations=int(values['iters']),
          motion_only=bool(values['motion_only']),update_U=bool(values['enable_update_uncer']),
          udba=bool(values['enable_udba']),gamma_depth=float(video.cfg['tracking']['uncertainty_params']['gamma_depth']),
          intervention='NONE_NATIVE_BA_UNCHANGED',native_metric_depth_reg=bool(video.metric_depth_reg))
        with (out/'BA_CALLS.jsonl').open('a',encoding='utf-8') as handle:handle.write(json.dumps(row)+'\n')
        return result
    video.ba=wrapped
    return calls
