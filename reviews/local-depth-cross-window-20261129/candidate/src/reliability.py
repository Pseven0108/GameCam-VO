"""Predeclared within-model ranking; no GT or confidence calibration claims."""
import numpy as np
from scipy.stats import rankdata

def error_rank_strength(error):
    error=np.asarray(error)
    if error.ndim!=2 or not np.isfinite(error).all() or (error<0).any():
        raise ValueError('Expected finite nonnegative own-model error map')
    n=error.size
    ranks=np.full(error.shape,.5) if n<2 else (rankdata(error,method='average').reshape(error.shape)-1)/(n-1)
    return (1.-.5*ranks).astype(np.float32)

def flip_strength(depth,flip_aligned_depth):
    a,b=np.asarray(depth),np.asarray(flip_aligned_depth)
    if a.shape!=b.shape or a.ndim!=2 or not np.isfinite(a).all() or not np.isfinite(b).all() or (a<=0).any() or (b<=0).any():
        raise ValueError('Expected corresponding positive own-model depths')
    return np.clip(np.exp(-np.abs(np.log(a.astype(np.float64)/b))/.15),.5,1.).astype(np.float32)

def matched_uniform(strength,support):
    strength=np.asarray(strength);support=np.asarray(support,dtype=bool)
    if strength.shape!=support.shape or not np.isfinite(strength).all() or (strength<0).any() or (strength>1).any():
        raise ValueError('Invalid strength/support')
    mean=float(strength[support].mean(dtype=np.float64)) if support.any() else 1.
    return np.full(strength.shape,mean,dtype=np.float32)
