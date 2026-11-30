"""Boundary contract: native zeros and positive infinity encode absent priors."""
import numpy as np


def validate_input(depth,support=None):
    if depth.shape!=(360,640) or depth.dtype!=np.float32:raise RuntimeError('Depth shape/dtype drift')
    if support is None:
        if not np.isfinite(depth).all() or (depth<0).any():raise RuntimeError('Invalid native depth')
    else:
        if support.shape!=depth.shape or support.dtype!=np.bool_:raise RuntimeError('Invalid support')
        if not support.any():raise RuntimeError('Empty common support')
        if not (np.isfinite(depth[support])&(depth[support]>0)).all():raise RuntimeError('Invalid supported depth')
        if not np.isposinf(depth[~support]).all():raise RuntimeError('Unsupported depth must be +inf')


def common_inputs(native,raw,mask):
    validate_input(native)
    if raw.shape!=native.shape or mask.shape!=native.shape or mask.dtype!=np.bool_:raise RuntimeError('MoGe output shape/type')
    support=mask & np.isfinite(raw) & (raw>0) & np.isfinite(native) & (native>0)
    base=np.where(support,native,np.inf).astype(np.float32)
    moge=np.where(support,raw,np.inf).astype(np.float32)
    validate_input(base,support);validate_input(moge,support)
    return base,moge,support


def inverse_prior(depth):
    return np.divide(1.,depth,out=np.zeros_like(depth),where=depth>0)


def horizontal_fov(k,width=640):
    return float(np.degrees(2*np.arctan(width/(2*float(k[0])))))


def pixel_intrinsics(normalized,width=640,height=360):
    # utils3d uses pixel-edge-normalized centres, DROID uses integer centres.
    return np.array([normalized[0,0]*width,normalized[1,1]*height,
                     normalized[0,2]*width-.5,normalized[1,2]*height-.5])
