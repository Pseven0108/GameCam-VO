"""Occlusion-aware, gauge-invariant prior-ratio consistency.

Concept adapted from MP-SfM depth consistency, not its calibrated SfM test.
No prior is rescaled, no pose is changed, and no GT enters this module.
"""
import math
import torch
import torch.nn.functional as F


@torch.no_grad()
def matched_uniform_strength(base, gate, mono, sources):
    """Preserve A5's spatial pattern, matching each source's valid prior mass.

    Both counterfactual fields are computed on the *same current BA state*.
    This does not claim equal budgets across independent trajectories.
    Native prior support is exactly mono>0, as in the reused CUDA extension.
    """
    if base.shape != gate.shape or base.shape != mono.shape or base.ndim != 3:
        raise ValueError('Matching grid mismatch')
    if not all(torch.isfinite(x).all() for x in (base, gate, mono)):
        raise ValueError('Nonfinite matching input')
    if (base < 0).any() or (base > 1).any() or (gate < .5).any() or (gate > 1).any():
        raise ValueError('Invalid attenuation input')
    spatial = base * gate
    uniform = base.clone()
    rows = []
    for source in sources:
        i = int(source)
        support = mono[i] > 0
        before = base[i][support].double().sum()
        spatial_mass = spatial[i][support].double().sum()
        scalar = float(spatial_mass/before) if float(before) > 0 else 1.
        uniform[i] = base[i]*scalar
        uniform_mass = uniform[i][support].double().sum()
        error = abs(float(uniform_mass-spatial_mass))
        tolerance = 2e-6 * max(float(spatial_mass), 1.)
        if not .5-1e-7 <= scalar <= 1.+1e-7 or error > tolerance:
            raise RuntimeError('Same-state prior mass matching failed')
        rows.append(dict(source_slot=i,valid_pixels=int(support.sum()),
            base_mass=float(before),spatial_mass=float(spatial_mass),
            uniform_mass=float(uniform_mass),uniform_gate=scalar,
            absolute_mass_error=error,tolerance=tolerance))
    return spatial, uniform, rows


def past_pairs(ii, jj, timestamps, source, max_gap=15):
    stamps = [int(t) for t in timestamps]
    if any(t < 0 or t >= 64 for t in stamps) or len(set(stamps)) != len(stamps):
        raise ValueError('Invalid exact input identities')
    candidates = {int(j) for i, j in zip(ii, jj) if int(i) == source
                  and 0 <= int(j) < len(stamps)
                  and 0 < stamps[source] - stamps[int(j)] <= max_gap}
    return sorted(candidates, key=lambda j: stamps[j], reverse=True)[:2]


@torch.no_grad()
def project(disparity, Ti, Tj, K):
    h, w = disparity.shape
    yy, xx = torch.meshgrid(torch.arange(h, device=disparity.device, dtype=disparity.dtype),
                            torch.arange(w, device=disparity.device, dtype=disparity.dtype), indexing='ij')
    fx, fy, cx, cy = K
    rays = torch.stack(((xx-cx)/fx, (yy-cy)/fy, torch.ones_like(xx)), -1)
    G = Tj @ torch.linalg.inv(Ti)
    xyz = rays @ G[:3, :3].T + disparity[..., None] * G[:3, 3]
    z = xyz[..., 2]
    safe = z.clamp_min(1e-8)
    x, y = fx*xyz[..., 0]/safe+cx, fy*xyz[..., 1]/safe+cy
    grid = torch.stack((2*x/(w-1)-1, 2*y/(h-1)-1), -1)[None]
    valid = torch.isfinite(x) & torch.isfinite(y) & torch.isfinite(disparity)
    valid &= (disparity > 1e-5) & (z > .2) & (x >= 0) & (x <= w-1) & (y >= 0) & (y <= h-1)
    return grid, disparity/safe, valid


@torch.no_grad()
def pair_evidence(di, dj, mi, mj, Ti, Tj, K):
    if di.shape != dj.shape or di.shape != mi.shape or di.shape != mj.shape:
        raise ValueError('Native grids disagree')
    grid, dp, visible = project(di, Ti, Tj, K)
    def sample(x):
        return F.grid_sample(x[None, None], grid, mode='bilinear', padding_mode='zeros', align_corners=True)[0, 0]
    target_valid = torch.isfinite(dj) & (dj > 1e-5) & torch.isfinite(mj) & (mj > 0)
    valid = visible & torch.isfinite(mi) & (mi > 0) & (sample(target_valid.to(di.dtype)) > .999)
    ds = sample(torch.where(target_valid, dj, torch.zeros_like(dj)))
    ms = sample(torch.where(target_valid, mj, torch.zeros_like(mj)))
    occluded = valid & (dp < ds/1.05)
    geometry_ambiguous = valid & ((dp.clamp_min(1e-12)/ds.clamp_min(1e-12)).log().abs() > math.log(1.10))
    comparable = valid & ~occluded & ~geometry_ambiguous
    # Common monocular map scale cancels from these two ratios.
    e = ((mi.clamp_min(1e-12)/di.clamp_min(1e-12)).log()
         - (ms.clamp_min(1e-12)/dp.clamp_min(1e-12)).log()).abs()
    conflict = comparable & (e > math.log(1.20))
    return comparable, conflict, dict(projectable=int(valid.sum()), occluded=int(occluded.sum()),
        geometry_ambiguous=int(geometry_ambiguous.sum()), comparable=int(comparable.sum()),
        conflicting=int(conflict.sum()))


@torch.no_grad()
def strength_for_state(disps, mono, matrices, K, ii, jj, timestamps, sources):
    if disps.ndim != 3 or disps.shape != mono.shape or len(matrices) != len(disps):
        raise ValueError('State shape mismatch')
    if not all(torch.isfinite(x).all() for x in (disps, mono, matrices, K)):
        raise ValueError('Nonfinite state')
    if K.shape != (4,) or (K[:2] <= 0).any():
        raise ValueError('Invalid intrinsics')
    if len(timestamps) != len(disps) or len(ii) != len(jj):
        raise ValueError('State identity mismatch')
    if len(set(sources)) != len(sources) or any(i < 0 or i >= len(disps) for i in sources):
        raise ValueError('Invalid source slots')
    result = torch.ones_like(disps)
    rows = []
    for i in sources:
        n = torch.zeros_like(disps[i], dtype=torch.int16)
        bad = torch.zeros_like(n)
        evidence = []
        for j in past_pairs(ii, jj, timestamps, int(i)):
            comparable, conflict, receipt = pair_evidence(disps[i], disps[j], mono[i], mono[j], matrices[i], matrices[j], K)
            n += comparable.to(n.dtype); bad += conflict.to(n.dtype)
            evidence.append(dict(target_slot=j, target_input_timestamp=int(timestamps[j]), **receipt))
        gate = (n >= 2) & (bad >= 2)
        result[i] = torch.where(gate, .5, 1.)
        rows.append(dict(source_slot=int(i), source_input_timestamp=int(timestamps[i]), past_neighbors=evidence,
            two_view_pixels=int((n >= 2).sum()), attenuated_pixels=int(gate.sum()),
            strength_min=float(result[i].min()), strength_mean=float(result[i].mean())))
    return result, rows
