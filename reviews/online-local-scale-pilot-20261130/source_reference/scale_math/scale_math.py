"""CPU float64 scale estimation. No filesystem, GT, network or model imports."""
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import map_coordinates


def camera_centres(w2c):
    w2c = np.asarray(w2c, dtype=np.float64)
    rotations = Rotation.from_quat(w2c[:, 3:]).as_matrix().transpose(0, 2, 1)
    centres = -(rotations @ w2c[:, :3, None]).squeeze(-1)
    return rotations, centres


def geometric_support(disparities, w2c, intrinsics, settings):
    """Two-neighbour, depth-consistent, positive-parallax support, not static GT."""
    d = np.asarray(disparities, dtype=np.float64)
    n, h, w = d.shape
    rotations, centres = camera_centres(w2c)
    fx, fy, cx, cy = np.asarray(intrinsics, dtype=np.float64)
    y, x = np.mgrid[:h, :w]
    rays = np.stack(((x-cx)/fx, (y-cy)/fy, np.ones_like(x)), axis=-1)
    valid = np.isfinite(d) & (d > settings['minimum_disparity_exclusive'])
    z = np.divide(1., d, out=np.zeros_like(d), where=valid)
    counts = np.zeros(d.shape, dtype=np.int16)
    for i in range(n):
        world = (rays*z[i, ..., None]) @ rotations[i].T + centres[i]
        direction_i = world-centres[i]
        for offset in settings['keyframe_neighbor_offsets']:
            j = i+offset
            if not 0 <= j < n:
                continue
            target = (world-centres[j]) @ rotations[j]
            tz = target[..., 2]
            with np.errstate(divide='ignore', invalid='ignore'):
                tx = fx*target[..., 0]/tz+cx
                ty = fy*target[..., 1]/tz+cy
            inside = np.isfinite(tx+ty+tz) & (tz > 0) & (tx >= 0) & (tx <= w-1) & (ty >= 0) & (ty <= h-1)
            coords = [np.where(inside, ty, 0), np.where(inside, tx, 0)]
            # Reject bilinear samples touching invalid source depths.
            target_valid = map_coordinates(valid[j].astype(float), coords, order=1, mode='constant', cval=0, prefilter=False) > 1-1e-8
            sampled_z = map_coordinates(z[j], coords, order=1, mode='constant', cval=0, prefilter=False)
            relative = np.abs(sampled_z-tz)/np.maximum(np.maximum(sampled_z, tz), 1e-12)
            sampled_rays = np.stack(((tx-cx)/fx, (ty-cy)/fy, np.ones_like(tx)), axis=-1)
            target_world = (sampled_rays*sampled_z[..., None]) @ rotations[j].T + centres[j]
            back = (target_world-centres[i]) @ rotations[i]
            with np.errstate(divide='ignore', invalid='ignore'):
                bx = fx*back[..., 0]/back[..., 2]+cx
                by = fy*back[..., 1]/back[..., 2]+cy
            roundtrip = np.hypot(bx-x, by-y)
            direction_j = world-centres[j]
            cosine = np.sum(direction_i*direction_j, axis=-1)/np.maximum(np.linalg.norm(direction_i, axis=-1)*np.linalg.norm(direction_j, axis=-1), 1e-12)
            angle = np.degrees(np.arccos(np.clip(cosine, -1, 1)))
            ok = valid[i] & inside & target_valid & (relative <= settings['maximum_relative_z_disagreement']) & (roundtrip <= settings['maximum_roundtrip_pixels']) & (angle >= settings['minimum_parallax_degrees']) & (back[..., 2] > 0)
            counts[i] += ok
    return counts >= settings['minimum_supporting_views'], counts


def estimate_scale(disparities, prior_depth, support, timestamps, settings):
    d = np.asarray(disparities, dtype=np.float64)
    p = np.asarray(prior_depth, dtype=np.float64)
    if d.shape != p.shape or d.shape != support.shape:
        raise ValueError('Depth/map/support shape mismatch')
    valid = support & np.isfinite(p) & (p > 0) & np.isfinite(d) & (d > settings['minimum_disparity_exclusive'])
    ratios = np.full(d.shape, np.nan)
    ratios[valid] = np.log(p[valid])+np.log(d[valid])
    rows = []
    for i, timestamp in enumerate(timestamps):
        values = ratios[i][valid[i]]
        admitted = len(values) >= settings['minimum_pixels_per_keyframe']
        median = float(np.median(values)) if admitted else None
        rows.append(dict(kf=i, index=int(timestamp), pixels=int(len(values)), admitted=bool(admitted),
                         log_scale=median, log_mad=float(np.median(np.abs(values-median))) if admitted else None))
    accepted = [r for r in rows if r['admitted']]
    if len(accepted) < settings['minimum_admitted_keyframes']:
        return dict(status='BLOCKED_INSUFFICIENT_GEOMETRIC_SUPPORT', admitted_frames=len(accepted), scale=None), rows, ratios, valid
    logs = np.array([r['log_scale'] for r in accepted])
    median = float(np.median(logs))
    result = dict(status='ESTIMATED', admitted_frames=len(accepted), pixels=int(valid.sum()),
                  scale=float(np.exp(median)), log_scale=median,
                  between_frame_log_mad=float(np.median(np.abs(logs-median))))
    for label, predicate in [('first_half', lambda r:r['index'] < 32), ('second_half', lambda r:r['index'] >= 32)]:
        subset = [r['log_scale'] for r in accepted if predicate(r)]
        result[label+'_scale'] = float(np.exp(np.median(subset))) if len(subset) >= settings['minimum_admitted_keyframes'] else None
        result[label+'_frames'] = len(subset)
    a, b = result['first_half_scale'], result['second_half_scale']
    result['half_log_difference'] = float(np.log(b/a)) if a is not None and b is not None else None
    return result, rows, ratios, valid


def scale_trajectory(c2w, scale, origin):
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError('Scale must be finite and positive')
    out = np.asarray(c2w, dtype=np.float64).copy()
    out[:, :3, 3] = origin + scale*(out[:, :3, 3]-origin)
    return out
