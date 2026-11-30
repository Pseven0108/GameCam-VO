"""Local native import, setter and one-step entry-weight algebra admission."""
import pathlib,sys,inspect
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'candidate/scripts'))
import runtime_local as r
from sentry_utils import *
import torch,numpy as np
from geometry_mass import matched_uniform,native_u_weight
verify_lock(execution=True)
import droid_backends
from src.depth_video import DepthVideo
from src.tracker import Tracker
assert sha(droid_backends.__file__)==EXT_SHA
assert pathlib.Path(inspect.getfile(DepthVideo))==r.SOURCE/'src/depth_video.py'
assert torch.cuda.mem_get_info()[0]>5.7*1024**3
torch.set_num_threads(4)
class Printer:
    def print(self,*a,**k):pass
cfg=r.config(plan()['windows'][0]['window'],43,ROOT/'results/PREFLIGHT_ONLY')
assert cfg['tracking']['buffer']==96 and not cfg['mapping']['enable'] and not cfg['tracking']['frontend']['enable_online_ba']
assert cfg['tracking']['uncertainty_params']['gamma_depth']==.01
cfg['tracking']['buffer']=4
torch.manual_seed(43);v=DepthVideo(cfg,Printer())
f=torch.linspace(-1,1,25*45*384,device='cuda').reshape(25,45,384)
v.append(0,torch.zeros((3,360,640)),None,None,None,None,None,None,None,f)
assert torch.isfinite(v.uncertainties[0]).all()
torch.manual_seed(43)
mass=torch.rand((5,2,45,80),device='cuda')
spatial=torch.rand((5,45,80),device='cuda')*2
ii=torch.tensor([0,0,1,2,2],device='cuda')
u,rows=matched_uniform(mass,spatial,ii)
for row in rows:assert row['error']<=row['tolerance']
raw=torch.rand((45,80),device='cuda')*.9+.05
desired=(raw+.25*(.5-raw)).clamp(0,1)
factor=desired/raw
assert torch.allclose(raw*factor,desired,atol=1e-7,rtol=0)
write(ROOT/'results/NATIVE_PREFLIGHT.json',dict(status='PASS',torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),
    extension_sha256=sha(droid_backends.__file__),native_BA_calls=0,tracking_runs=0,filler_use_dino_features=cfg['traj_filler']['use_dino_features'],
    GPU_mass_match_groups=len(rows),GPU_effective_factor_identity=True))
print('NATIVE_PREFLIGHT_PASS',flush=True)
