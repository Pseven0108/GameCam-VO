"""MetricAnything injection contract: retain the original native support."""
import numpy as np


def validate_native(depth):
    if depth.shape != (360, 640) or depth.dtype != np.float32:
        raise RuntimeError('Native depth shape/dtype drift')
    if np.isnan(depth).any() or np.isneginf(depth).any() or (depth < 0).any():
        raise RuntimeError('Invalid native depth')


def native_support(native):
    validate_native(native)
    return np.isfinite(native) & (native > 0)


def inject_metricanything(native, raw):
    support = native_support(native)
    if raw.shape != native.shape or raw.dtype != np.float32:
        raise RuntimeError('MetricAnything depth shape/dtype drift')
    if not (np.isfinite(raw) & (raw > 0)).all():
        raise RuntimeError('MetricAnything must provide finite positive raw depth')
    depth = np.where(support, raw, np.inf).astype(np.float32)
    validate_input(depth, support)
    return depth, support


def validate_input(depth, support=None):
    if depth.shape != (360, 640) or depth.dtype != np.float32:
        raise RuntimeError('Depth shape/dtype drift')
    if support is None:
        validate_native(depth)
        if not np.isfinite(depth).all():
            raise RuntimeError('BASE native depth must remain finite')
        return
    if support.shape != depth.shape or support.dtype != np.bool_ or not support.any():
        raise RuntimeError('Invalid native support')
    if not (np.isfinite(depth[support]) & (depth[support] > 0)).all():
        raise RuntimeError('Invalid supported MetricAnything depth')
    if not np.isposinf(depth[~support]).all():
        raise RuntimeError('Unsupported MetricAnything pixels must be +inf')


def inverse_prior(depth):
    return np.divide(1., depth, out=np.zeros_like(depth), where=depth > 0)
