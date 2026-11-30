"""Existing native DROID-W with task-local offline providers; no GT reader."""
import pathlib
import sys
import types
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dinov3_utils import path, window, manifest, sha, write
TASK = ROOT / 'candidate'
SOURCE = path('D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W')
OLD = path('D:/aaa/GameCam-VO/baselines/droid_w/upstream')
ASSETS = path('D:/aaa/GameCam-VO/data/sota_assets/DROID_W')
sys.path[:0] = [str(TASK/'src'), str(SOURCE), str(OLD),
    str(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/CADP_DR_EXPERIMENTAL_BRANCH')),
    str(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/scripts'))]
third = types.ModuleType('thirdparty')
third.__path__ = [str(OLD/'thirdparty')]
sys.modules.setdefault('thirdparty', third)


def config(name, seed, out, arm='BASE_U_1'):
    import yaml
    cfg = yaml.safe_load(path('D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml').read_text())
    k = manifest(name)['K_640x360']
    cfg['cam'].update(H=1080, W=1920, H_out=360, W_out=640, H_edge=0, W_edge=0,
                      fx=k[0]*3, fy=k[1]*3, cx=k[2]*3, cy=k[3]*3)
    cfg.update(scene='native', dataset='youtube', stride=1, max_frames=-1, droidvis=False,
               gui=False, save_gt_poses=False, setup_seed=seed)
    cfg['data'].update(output=str(out), input_folder=str(path(window(name)['data'])/'rgb'))
    cfg['tracking']['pretrained'] = str(ASSETS/'weights/droid.pth')
    cfg['tracking']['buffer'] = 96
    cfg['tracking']['uncertainty_params']['visualize'] = False
    cfg['mono_prior'].update(save_depth=False, save_feature=False)
    if arm=='DINOV3_U':cfg['mono_prior']['feature_extractor']='dinov3_vits16'
    cfg['mapping']['eval_before_final_ba'] = False
    return cfg


def stream_class(name):
    from src.utils.datasets import RGB_NoPose
    data = path(window(name)['data'])
    class Stream(RGB_NoPose):
        def __init__(self, cfg):
            super().__init__(cfg)
            self.info = manifest(name)
            self.ids = [f['rgb_id'] for f in self.info['frames']]
            self.color_paths = [str(data/'rgb'/f['filename']) for f in self.info['frames']]
            self.n_img = len(self.color_paths)
            import numpy as np
            np.testing.assert_allclose(self.get_intrinsic().cpu().numpy(), self.info['K_640x360'], atol=5e-5, rtol=0)
            for p, f in zip(self.color_paths, self.info['frames']):
                if sha(p) != f['sha256']:
                    raise RuntimeError('JPEG identity drift')
    return Stream
