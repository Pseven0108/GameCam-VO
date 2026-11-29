"""Per-video native-BA adapter, adapted from the audited module_controller.py.

The observer never writes poses, disparities, U, graph edges or native priors.
Only a clone of native BA's prior argument can receive scale-only targets.
"""
import functools
import json
import time
import numpy as np
import torch
from common import geometry_module, write
from scale_state import fit_log_scales, validate_timestamps

MAIN = 'FRONTEND_MAIN_LOOP_LOCAL_BA'


class OnlineScaleObserver:
    def __init__(self, video, arm, protocol, prior_reader, output):
        self.video = video
        self.arm = arm
        self.protocol = protocol
        self.reader = prior_reader
        self.output = output
        self.geometry = geometry_module()
        self.last_input = None
        self.targets = {}
        self.event_count = 0
        self.target_calls = 0
        self.times = []

    @torch.no_grad()
    def observe(self, native_args, stamps, current):
        if current == self.last_input:
            return
        started = time.perf_counter()
        self.last_input = current
        self.targets = {}
        n = len(stamps)
        # The last slot is the unoptimized candidate. Its maps/poses are NOT
        # allowed to provide scale measurements in this input's BA calls.
        begin = max(0, n - 1 - self.protocol['scale']['settled_keyframes'])
        slots = np.arange(begin, n - 1, dtype=int)
        if len(slots) < self.protocol['scale']['minimum_admitted_keyframes']:
            return
        times = np.asarray([stamps[i] for i in slots], dtype=int)
        if times.max() >= current:
            raise RuntimeError('Observer consumed an unsettled/current/future frame')
        d = native_args[1][slots.tolist()].detach().cpu().double().numpy()
        poses = native_args[0][slots.tolist()].detach().cpu().numpy()
        intrinsics = native_args[2].detach().cpu().double().numpy()
        depths = np.asarray([self.reader(int(stamp), current)[3::8, 3::8] for stamp in times], dtype=float)
        support, counts = self.geometry.geometric_support(d, poses, intrinsics, self.protocol['geometry_support'])
        estimate, rows, _, valid = self.geometry.estimate_scale(
            d, depths, support, times, self.protocol['geometry_support'])
        fit = None
        if self.arm in {'SHARED_SCALE', 'TEMPORAL_SCALE'}:
            fit = fit_log_scales(times, rows, self.arm, self.protocol['scale'])
        elif self.arm == 'MAP_SHAPE_ZERO':
            admitted = {int(row['index']) for row in rows if row['admitted']}
            if len(admitted) >= self.protocol['scale']['minimum_admitted_keyframes']:
                fit = dict(log_scales=np.zeros(len(times)), admitted_stamps=admitted,
                           objective=None, evaluations=0, at_bound=0)
        self.event_count += 1
        name = f'event_{self.event_count:03d}_input{current:03d}'
        np.savez(self.output / 'observations' / (name + '.npz'),
                 input_timestamp=current, slots=slots, timestamps=times, poses_w2c=poses,
                 disps=d.astype(np.float32), unidepth=depths.astype(np.float32),
                 geometry_support=support, support_count=counts, valid=valid,
                 intrinsics=intrinsics)
        row = dict(event=self.event_count, input_timestamp=current, candidate_timestamp=stamps[-1],
                   maximum_observed_timestamp=int(times.max()), earliest_timestamp=int(times.min()),
                   excluded_current_candidate=True, settled_timestamps=times.tolist(),
                   observation=estimate, per_keyframe=rows, scale_mode=self.arm,
                   target_stamps=[], log_scales=None, target_source='FROZEN_CURRENT_PREFIX_MAP_SHAPE',
                   GT_read=False, final_map_read=False)
        if fit is not None:
            for position, stamp in enumerate(times):
                if int(stamp) not in fit['admitted_stamps']:
                    continue
                disp = native_args[1][int(slots[position])].detach().clone()
                original_prior = native_args[3][int(slots[position])]
                target = disp * float(np.exp(-fit['log_scales'][position]))
                valid_target = torch.isfinite(target) & (disp > 1e-5) & (original_prior > 0)
                target = torch.where(valid_target, target, original_prior)
                if not torch.isfinite(target).all() or (target < 0).any():
                    raise RuntimeError('Invalid scale target')
                self.targets[int(stamp)] = target.contiguous()
            row.update(target_stamps=list(self.targets), log_scales=fit['log_scales'].tolist(),
                       state_objective=fit['objective'], solver_evaluations=fit['evaluations'],
                       scales_at_bound=fit['at_bound'])
        seconds = time.perf_counter() - started
        row['observer_seconds_including_snapshot_io'] = seconds
        self.times.append(seconds)
        write(self.output / 'observations' / (name + '.json'), row)


def install(video, arm, protocol, prior_reader, output):
    (output / 'observations').mkdir()
    observer = OnlineScaleObserver(video, arm, protocol, prior_reader, output)
    original = video.ba
    namespace = original.__func__.__globals__
    backend = namespace['droid_backends']
    calls = 0

    class Proxy:
        def __getattr__(self, key):
            return getattr(backend, key)

        @torch.no_grad()
        def ba(self, *args):
            nonlocal calls
            if len(args) != 30:
                raise RuntimeError('Unexpected frozen native signature')
            n = int(video.counter.value)
            stamps = video.timestamp[:n].detach().cpu().long().tolist()
            current = int(video._local_input_timestamp)
            # The native offline Filler appends historical non-KFs to temporary
            # slots after the KF queue. Its timestamps are intentionally unsorted.
            validate_timestamps(stamps, current, require_order=video._local_scale_stage != 'TRAJECTORY_FILLER')
            active = video._local_scale_stage == MAIN and not bool(args[23]) and video.metric_depth_reg
            changed = []
            native_args = args
            if active:
                if abs(float(args[20]) - .01) > 1e-12:
                    raise RuntimeError('Frozen prior coefficient drift')
                observer.observe(args, stamps, current)
                if observer.targets:
                    prior = args[3].clone()
                    for slot, stamp in enumerate(stamps):
                        if stamp in observer.targets:
                            prior[slot] = observer.targets[stamp]
                            changed.append(stamp)
                    values = list(args)
                    values[3] = prior
                    native_args = tuple(values)
                    observer.target_calls += 1
            # Existing compiled UBA and existing anchors/graph/iteration count.
            result = backend.ba(*native_args)
            calls += 1
            if not all(torch.isfinite(args[i][:n]).all() for i in [0, 1, 6, 7]):
                raise RuntimeError('Native BA produced nonfinite state')
            row = dict(call=calls, stage=video._local_scale_stage, input_timestamp=current,
                       keyframe_timestamps=stamps, t0=int(args[13]), t1=int(args[14]),
                       iterations=int(args[15]), edges=int(args[11].numel()),
                       changed_prior_timestamps=changed, native_extension=True,
                       gamma_depth=float(args[20]), uncertainty_update=bool(args[25]),
                       udba=bool(args[26]), prior_was_cloned=bool(changed),
                       below_disp_floor=int((args[1][:n] < 1e-5).sum()))
            with (output / 'BA_CALLS.jsonl').open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(row, allow_nan=False) + '\n')
            return result

    proxy = Proxy()

    @functools.wraps(original)
    def wrapped(*args, **kwargs):
        if namespace['droid_backends'] is not backend:
            raise RuntimeError('Concurrent native interceptor')
        namespace['droid_backends'] = proxy
        try:
            return original(*args, **kwargs)
        finally:
            namespace['droid_backends'] = backend

    video.ba = wrapped
    return observer

