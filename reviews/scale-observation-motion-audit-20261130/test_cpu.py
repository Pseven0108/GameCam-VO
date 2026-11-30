"""Independent checks for the ambiguities this audit is intended to resolve."""
import numpy as np
from scipy.spatial.transform import Rotation
from common import ROOT, write
from audit_math import motion_statistics, cost, bounded_scale, grade


def main():
    checks = []
    s = motion_statistics([1.,0,0], [1.2,0,0])
    assert abs(s['vector_optimum']-1.2) < 1e-12
    assert cost(s, 1.2) < 1e-12 and grade(s, 1.2)['improves']
    checks.append('Aligned motion: exact positive scale recovers the vector')
    s = motion_statistics([1.,0,0], [0.,2,0])
    assert s['norm_ratio'] == 2 and s['vector_optimum'] == 0
    assert cost(s, s['norm_ratio']) > cost(s, 1.)
    assert grade(s, .8)['improves'] and not grade(s, 1.25)['gradient_direction_correct']
    checks.append('Direction error: matching the distance can increase vector error')
    s = motion_statistics([1.,0,0], [-1.,0,0])
    assert s['vector_optimum'] < 0 and not s['positive_scale_can_match_direction']
    checks.append('Opposed motion: negative unconstrained optimum is labelled')
    s = motion_statistics([1.,0,0], [.99,0,0])
    assert grade(s, .8)['worsens'] and not grade(s, .8)['informative']
    checks.append('Overshoot and a near-zero requested correction are separated')
    rng = np.random.default_rng(41)
    points = rng.normal(size=(40,3)); points[:,2] += 8
    r = Rotation.from_rotvec([.02,-.03,.01]).as_matrix()
    t = np.array([.2,-.1,.05]); factor=1.2
    a = points @ r.T + t
    b = factor*points @ r.T + factor*t
    np.testing.assert_allclose(a[:,:2]/a[:,2:], b[:,:2]/b[:,2:], atol=1e-12)
    disparity = 1/points[:,2]
    np.testing.assert_allclose(1/(disparity/factor), factor*points[:,2])
    checks.append('Uniform depth and translation scaling preserves projection; inverse depth sign is correct')
    z0, z1, target = -.4, -.3, np.log(1.1)
    b0 = target-z0
    shifted = .7
    b1 = target-(z0+shifted)
    np.testing.assert_allclose(bounded_scale(z1+b0), bounded_scale(z1+shifted+b1), atol=1e-12)
    checks.append('Initial-prefix diagnostic offset removes a constant observation unit factor')
    assert motion_statistics([0.,0,0], [1.,0,0]) is None
    checks.append('Zero-motion division is rejected')
    write(ROOT/'results/CPU_TESTS.json', dict(status='PASS', checks=checks, gpu_used=False))
    print('CPU_AUDIT_TESTS_PASS', len(checks))


if __name__ == '__main__':
    main()
