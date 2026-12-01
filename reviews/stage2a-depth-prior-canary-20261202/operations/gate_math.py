"""Pure CPU, GT-free, local depth-conflict gate; does not alter U regularization."""
import numpy as np

WINDOW = 12
MIN_FRAMES = 5
MIN_PIXELS = 100
J0 = 0.03
W0 = 0.06
J_WIDTH = 0.03
W_WIDTH = 0.06
ALPHA_MIN = 0.05


def alpha_from_stats(jump, within):
    if not np.isfinite(jump) or not np.isfinite(within) or jump < 0 or within < 0:
        raise ValueError('Conflict statistics must be nonnegative and finite')
    c = max(0., jump-J0)/J_WIDTH * max(0., within-W0)/W_WIDTH
    return float(ALPHA_MIN + (1.-ALPHA_MIN)/(1.+c*c))


def from_rows(rows):
    # Preserve adjacency: missing support must not create artificial neighbors.
    med=np.array([r['log_scale'] if r.get('admitted') else np.nan for r in rows],dtype=float)
    widths=np.array([r['log_mad'] if r.get('admitted') else np.nan for r in rows],dtype=float)
    keep=np.isfinite(med)&np.isfinite(widths)
    jumps=np.abs(np.diff(med));jumps=jumps[np.isfinite(jumps)]
    n=int(keep.sum())
    if n < MIN_FRAMES or len(jumps)<MIN_FRAMES-1:
        return dict(alpha=1.,status='INSUFFICIENT_SUPPORT_KEEP_NATIVE',admitted_frames=n,adjacent_pairs=len(jumps))
    j=float(np.median(jumps));w=float(np.median(widths[keep]))
    return dict(alpha=alpha_from_stats(j,w),status='OBSERVED',admitted_frames=n,
                adjacent_pairs=len(jumps),j_local=j,w_local=w)
