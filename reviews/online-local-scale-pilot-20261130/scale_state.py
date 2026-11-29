"""Small causal scale state; native SLAM owns all pose and depth updates."""
import numpy as np
from scipy.optimize import least_squares


def validate_timestamps(stamps, current, require_order=True):
    values = np.asarray(stamps, dtype=int)
    if not len(values) or (values < 0).any() or values.max() > current:
        raise RuntimeError('Invalid/future native timestamp')
    if require_order and not np.all(np.diff(values) > 0):
        raise RuntimeError('Online keyframes must be ordered')


def fit_log_scales(timestamps, observations, mode, settings):
    stamps = np.asarray(timestamps, dtype=np.int64)
    if mode not in {'SHARED_SCALE', 'TEMPORAL_SCALE'}:
        raise ValueError('Unknown scale mode')
    if len(stamps) < 2 or not np.all(np.diff(stamps) > 0):
        raise ValueError('Need strictly ordered settled timestamps')
    by_stamp = {int(row['index']): row for row in observations if row['admitted']}
    if not set(by_stamp).issubset(set(stamps.tolist())):
        raise ValueError('Observation outside the supplied historical window')
    if len(by_stamp) < settings['minimum_admitted_keyframes']:
        return None
    positions = np.array([i for i, stamp in enumerate(stamps) if int(stamp) in by_stamp])
    z = np.array([by_stamp[int(stamps[i])]['log_scale'] for i in positions])
    mad = np.array([by_stamp[int(stamps[i])]['log_mad'] for i in positions])
    if not np.isfinite(z).all() or not np.isfinite(mad).all() or (mad < 0).any():
        raise ValueError('Invalid observation')
    sigma = np.maximum(settings['log_mad_floor'], 1.4826 * mad)
    root_weight = np.sqrt(np.clip((0.1 / sigma)**2, 0.05, 4.0))
    cap = np.log(settings['max_correction_factor_per_input'])
    initial = float(np.clip(np.median(z), -cap * .999, cap * .999))
    if mode == 'SHARED_SCALE':
        residual = lambda x: root_weight * (x[0] - z)
        x0 = np.array([initial])
    else:
        # Timestamp gaps express time, not array slots, so dropped KFs do not
        # become consecutive unit-time observations by accident.
        gap = np.diff(stamps).astype(float)
        regularity = np.sqrt(settings['temporal_weight'] / gap)

        def residual(x):
            return np.r_[root_weight * (x[positions] - z), regularity * np.diff(x)]

        x0 = np.full(len(stamps), initial)
    fit = least_squares(residual, x0, bounds=(-cap, cap), loss='huber',
                        f_scale=settings['huber_log_delta'], max_nfev=settings['max_solver_evaluations'],
                        ftol=1e-9, xtol=1e-9, gtol=1e-9)
    if not fit.success or not np.isfinite(fit.x).all():
        raise RuntimeError('Log scale state failed to converge: ' + fit.message)
    values = np.repeat(fit.x[0], len(stamps)) if mode == 'SHARED_SCALE' else fit.x
    return dict(log_scales=values, admitted_stamps=set(by_stamp), objective=float(2 * fit.cost),
                evaluations=int(fit.nfev), correction_cap=float(cap),
                at_bound=int((np.abs(values) >= cap - 1e-5).sum()))

