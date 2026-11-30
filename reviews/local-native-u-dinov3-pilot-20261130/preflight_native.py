"""GPU admission with the true native setter and unchanged affine initialization."""
import inspect
import pathlib
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'candidate/scripts'))
import runtime_local as r
from dinov3_utils import *
import numpy as np
import torch
import droid_backends
from src.depth_video import DepthVideo
from feature_observer import install,native_grid
verify_lock(execution=True)
assert sha(droid_backends.__file__)==EXT_SHA
assert pathlib.Path(inspect.getfile(DepthVideo))==r.SOURCE/'src/depth_video.py'
assert torch.cuda.mem_get_info()[0]>5.7*1024**3
torch.set_num_threads(4)
class Printer:
    def print(self,*args,**kwargs):pass
heads=[];records=[];w=plan()['windows'][0]
for arm in plan()['arms']:
    cfg=r.config(w['window'],43,ROOT/'results/PREFLIGHT_ONLY',arm)
    assert cfg['tracking']['buffer']==96 and not cfg['tracking']['frontend']['enable_online_ba'] and not cfg['mapping']['enable']
    assert cfg['tracking']['uncertainty_params']['gamma_depth']==.01
    cfg['tracking']['buffer']=2 # Admission allocation only; tracking config unchanged.
    torch.manual_seed(43);video=DepthVideo(cfg,Printer());heads.append(video.affine_weights.detach().cpu().clone())
    folder=ROOT/'feature_cache'/w['window'] if arm=='DINOV3_U' else path(w['cache'])/'features'
    with np.load(folder/'00000.npz',allow_pickle=False) as z:feature=torch.from_numpy(z['feature'].copy()).cuda()
    video._dinov3_stage='NATIVE_PREFLIGHT';out=ROOT/'results'/('preflight_'+arm)
    install(video,out,arm)
    video.append(0,torch.zeros(3,360,640),None,None,None,None,None,None,None,feature)
    assert torch.equal(video.dino_feats_resize[0],native_grid(feature))
    video._dinov3_finish_feature_observer()
    records.append(dict(arm=arm,coarse_shape=list(feature.shape),restored_shape=list(video.dino_feats_resize[0].shape),native_U_finite=bool(torch.isfinite(video.uncertainties[0]).all())))
    del video,feature;torch.cuda.empty_cache()
assert all(torch.equal(heads[0],v) for v in heads[1:])
write(ROOT/'results/NATIVE_PREFLIGHT.json',dict(status='PASS',torch=torch.__version__,cuda=torch.version.cuda,
    gpu=torch.cuda.get_device_name(),extension_path=droid_backends.__file__,extension_sha256=sha(droid_backends.__file__),
    source_file=inspect.getfile(DepthVideo),native_BA_calls=0,tracking_runs=0,records=records,
    same_seed_affine_exact=True,filler_use_dino_features=cfg['traj_filler']['use_dino_features'],GT_deserialized=False))
print('NATIVE_GPU_IDENTITY_PASS',flush=True)
