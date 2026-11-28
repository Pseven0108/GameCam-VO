"""Own-model priors; separate CUDA process from Tracker and no evaluation GT."""
import argparse,hashlib,json,pathlib,sys,time,traceback,os
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
# Actual dependencies are isolated to this task, never installed over the shared env.
if os.name=='nt':sys.path.insert(0,str(ROOT/'toolchain/python_deps'))
os.environ.setdefault('WANDB_MODE','disabled')
os.environ.setdefault('WANDB_SILENT','true')
os.environ.setdefault('HF_HUB_OFFLINE','1')
os.environ.setdefault('HF_HOME',str(ROOT/'toolchain/cache/huggingface'))
import numpy as np
import cv2
import torch
DATA=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721'
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--model',choices=['unidepth'],required=True);ap.add_argument('--smoke-only',action='store_true');ap.add_argument('--continue-smoke',action='store_true');a=ap.parse_args()
    torch.set_num_threads(4)
    free,total=torch.cuda.mem_get_info()
    if free<5.7*1024**3:raise RuntimeError('Not enough local VRAM; other jobs untouched')
    info=json.loads((DATA/'INPUT_MANIFEST.json').read_text());k=info['K_640x360']
    K=torch.tensor([[k[0],0,k[2]],[0,k[1],k[3]],[0,0,1]],dtype=torch.float32,device='cuda')
    asset=json.loads((TASK/'reports'/f'ASSET_{a.model}.json').read_text())
    weights=TASK/'model_cache'/a.model/asset['files'][-1]['file']
    if sha(weights)!=asset['files'][-1]['sha256']:raise RuntimeError('Weight hash drift')
    torch.manual_seed(43);torch.cuda.manual_seed_all(43)
    if a.model=='unidepth':
        sys.path.insert(0,str(ROOT/'upstream/UniDepth'))
        from unidepth.models import UniDepthV2
        from safetensors.torch import load_file
        config=json.loads((weights.parent/'config.json').read_text())
        model=UniDepthV2(config)
        loaded=model.load_state_dict(load_file(str(weights)),strict=True)
        model=model.cuda().eval();model.resolution_level=0
        print('STRICT_LOAD',loaded,flush=True)
        def predict(rgb):
            result=model.infer(torch.from_numpy(rgb.copy()).permute(2,0,1),K.clone())
            return result['depth'][0,0].float().cpu().numpy(),result['confidence'][0,0].float().cpu().numpy()
    else:
        sys.path.insert(0,str(ROOT/'upstream/Video-Depth-Anything'))
        from video_depth_anything.video_depth_stream import VideoDepthAnything
        config=dict(encoder='vits',features=64,out_channels=[48,96,192,384])
        state=torch.load(weights,map_location='cpu',weights_only=True)
        models={}
        for key in ['single','stream','flip']:
            m=VideoDepthAnything(**config);loaded=m.load_state_dict(state,strict=True)
            models[key]=m.cuda().eval();print('STRICT_LOAD',key,loaded,flush=True)
        def predict(rgb):
            single=models['single'];single.transform=None;single.frame_cache_list=[];single.frame_id_list=[];single.id=-1
            ds=single.infer_video_depth_one(rgb,input_size=518,device='cuda',fp32=False)
            dm=models['stream'].infer_video_depth_one(rgb,input_size=518,device='cuda',fp32=False)
            df=models['flip'].infer_video_depth_one(rgb[:,::-1].copy(),input_size=518,device='cuda',fp32=False)[:,::-1].copy()
            return dm,ds,df
    out=TASK/'prior_cache'/a.model;stats=out/'RECEIPT.json'
    if a.continue_smoke:
        receipt=json.loads(stats.read_text())
        if receipt['status']!='SMOKE_PASSED' or len(receipt['frames'])!=1:raise RuntimeError('Only a passed deliberate smoke can continue')
        if sha(out/'00000.npz')!=receipt['frames'][0]['sha256']:raise RuntimeError('Passed smoke output changed')
        receipt['status']='CONTINUING_PASSED_SMOKE';start_index=1
    else:
        out.mkdir(parents=True,exist_ok=False)
        receipt=dict(status='RUNNING',model=a.model,model_revision=asset['revision'],strict_load=True,
            image_hw=[360,640],camera_K=k,frames=[],scope='local_train_development',no_GT=True,
            torch=torch.__version__,cuda=torch.version.cuda,device=torch.cuda.get_device_name(),
            source_file_sha256=sha(ROOT/'upstream/UniDepth/unidepth/models/unidepthv2/unidepthv2.py'),
            checkpoint_sha256=sha(weights),rgb_format='uint8 RGB; official infer divides by255 and normalizes once',
            uncertainty_semantics='estimated scale-invariant error, lower better; not calibrated variance')
        start_index=0
    stats.write_text(json.dumps(receipt,indent=2))
    selected=info['frames'][:1] if a.smoke_only else info['frames']
    for i,record in enumerate(selected):
        if i<start_index:continue
        path=DATA/'rgb'/record['filename']
        if sha(path)!=record['sha256']:raise RuntimeError('RGB changed')
        rgb=cv2.cvtColor(cv2.imread(str(path)),cv2.COLOR_BGR2RGB)
        rgb=cv2.resize(rgb,(640,360),interpolation=cv2.INTER_LINEAR)
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        with torch.inference_mode():values=predict(rgb)
        torch.cuda.synchronize()
        if a.model=='unidepth':fields=dict(depth=values[0],predicted_error=values[1])
        else:fields=dict(depth=values[0],single=values[1],flip_depth=values[2])
        for name,value in fields.items():
            if value.shape!=(360,640) or not np.isfinite(value).all() or (value<=0).any():raise RuntimeError('Invalid '+name)
        dest=out/f'{i:05d}.npz';np.savez_compressed(dest,**fields)
        receipt['frames'].append(dict(index=i,rgb_id=record['rgb_id'],sha256=sha(dest),seconds=time.perf_counter()-start,
            peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
            summary={n:dict(min=float(v.min()),median=float(np.median(v)),max=float(v.max())) for n,v in fields.items()}))
        stats.write_text(json.dumps(receipt,indent=2)+'\n')
        print('PRIOR',a.model,i,receipt['frames'][-1]['seconds'],flush=True)
    receipt['status']='SMOKE_PASSED' if a.smoke_only else 'COMPLETE_64';stats.write_text(json.dumps(receipt,indent=2)+'\n')
    print('PRIOR_COMPLETE',a.model,flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        traceback.print_exc();raise
