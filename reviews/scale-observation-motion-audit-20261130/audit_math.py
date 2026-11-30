"""Float64 vector-error diagnostics, no filesystem or model imports."""
import numpy as np


def motion_statistics(v, g, epsilon=1e-6):
    v, g = np.asarray(v, float), np.asarray(g, float)
    a, b, c = float(v @ v), float(v @ g), float(g @ g)
    if min(a, c) <= epsilon**2:
        return None
    cosine = np.clip(b / np.sqrt(a*c), -1., 1.)
    optimum = b / a
    positive = max(0., optimum)
    base = max(0., a - 2*b + c)
    minimum = max(0., a*positive**2 - 2*b*positive + c)
    return dict(a=a, b=b, c=c, pred_norm=np.sqrt(a), gt_norm=np.sqrt(c),
                angle_degrees=np.degrees(np.arccos(cosine)), norm_ratio=np.sqrt(c/a),
                vector_optimum=optimum, bounded_optimum=float(np.clip(optimum, .8, 1.25)),
                positive_scale_can_match_direction=bool(optimum > 0),
                base_error2=base, positive_oracle_error2=minimum,
                scale_repairable_fraction=(base-minimum)/base if base > 1e-14 else None)


def cost(stat, scale):
    return max(0., stat['a']*scale**2 - 2*stat['b']*scale + stat['c'])


def bounded_scale(log_scale):
    return float(np.exp(np.clip(log_scale, -np.log(1.25), np.log(1.25))))


def grade(stat, scale, deadband=.02):
    after, before = cost(stat, scale), stat['base_error2']
    tolerance = 1e-12 * max(1., before)
    active = abs(np.log(scale)) > 1e-8
    informative = abs(stat['bounded_optimum'] - 1.) >= deadband
    correct = (scale-1.)*(stat['b']-stat['a']) > 0
    return dict(scale=scale, active=bool(active), informative=bool(informative),
                gradient_direction_correct=bool(correct) if active and informative else None,
                corrected_error2=after, gain_error2=before-after,
                improves=bool(after < before-tolerance), worsens=bool(after > before+tolerance),
                bounded_oracle_error2=cost(stat, stat['bounded_optimum']))

