"""One synthetic native BA integration call; no scored trajectory or GT."""
import pathlib,sys,inspect
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'candidate/scripts'))
import runtime_local as r
from dsine_utils import *
import numpy as np,torch
from native_geometry import projection
from normal_adapter import install
import droid_backends
from lietorch import SE3
from src.depth_video import DepthVideo
verify_lock(execution=True)
assert sha(droid_backends.__file__)==EXT_SHA
assert pathlib.Path(inspect.getfile(DepthVideo))==r.SOURCE/'src/depth_video.py'
assert torch.cuda.mem_get_info()[0]>5.7*1024**3
torch.set_num_threads(4)
class Printer:
    def print(self,*a,**kw):pass
w=plan()['windows'][0];cfg=r.config(w['window'],43,ROOT/'results/PREFLIGHT_ONLY');cfg['tracking']['buffer']=2
torch.manual_seed(43);video=DepthVideo(cfg,Printer())
with np.load(path(w['cache'])/'features/00000.npz',allow_pickle=False) as z:feature=torch.from_numpy(z['feature'].copy()).cuda()
for i in range(2):video.append(i,torch.zeros(3,360,640),None,torch.ones(45,80),None,None,None,None,None,feature)
video.poses[:2]=torch.tensor([[0,0,0,0,0,0,1],[.05,-.01,.02,0,0,0,1]],device='cuda')
video.intrinsics[:2]=torch.tensor([40.,40.,40.,22.],device='cuda')
ii=torch.tensor([0,1],device='cuda');jj=torch.tensor([1,0],device='cuda')
coords,valid=projection(SE3(video.poses[:2]).matrix(),video.disps,video.intrinsics[0],ii,jj)
native,native_valid=droid_backends.projmap(video.poses,video.disps,video.intrinsics[0],ii,jj)
assert torch.equal(valid,native_valid[...,0].bool())
error=float((coords-native[...,:2].permute(0,3,1,2)).abs().max());assert error<2e-5
target=coords.clone();target[:,0,:,:20]+=2.
weight=torch.ones_like(target)*.8;eta=torch.ones((2,45,80),device='cuda')*.001
normal=torch.zeros((2,360,640,3),device='cuda');normal[0,...,2]=1;normal[1,...,0]=1
smooth=torch.ones((2,360,640),dtype=torch.bool,device='cuda')
out=ROOT/'results/native_smoke';out.mkdir(exist_ok=False)
video._normal_stage='FRONTEND_MAIN_LOOP_LOCAL_BA';video._normal_input_index=1
install(video,'NORMAL_U',out,plan(),w['window'],synthetic_cache=(normal,smooth))
torch.cuda.reset_peak_memory_stats()
video.ba(target.permute(0,2,3,1),weight.permute(0,2,3,1),eta,ii,jj,t0=1,t1=2,iters=1,enable_udba=True,enable_update_uncer=False)
calls=[json.loads(l) for l in (out/'BA_CALLS.jsonl').read_text().splitlines()]
assert len(calls)==1 and calls[0]['controlled'] and calls[0]['spatial_changed_visits']>0 and calls[0]['native_iterations']==1
assert calls[0]['factor_min']==.5 and calls[0]['factor_max']<=1.
assert torch.isfinite(video.poses[:2]).all() and torch.isfinite(video.disps[:2]).all()
write(ROOT/'results/NATIVE_PREFLIGHT.json',dict(status='PASS',torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),
    extension_path=droid_backends.__file__,extension_sha256=sha(droid_backends.__file__),native_source_file=inspect.getfile(DepthVideo),
    native_projection_max_error=error,native_projection_validity_exact=True,native_BA_calls=1,tracking_runs=0,
    peak_allocated_bytes=torch.cuda.max_memory_allocated(),GT_deserialized=False,remote_connections=0))
print('NORMAL_NATIVE_GPU_ADMISSION_PASS',flush=True)
