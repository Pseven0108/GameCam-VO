"""Replace only the reconstructed feature grid, before callers consume it.

The native setter keeps the original coarse CPU features and all state writes.
Its temporary bilinear U initialization is overwritten before it returns, using
the identical native affine/U equations and the selected cached feature grid.
No native extension, native BA argument or feature extractor is modified.
"""
import json
import pathlib
import types
import numpy as np
import torch
import torch.nn.functional as F


def native_grid(feature, hw=(360, 640)):
    if feature.ndim == 3:
        x = feature.permute(2, 0, 1).unsqueeze(0)
        return F.interpolate(x, size=hw, mode='bilinear', align_corners=False).squeeze(0)[:,3::8,3::8]
    x = feature.permute(0, 3, 1, 2)
    return F.interpolate(x, size=hw, mode='bilinear', align_corners=False)[:,:,3::8,3::8]


def install(video, loader, out=None):
    original = video._DepthVideo__item_setter
    assert not getattr(video, '_anyup_restore_installed', False)
    counts = dict(assignments=0, frames=0, stages={})

    @torch.no_grad()
    def setter(self, index, item):
        original(index, item)
        if len(item) <= 9 or item[9] is None:
            return
        timestamps = torch.as_tensor(item[0]).reshape(-1).detach().cpu()
        if not torch.equal(timestamps, timestamps.round()):
            raise RuntimeError('Fractional feature cache timestamp')
        ids = [int(t) for t in timestamps]
        grid = torch.stack([loader(t) for t in ids]).to(self.dino_feats_resize.device)
        if item[9].ndim == 3:
            assert len(ids) == 1
            grid = grid[0]
        assert grid.shape == self.dino_feats_resize[index].shape
        if not torch.isfinite(grid).all():
            raise RuntimeError('Nonfinite reconstructed features')
        self.dino_feats_resize[index] = grid
        if self.enable_affine_transform:
            # Match the native rank-dependent tensor layout exactly.
            stored = self.dino_feats_resize[index]
            features = stored.permute(1,2,0) if item[9].ndim == 3 else stored.permute(0,2,3,1)
            y = features @ self.affine_weights[:-1] + self.affine_weights[-1]
            self.temp_y_cdot[index] = y
            self.uncertainties[index] = torch.log(1.1 + torch.exp(y))
            if not torch.isfinite(self.uncertainties[index]).all():
                raise RuntimeError('Nonfinite native affine U initialization')
        counts['assignments'] += 1
        counts['frames'] += len(ids)
        stage = getattr(self, '_anyup_stage', 'UNLABELLED')
        counts['stages'][stage] = counts['stages'].get(stage, 0) + len(ids)
        if out is not None:
            from anyup_utils import write
            write(pathlib.Path(out)/'FEATURE_ASSIGNMENTS.json', counts)
    video._DepthVideo__item_setter = types.MethodType(setter, video)
    video._anyup_restore_installed = True
    video._anyup_restore_counts = counts
    return counts


def cache_loader(folder):
    folder = pathlib.Path(folder)
    def load(index):
        with np.load(folder/f'{index:05d}.npz', allow_pickle=False) as z:
            value = z['grid'].copy()
        assert value.shape == (384,45,80) and value.dtype == np.float32
        return torch.from_numpy(value)
    return load
