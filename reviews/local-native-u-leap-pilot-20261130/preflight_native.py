"""Model-import/native-extension admission only, no BA or tracking."""
import sys,json,pathlib,inspect
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'candidate/scripts'))
import runtime_local as r
import torch,droid_backends
from src.modules.droid_net import DroidNet
from src.tracker import Tracker
from src.frontend import Frontend
from src.backend import Backend
from src.trajectory_filler import PoseTrajectoryFiller
from src.depth_video import DepthVideo
from pilot_utils import verify_lock,write
verify_lock()
assert r.sha(droid_backends.__file__)=='de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc'
assert '/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W/' in inspect.getfile(DepthVideo)
assert torch.cuda.mem_get_info()[0]>5.7*1024**3
cfg=r.config(ROOT/'candidate/outputs/PREFLIGHT_ONLY')
assert cfg['tracking']['buffer']==96 and not cfg['tracking']['frontend']['enable_online_ba'] and not cfg['mapping']['enable']
assert cfg['tracking']['uncertainty_params']['gamma_depth']==.01
write(ROOT/'results/NATIVE_PREFLIGHT.json',dict(status='PASS',torch=torch.__version__,gpu=torch.cuda.get_device_name(),free_vram=torch.cuda.mem_get_info()[0],extension_path=droid_backends.__file__,extension_sha256=r.sha(droid_backends.__file__),source_file=inspect.getfile(DepthVideo),model_instances=0,native_BA_calls=0))
print('NATIVE_PREFLIGHT_PASS',flush=True)
