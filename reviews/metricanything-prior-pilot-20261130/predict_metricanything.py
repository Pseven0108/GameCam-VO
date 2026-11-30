"""Official prompt-free Student DepthMap adapter and matched native-support cache."""
import argparse
import os
import pathlib
import shutil
import sys
import time
import traceback
import cv2
import numpy as np
from common import ROOT, plan, window_info, read, write, sha, localpath, verify_lock
from prior_contract import inject_metricanything


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['smoke', 'cache'], required=True)
    parser.add_argument('--window', required=True)
    parser.add_argument('--index', type=int, default=1)
    args = parser.parse_args()
    p = plan(); info = window_info(args.window)
    folder = ROOT/'cache'/args.window
    folder.mkdir(parents=True, exist_ok=True)
    receipt_path = folder/('SMOKE_RECEIPT.json' if args.mode == 'smoke' else 'RAW_RECEIPT.json')
    if receipt_path.exists():
        raise RuntimeError('Preserve the existing inference attempt')
    verify_lock()
    for key in ['TORCH_HOME', 'HF_HOME', 'XDG_CACHE_HOME']:
        os.environ[key] = str(ROOT/'toolchain/cache'/key.lower())
    os.environ['TMP'] = os.environ['TEMP'] = str(ROOT/'toolchain/tmp')
    source = pathlib.Path(p['sources']['metricanything'])
    screen = ROOT.parent/'GameCam-VO-DEPTH-PRIOR-SCREEN-20261129'
    sys.path.insert(0, str(source)); sys.path.insert(0, str(screen/'toolchain/depthpro_deps'))
    os.chdir(source)
    import torch
    torch.set_num_threads(4)
    free, total = torch.cuda.mem_get_info()
    if free < 2*1024**3 or shutil.disk_usage(ROOT).free < 10*1024**3:
        raise RuntimeError('MetricAnything inference resource gate')
    from depth_model import MetricAnythingDepthMap
    from infer import make_transform
    manifest = read(localpath(info['data'])/'INPUT_MANIFEST.json')
    weights = pathlib.Path(p['metricanything_weights'])
    asset_sha = p['metricanything_asset']['files'][0]['sha256']
    if sha(weights) != asset_sha:
        raise RuntimeError('MetricAnything checkpoint drift')
    model = MetricAnythingDepthMap.from_pretrained(
        weights, model_kwargs=dict(device='cpu', strict=True, map_location='cpu'))
    model = model.to(device='cuda', dtype=torch.bfloat16).eval()
    transform = make_transform()
    receipt = dict(status='STARTED', window=args.window, environment=info['environment'], mode=args.mode,
                   frames=[], model='MetricAnythingDepthMap Student DepthMap (prompt-free)',
                   source_revision=p['metricanything_source_revision'], checkpoint_sha256=asset_sha,
                   strict_load=True, precision='BF16 model and autocast; bounded local candidate, not FP32 equivalence',
                   focal_source='Explicit K_640x360 fx for each frame', inference='Official infer.make_transform and MetricAnythingDepthMap.infer',
                   torch=torch.__version__, cuda=torch.version.cuda, gpu=torch.cuda.get_device_name(0),
                   free_vram_before=free, total_vram=total, GT_read=False)
    write(receipt_path, receipt)

    def get_raw(index, allow_reuse):
        frame = manifest['frames'][index]
        rgb_path = localpath(info['data'])/'rgb'/frame['filename']
        if sha(rgb_path) != frame['sha256']:
            raise RuntimeError('RGB identity drift')
        cached = None
        if allow_reuse:
            old_rows = {row['index']: row for row in p['old_cache']['per_window'][args.window]}
            if index in old_rows:
                row = old_rows[index]; path = pathlib.Path(row['source_path'])
                if sha(path) != row['source_sha256'] or row['rgb_sha256'] != frame['sha256'] or row['rgb_id'] != frame['rgb_id']:
                    raise RuntimeError('Previously screened output failed reuse integrity')
                with np.load(path, allow_pickle=False) as values:
                    cached = np.squeeze(values['depth']).astype(np.float32, copy=True)
                mode = 'REUSED_VERIFIED_SCREEN_OUTPUT'; origin = dict(path=str(path), sha256=row['source_sha256'])
            elif args.window == p['windows'][0]['window'] and index == 1 and (folder/'SMOKE_RAW.npz').exists():
                smoke = read(folder/'SMOKE_RECEIPT.json')
                if smoke['status'] != 'COMPLETE_SMOKE' or smoke['frames'][0]['rgb_sha256'] != frame['sha256']:
                    raise RuntimeError('Smoke output identity mismatch')
                if sha(folder/'SMOKE_RAW.npz') != smoke['frames'][0]['sha256']:
                    raise RuntimeError('Smoke output hash mismatch')
                with np.load(folder/'SMOKE_RAW.npz', allow_pickle=False) as values:
                    cached = values['raw_depth'].copy()
                mode = 'REUSED_VERIFIED_SMOKE'; origin = dict(path=str(folder/'SMOKE_RAW.npz'), sha256=smoke['frames'][0]['sha256'])
            else:
                mode = 'NEW_FORWARD'; origin = None
        else:
            mode = 'NEW_FORWARD'; origin = None
        forward_seconds = None; peak = None
        if cached is None:
            image = cv2.imread(str(rgb_path), cv2.IMREAD_COLOR)
            if image is None:
                raise RuntimeError('RGB decode failed')
            rgb = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), (640, 360), interpolation=cv2.INTER_LINEAR)
            k = manifest['K_640x360']
            tensor = transform(rgb).unsqueeze(0).cuda().to(torch.bfloat16)
            torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); started = time.perf_counter()
            with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
                prediction = model.infer(tensor, f_px=float(k[0]))
            torch.cuda.synchronize(); forward_seconds = time.perf_counter()-started
            peak = torch.cuda.max_memory_allocated()
            cached = np.squeeze(prediction['depth'].float().cpu().numpy()).astype(np.float32)
        raw = np.asarray(cached, dtype=np.float32)
        if raw.shape != (360, 640) or not (np.isfinite(raw) & (raw > 0)).all():
            raise RuntimeError('Invalid raw Student DepthMap output; retain attempt and stop')
        return frame, raw, mode, origin, forward_seconds, peak

    try:
        if args.mode == 'smoke':
            if not 0 <= args.index < 64:
                raise RuntimeError('Smoke index out of range')
            frame, raw, mode, origin, seconds, peak = get_raw(args.index, False)
            raw_path = folder/'SMOKE_RAW.npz'
            if raw_path.exists():
                raise RuntimeError('Preserve existing smoke output')
            np.savez_compressed(raw_path, raw_depth=raw)
            receipt['frames'].append(dict(index=args.index, rgb_id=frame['rgb_id'], rgb_sha256=frame['sha256'],
                sha256=sha(raw_path), file=str(raw_path), mode=mode, forward_seconds=seconds,
                peak_allocated_bytes=peak, depth_percentiles=np.percentile(raw, [0, 1, 50, 99, 100]).tolist(),
                near_upper_limit_fraction=float(np.mean(raw >= 999.0))))
            receipt['status'] = 'COMPLETE_SMOKE'; receipt['old_output_origin'] = origin
            write(receipt_path, receipt)
            print('METRICANYTHING_SMOKE_COMPLETE', args.window, args.index, flush=True)
            return

        derived_path = folder/'MA/RECEIPT.json'
        if derived_path.exists():
            raise RuntimeError('Preserve existing derived-prior attempt')
        derived = dict(status='STARTED', window=args.window, environment=info['environment'], arm='MA', frames=[], GT_read=False)
        write(derived_path, derived)
        for index in range(64):
            frame, raw, mode, origin, seconds, peak = get_raw(index, True)
            raw_path = folder/'RAW'/f'{index:05d}.npz'; raw_path.parent.mkdir(parents=True, exist_ok=True)
            injected_path = folder/'MA'/f'{index:05d}.npz'
            injected_path.parent.mkdir(parents=True, exist_ok=True)
            if raw_path.exists() or injected_path.exists():
                raise RuntimeError('Preserve existing prior output')
            with np.load(localpath(info['common_cache'])/'depth'/f'{index:05d}.npz', allow_pickle=False) as values:
                native = values['native_depth'].copy()
            injected, support = inject_metricanything(native, raw)
            np.savez_compressed(raw_path, raw_depth=raw)
            np.savez_compressed(injected_path, depth=injected, support=support)
            row = dict(index=index, rgb_id=frame['rgb_id'], rgb_sha256=frame['sha256'],
                       raw_path=str(raw_path), raw_sha256=sha(raw_path), path=str(injected_path),
                       sha256=sha(injected_path), maximum_input_index=index, mode=mode,
                       source_cache=origin, forward_seconds=seconds, peak_allocated_bytes=peak,
                       native_support_fraction=float(support.mean()), native_lowres_support_fraction=float(support[3::8, 3::8].mean()),
                       raw_depth_percentiles=np.percentile(raw, [0, 1, 50, 99, 100]).tolist(),
                       near_upper_limit_fraction=float(np.mean(raw >= 999.0)))
            receipt['frames'].append(row)
            derived['frames'].append({key: row[key] for key in ['index', 'rgb_id', 'rgb_sha256', 'path', 'sha256', 'maximum_input_index', 'raw_sha256', 'native_support_fraction']})
            if index % 8 == 0 or index == 63:
                write(receipt_path, receipt); write(derived_path, derived)
                print('PRIOR', info['environment'], index+1, '/64', mode, flush=True)
        receipt['status'] = 'COMPLETE_64'; derived['status'] = 'COMPLETE_64'
        write(receipt_path, receipt); write(derived_path, derived)
        print('METRICANYTHING_CACHE_COMPLETE', args.window, flush=True)
    except BaseException as error:
        receipt.update(status='FAILED', error=repr(error), traceback=traceback.format_exc())
        write(receipt_path, receipt)
        if args.mode == 'cache' and (folder/'MA/RECEIPT.json').exists():
            derived = read(folder/'MA/RECEIPT.json'); derived.update(status='FAILED', error=repr(error)); write(folder/'MA/RECEIPT.json', derived)
        raise


if __name__ == '__main__':
    main()
