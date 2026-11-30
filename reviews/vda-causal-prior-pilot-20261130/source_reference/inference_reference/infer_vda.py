"""Official small metric VDA streaming API; one variant per independent process."""
import os,sys,pathlib,json,time,hashlib,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
sys.path.insert(0,str(ROOT/'toolchain/python_deps'))
os.environ.setdefault('HF_HUB_OFFLINE','1');os.environ.setdefault('HF_HOME',str(ROOT/'toolchain/cache/huggingface'))
sys.path.insert(0,str(ROOT/'upstream/Video-Depth-Anything'))
import numpy as np
import cv2
import torch
from video_depth_anything.video_depth_stream import VideoDepthAnything
DATA=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721'
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--variant',choices=['single','stream','flip'],required=True);a=parser.parse_args()
    out=TASK/'prior_cache'/('vda_'+a.variant);out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(4);free,total=torch.cuda.mem_get_info()
    if free<5.7*1024**3:raise RuntimeError('Insufficient local VRAM, other processes untouched')
    asset=json.loads((TASK/'reports/ASSET_vda.json').read_text());weights=TASK/'model_cache/vda'/asset['files'][0]['file']
    if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('Official checkpoint drift')
    torch.manual_seed(43);torch.cuda.manual_seed_all(43)
    model=VideoDepthAnything(encoder='vits',features=64,out_channels=[48,96,192,384])
    loaded=model.load_state_dict(torch.load(weights,map_location='cpu',weights_only=True),strict=True)
    print('STRICT_LOAD',loaded,flush=True);model=model.cuda().eval()
    manifest=json.loads((DATA/'INPUT_MANIFEST.json').read_text())
    receipt=dict(status='RUNNING',variant=a.variant,strict_load=True,model_revision=asset['revision'],checkpoint_sha256=sha(weights),frames=[],
        torch=torch.__version__,cuda=torch.version.cuda,device=torch.cuda.get_device_name(),input_size=518,image_hw=[360,640],
        precision='official autocast default '+str(torch.get_autocast_dtype('cuda')),causal=True,offline_GT_access=False,
        semantics='Metric checkpoint; no claim of correct metric scale on synthetic VIPER')
    rp=out/'RECEIPT.json';rp.write_text(json.dumps(receipt,indent=2))
    for i,record in enumerate(manifest['frames']):
        p=DATA/'rgb'/record['filename']
        if sha(p)!=record['sha256']:raise RuntimeError('Original RGB drift')
        rgb=cv2.resize(cv2.cvtColor(cv2.imread(str(p)),cv2.COLOR_BGR2RGB),(640,360),interpolation=cv2.INTER_LINEAR)
        if a.variant=='flip':rgb=rgb[:,::-1].copy()
        if a.variant=='single':
            model.transform=None;model.frame_cache_list=[];model.frame_id_list=[];model.id=-1
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        with torch.inference_mode():d=model.infer_video_depth_one(rgb,input_size=518,device='cuda',fp32=False)
        torch.cuda.synchronize()
        if a.variant=='flip':d=d[:,::-1].copy()
        if d.shape!=(360,640) or not np.isfinite(d).all() or (d<=0).any():raise RuntimeError('Nonpositive/nonfinite VDA output; no silent clipping')
        dest=out/f'{i:05d}.npz';np.savez_compressed(dest,depth=d.astype(np.float32))
        receipt['frames'].append(dict(index=i,rgb_id=record['rgb_id'],sha256=sha(dest),seconds=time.perf_counter()-start,
            peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
            min=float(d.min()),median=float(np.median(d)),max=float(d.max()),maximum_input_index=i,
            cache_frames=len(model.frame_cache_list)))
        rp.write_text(json.dumps(receipt,indent=2)+'\n')
        print('VDA',a.variant,i,receipt['frames'][-1]['seconds'],flush=True)
    receipt['status']='COMPLETE_64';rp.write_text(json.dumps(receipt,indent=2)+'\n')
    print('VDA_COMPLETE',a.variant,flush=True)
if __name__=='__main__':main()
