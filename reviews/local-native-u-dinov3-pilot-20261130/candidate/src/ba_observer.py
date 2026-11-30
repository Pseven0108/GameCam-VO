"""Observe unchanged native BA calls and U; arguments pass through verbatim."""
from functools import wraps
import json
import pathlib
import torch


def u_weight(u):
    return (1 / torch.clamp(45*u-35, min=.1)).clamp(0,1)


def summary(u):
    w = u_weight(u)
    return dict(U_min=float(u.min()), U_mean=float(u.mean()), U_median=float(u.median()), U_max=float(u.max()), U_std=float(u.std(unbiased=False)),
                UBA_mean=float(w.mean()), UBA_attenuated_fraction=float((w<1).float().mean()),
                UBA_below_half_fraction=float((w<.5).float().mean()),UBA_full_weight_fraction=float((w==1).float().mean()))


def install(video, out):
    original = video.ba
    namespace = original.__func__.__globals__
    backend = namespace['droid_backends']
    counter = 0
    log = pathlib.Path(out)/'BA_CALLS.jsonl'
    class Proxy:
        def __getattr__(self, name):
            return getattr(backend, name)

        @torch.no_grad()
        def ba(self, *args):
            nonlocal counter
            assert len(args) == 30
            counter += 1
            n = int(video.counter.value)
            assert args[8].data_ptr()==video.dino_feats_resize.data_ptr(),'Native BA feature-buffer bypass'
            before_head=args[9].clone()
            u = args[6][:n]
            row = dict(call=counter, stage=video._dinov3_stage, keyframes=n, input_index=getattr(video,'_dinov3_input_index',None),
                       native_iterations=int(args[15]), update_uncertainty=bool(args[25]), source_UBA=bool(args[26]),
                       bidirectional_UBA=bool(args[28]), motion_only=bool(args[23]), gamma_depth=float(args[20]),
                       before=summary(u), native_arguments_changed=False,actual_native_feature_buffer=True)
            # Filler uses transient copies of all timestamps, including those
            # earlier than the last frontend input; no causal timestamp rule.
            result = backend.ba(*args)
            if not all(torch.isfinite(args[k][:n]).all() for k in [0,1,6,7]):
                raise RuntimeError('Nonfinite native BA state')
            if not torch.isfinite(args[9]).all():
                raise RuntimeError('Nonfinite native affine weights')
            row.update(after=summary(args[6][:n]), affine_l2=float(args[9].norm()),affine_update_l2=float((args[9]-before_head).norm()),
                       negative_before_native_clamp=int((args[1][:n]<0).sum()))
            with log.open('a') as handle:
                handle.write(json.dumps(row, allow_nan=False)+'\n')
            return result
    proxy = Proxy()
    @wraps(original)
    def wrapper(*args, **kwargs):
        assert namespace['droid_backends'] is backend
        namespace['droid_backends'] = proxy
        try:
            return original(*args, **kwargs)
        finally:
            namespace['droid_backends'] = backend
    video.ba = wrapper
