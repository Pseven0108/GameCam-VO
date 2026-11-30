"""Reuse native cached-prior Tracker -> Final BA -> Filler, isolated output.

This executable has no GT loader. Caches contain single-image predictions;
tensor access is guarded by the current input timestamp.
"""
import argparse
import collections
import json
import os
import pathlib
import shutil
import sys
import time
import traceback
import types
import numpy as np
from common import ROOT, geometry_module, load_module, localpath, plan, read, sha, window_info, write


class Printer:
    def print(self, message, *args, **kwargs):
        print(str(message), flush=True)

    def update_pbar(self, *args, **kwargs):
        pass

    def pbar_ready(self, *args, **kwargs):
        pass


class Pipe:
    def send(self, value):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--window', required=True)
    parser.add_argument('--arm', required=True)
    args = parser.parse_args()
    protocol = plan()
    info = window_info(args.window)
    if args.arm not in protocol['arms']:
        raise ValueError('Unfrozen arm')
    out = ROOT / 'outputs' / (args.window + '__' + args.arm + '_seed43_001')
    out.mkdir(exist_ok=False)
    write(out / 'ATTEMPT.json', dict(status='STARTED', arm=args.arm, window=args.window,
                                    seed=43, protocol_sha256=sha(ROOT / 'PROTOCOL.json'),
                                    GT_read=False, remote_connections=0))
    os.environ['LOCAL_STUDY_WINDOW'] = args.window
    runtime = load_module('reused_runtime', localpath(info['runtime']))
    # runtime configured native package/source imports. Add this isolated adapter.
    sys.path.insert(0, str(ROOT))
    import torch
    torch.set_num_threads(4)
    import droid_backends
    if sha(droid_backends.__file__) != 'de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc':
        raise RuntimeError('Native compiled extension identity drift')
    free, total = torch.cuda.mem_get_info()
    if free < 5.7 * 1024**3 or shutil.disk_usage(ROOT).free < 10 * 1024**3:
        raise RuntimeError('Insufficient local VRAM or disk; other jobs untouched')
    # Reuse the successful U-LEAP local runner's allocation policy. The native
    # CUDA extension also needs memory outside PyTorch's caching allocator.
    torch.cuda.set_per_process_memory_fraction(.8)
    from src.utils.common import setup_seed
    from src.modules.droid_net import DroidNet
    from src.depth_video import DepthVideo
    from src.tracker import Tracker
    from src.frontend import Frontend
    from src.backend import Backend
    from src.trajectory_filler import PoseTrajectoryFiller
    from torch.utils.tensorboard import SummaryWriter
    from online_controller import install, MAIN
    cfg = runtime.config(out)
    cfg['setup_seed'] = 43
    setup_seed(43)
    import yaml
    (out / 'native_config.yaml').write_text(yaml.safe_dump(cfg), encoding='utf-8')
    write(out / 'ENVIRONMENT.json', dict(torch=torch.__version__, cuda=torch.version.cuda,
          device=torch.cuda.get_device_name(0), initial_free_bytes=free, total_bytes=total,
          native_extension_sha256=sha(droid_backends.__file__), native_extension=str(droid_backends.__file__),
          pytorch_memory_fraction=.8,
          buffer=cfg['tracking']['buffer'], cudnn_benchmark=torch.backends.cudnn.benchmark,
          cudnn_deterministic=torch.backends.cudnn.deterministic,
          native_frontend_file=sys.modules[Frontend.__module__].__file__))
    stream = runtime.stream_class()(cfg)
    cache = localpath(info['common_cache'])
    manifest = read(localpath(info['data']) / 'INPUT_MANIFEST.json')
    import src.motion_filter as motion
    import src.trajectory_filler as filler
    current_input = [-1]
    cached_uni = {}
    reads = []

    def unidepth(index, current):
        if not 0 <= index <= current <= 63:
            raise RuntimeError('Future UniDepth tensor read')
        if index not in cached_uni:
            path = localpath(info['unidepth_files'][str(index)])
            with np.load(path, allow_pickle=False) as data:
                value = data['depth'].copy()
            if value.shape != (360, 640) or not np.isfinite(value).all() or (value <= 0).any():
                raise RuntimeError('Invalid frozen UniDepth output')
            cached_uni[index] = value
        reads.append(dict(kind='unidepth', index=index, current=current))
        return cached_uni[index]

    def depth(model, index, image, config, device, **kwargs):
        index = int(index)
        if index > current_input[0]:
            raise RuntimeError('Future native depth read')
        if args.arm == 'UNIDEPTH':
            value = unidepth(index, current_input[0])
        else:
            with np.load(cache / 'depth' / f'{index:05d}.npz', allow_pickle=False) as data:
                value = data['native_depth'].copy()
        reads.append(dict(kind='native_depth', index=index, current=current_input[0]))
        return torch.from_numpy(value.copy()).to(device)

    def feature(model, index, image, config, device, **kwargs):
        index = int(index)
        # Filler runs only after the online seal and is separately labelled.
        if index > current_input[0]:
            raise RuntimeError('Future native feature read')
        with np.load(cache / 'features' / f'{index:05d}.npz', allow_pickle=False) as data:
            value = data['feature'].copy()
        reads.append(dict(kind='features', index=index, current=current_input[0]))
        return torch.from_numpy(value).to(device)

    motion.get_metric_depth_estimator = lambda config: None
    motion.get_feature_extractor = lambda config: None
    motion.predict_metric_depth = depth
    motion.predict_img_features = feature
    filler.get_feature_extractor = lambda config: None
    filler.predict_img_features = feature
    net = DroidNet()
    state = collections.OrderedDict((key.replace('module.', ''), value)
            for key, value in torch.load(cfg['tracking']['pretrained'], map_location='cpu', weights_only=True).items())
    for name in ['update.weight.2.weight', 'update.weight.2.bias', 'update.delta.2.weight', 'update.delta.2.bias']:
        state[name] = state[name][:2]
    net.load_state_dict(state, strict=True)
    net = net.cuda().eval()
    video = DepthVideo(cfg, Printer())
    video._local_scale_stage = 'INITIALIZATION'
    video._local_input_timestamp = -1
    observer = install(video, args.arm, protocol, unidepth, out)
    emissions = {}
    geometry = geometry_module()
    (out / 'prefixes').mkdir()

    def record(front, label):
        n = int(video.counter.value)
        if not front.is_initialized or not n:
            return
        stamps = video.timestamp[:n].detach().cpu().numpy().astype(int)
        poses = video.poses[:n].detach().cpu().numpy()
        rotations, centres = geometry.camera_centres(poses)
        prefix = int(current_input[0])
        np.savez(out / 'prefixes' / f'input_{prefix:03d}_{label}.npz', timestamps=stamps,
                 poses_w2c=poses, input_timestamp=prefix)
        if len(emissions) == 0 or (label == 'second_stage' and n == cfg['tracking']['warmup']):
            positions = range(n)
        else:
            positions = [n - 1] if stamps[-1] == prefix else []
        for position in positions:
            stamp = int(stamps[position])
            pose = np.eye(4)
            pose[:3, :3] = rotations[position]
            pose[:3, 3] = centres[position]
            emissions[stamp] = (pose, prefix)

    call = Frontend.__call__
    second = Frontend.initialize_second_stage

    def wrapped(front, *values, **kwargs):
        video._local_scale_stage = MAIN if front.is_initialized else 'INITIALIZATION'
        result = call(front, *values, **kwargs)
        record(front, 'frontend')
        return result

    def wrapped_second(front, *values, **kwargs):
        video._local_scale_stage = 'INITIALIZATION_SECOND_STAGE'
        result = second(front, *values, **kwargs)
        record(front, 'second_stage')
        return result

    Frontend.__call__ = wrapped
    Frontend.initialize_second_stage = wrapped_second
    original_track = motion.MotionFilter.track

    def tracked(filter_object, index, *values, **kwargs):
        current_input[0] = int(index)
        video._local_input_timestamp = int(index)
        if video.counter.value >= cfg['tracking']['buffer'] - 17:
            raise RuntimeError('LOCAL_BUFFER_CAPACITY')
        result = original_track(filter_object, index, *values, **kwargs)
        write(out / 'PROGRESS.json', dict(input_index=int(index), keyframes=int(video.counter.value)))
        print('FRAME', int(index), 'KF', int(video.counter.value), flush=True)
        return result

    motion.MotionFilter.track = tracked
    fake = types.SimpleNamespace(cfg=cfg, device='cuda:0', droid_net=net, video=video,
                                 verbose=cfg['verbose'], save_dir=str(out / 'native'), printer=Printer())
    pathlib.Path(fake.save_dir).mkdir()
    writer = SummaryWriter(str(out / 'events'))
    if cfg['mapping']['enable'] or cfg['tracking']['frontend']['enable_online_ba']:
        raise RuntimeError('Unexpected mapping or global online BA')
    tracker = Tracker(fake, Pipe(), writer)
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    tracker.run(stream)
    torch.cuda.synchronize()
    tracking_seconds = time.perf_counter() - started
    if not tracker.frontend.is_initialized:
        write(out / 'ALGORITHM_FAILURE.json', dict(status='INITIALIZATION_NOT_COMPLETED', frames=64))
        raise RuntimeError('Native initialization failed')
    n = int(video.counter.value)

    def save_state(name):
        np.savez(out / name, timestamps=video.timestamp[:n].cpu().numpy(),
                 poses_w2c=video.poses[:n].cpu().numpy(), disps=video.disps[:n].cpu().numpy(),
                 native_mono_disps=video.mono_disps[:n].cpu().numpy(), U=video.uncertainties[:n].cpu().numpy())

    save_state('frontend_state.npz')
    stamps = np.array(sorted(emissions))
    np.savez(out / 'causal_emissions.npz', timestamps=stamps, rgb_ids=np.array(stream.ids)[stamps],
             c2w=np.asarray([emissions[int(stamp)][0] for stamp in stamps]),
             emitted_at=np.asarray([emissions[int(stamp)][1] for stamp in stamps]))
    write(out / 'ONLINE_SEAL.json', dict(status='COMPLETE', frames=64, tracking_seconds=tracking_seconds,
          observations=observer.event_count, target_ba_calls=observer.target_calls,
          causal_emissions_sha256=sha(out / 'causal_emissions.npz'),
          frontend_state_sha256=sha(out / 'frontend_state.npz'),
          input_reads=len(reads), future_reads=sum(row['index'] > row['current'] for row in reads),
          GT_read=False, final_BA_run=False, filler_run=False))
    # Secondary offline outputs, matching the historical native run protocol.
    video._local_scale_stage = 'FINAL_GLOBAL_BA'
    metric = video.metric_depth_reg
    video.metric_depth_reg = False
    backend = Backend(net, video, cfg)
    torch.cuda.empty_cache()
    backend.dense_ba(7, enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'])
    torch.cuda.empty_cache()
    backend.dense_ba(12, enable_udba=cfg['tracking']['frontend']['enable_opt_dyn_mask'], save_edges_weights=False)
    video.metric_depth_reg = metric
    save_state('keyframe_state.npz')
    video._local_scale_stage = 'TRAJECTORY_FILLER'
    fill = PoseTrajectoryFiller(cfg, net, video, Printer(), device='cuda:0')
    fill.setup_feature_extractor()
    with torch.no_grad():
        full, _ = fill(stream)
    c2w = full.inv().matrix().cpu().numpy()
    if c2w.shape != (64, 4, 4) or not np.isfinite(c2w).all():
        raise RuntimeError('Incomplete final 64-frame trajectory')
    np.savez(out / 'trajectory.npz', rgb_ids=stream.ids, c2w=c2w)
    writer.close()
    torch.cuda.synchronize()
    write(out / 'CACHE_READ_AUDIT.json', reads)
    write(out / 'COMPLETE.json', dict(status='COMPLETE', frames=64, arm=args.arm, window=args.window,
          seed=43, keyframes=n, seconds=time.perf_counter() - started,
          cache_backed_tracking_seconds=tracking_seconds,
          observer_events=observer.event_count, target_ba_calls=observer.target_calls,
          observer_seconds=sum(observer.times), observer_p95_seconds=float(np.percentile(observer.times, 95)) if observer.times else 0.,
          peak_allocated_bytes=torch.cuda.max_memory_allocated(), peak_reserved_bytes=torch.cuda.max_memory_reserved(),
          trajectory_sha256=sha(out / 'trajectory.npz'), GT_read=False, no_buffer_eviction=True, remote_connections=0))
    print('COMPLETE', args.window, args.arm, flush=True)


if __name__ == '__main__':
    try:
        main()
    except BaseException:
        traceback.print_exc()
        raise

