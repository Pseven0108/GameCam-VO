"""Imports and native GPU setter identity; no tracking and no BA calls."""
import sys
import inspect
import pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'candidate/scripts'))
import runtime_local as r
from anyup_utils import *
import torch
import droid_backends
from src.modules.droid_net import DroidNet
from src.tracker import Tracker
from src.depth_video import DepthVideo
from feature_restore import install,native_grid
verify_lock(execution=True)
assert sha(droid_backends.__file__)==EXT_SHA
assert pathlib.Path(inspect.getfile(DepthVideo))==r.SOURCE/'src/depth_video.py'
assert torch.cuda.mem_get_info()[0]>5.7*1024**3
torch.set_num_threads(4)
class Printer:
    def print(self,*args,**kwargs):pass
cfg=r.config(plan()['windows'][0]['window'],43,ROOT/'results/PREFLIGHT_ONLY')
assert cfg['tracking']['buffer']==96 and not cfg['tracking']['frontend']['enable_online_ba'] and not cfg['mapping']['enable']
assert cfg['tracking']['uncertainty_params']['gamma_depth']==.01
cfg['tracking']['buffer']=4 # Tiny synthetic admission allocation, not a trajectory configuration.
torch.manual_seed(43)
video=DepthVideo(cfg,Printer())
torch.manual_seed(43)
other=DepthVideo(cfg,Printer())
assert torch.equal(video.affine_weights,other.affine_weights)
f=torch.linspace(-1,1,25*45*384,device='cuda').reshape(25,45,384)
install(other,lambda t:native_grid(f).cpu())
for v in [video,other]:
    v.append(0,torch.zeros(3,360,640),None,None,None,None,None,None,None,f)
for name in ['dino_feats','dino_feats_resize','temp_y_cdot','uncertainties']:
    assert torch.equal(getattr(video,name),getattr(other,name)),name
write(ROOT/'results/NATIVE_PREFLIGHT.json',dict(status='PASS',torch=torch.__version__,cuda=torch.version.cuda,
      gpu=torch.cuda.get_device_name(),extension_path=droid_backends.__file__,extension_sha256=sha(droid_backends.__file__),
      source_file=inspect.getfile(DepthVideo),native_BA_calls=0,tracking_runs=0,identity_reconstruction_exact=True,
      filler_use_dino_features=cfg['traj_filler']['use_dino_features']))
print('NATIVE_GPU_IDENTITY_PASS',flush=True)
