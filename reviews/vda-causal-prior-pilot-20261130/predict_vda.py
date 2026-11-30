"""Thin reuse of the official cached-stream API; one local model process."""
import argparse
import os
import pathlib
import sys
import time
import numpy as np
from common import ROOT,plan,window_info,read,write,sha


def reset(model):
    model.transform=None;model.frame_cache_list=[];model.frame_id_list=[];model.id=-1


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['preflight','cache'],required=True)
    parser.add_argument('--window');parser.add_argument('--arm',choices=['VDA_SINGLE','VDA_STREAM']);args=parser.parse_args()
    p=plan();source=pathlib.Path(p['sources']['vda'])
    sys.path[:0]=[str(source),str(ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/toolchain/python_deps')]
    os.environ.setdefault('HF_HUB_OFFLINE','1');os.environ.setdefault('HF_HOME',str(ROOT/'toolchain/cache/huggingface'))
    import cv2
    import torch
    from video_depth_anything.video_depth_stream import VideoDepthAnything
    torch.set_num_threads(4);torch.manual_seed(43);torch.cuda.manual_seed_all(43)
    free,total=torch.cuda.mem_get_info()
    if free<5.7*1024**3:raise RuntimeError('Insufficient current local VRAM for VDA;other workloads untouched')
    weights=pathlib.Path(p['vda_weights'])
    if sha(weights)!=p['vda_asset']['files'][0]['sha256']:raise RuntimeError('Frozen checkpoint drift')
    model=VideoDepthAnything(encoder='vits',features=64,out_channels=[48,96,192,384])
    loaded=model.load_state_dict(torch.load(weights,map_location='cpu',weights_only=True),strict=True)
    print('STRICT_LOAD',loaded,flush=True);model=model.cuda().eval()
    if torch.get_autocast_dtype('cuda')!=torch.float16:raise RuntimeError('Official FP16 autocast contract drift')
    info=window_info(args.window) if args.window else p['windows'][0]
    manifest=read(pathlib.Path(info['data'])/'INPUT_MANIFEST.json')
    images={}
    def image(index):
        if index not in images:
            f=manifest['frames'][index];path=pathlib.Path(info['data'])/'rgb'/f['filename']
            if sha(path)!=f['sha256']:raise RuntimeError('RGB identity drift')
            rgb=cv2.cvtColor(cv2.imread(str(path)),cv2.COLOR_BGR2RGB)
            images[index]=cv2.resize(rgb,(640,360),interpolation=cv2.INTER_LINEAR)
        return images[index]
    def forward(rgb):
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        with torch.inference_mode():d=model.infer_video_depth_one(rgb,input_size=518,device='cuda',fp32=False)
        torch.cuda.synchronize();seconds=time.perf_counter()-start
        if d.shape!=(360,640) or not np.isfinite(d).all() or (d<=0).any():raise RuntimeError('Invalid raw metric VDA prediction')
        return d.copy(),dict(seconds=seconds,peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
           official_id=model.id,cache_frames=len(model.frame_cache_list),frame_ids=list(model.frame_id_list))
    if args.mode=='preflight':
        out=ROOT/'results/VDA_PREFLIGHT.json'
        if out.exists():raise RuntimeError('Preflight already exists')
        start=time.perf_counter();reset(model);single,resource=forward(image(0))
        reset(model);outputs=[];resources=[]
        for i in range(16):
            d,r=forward(image(i));outputs.append(d);resources.append(r)
            if max(r['frame_ids'])>i or r['official_id']!=i:raise RuntimeError('Official cache timestamp drift')
        tolerance=p['preflight']['first_frame_allclose']
        if not np.allclose(single,outputs[0],**tolerance):raise RuntimeError('Fresh single/stream first frame mismatch')
        reset(model);replay=[]
        for i in range(16):replay.append(forward(image(i))[0])
        for a,b in zip(outputs,replay):
            if not np.allclose(a,b,**p['preflight']['prefix_replay_allclose']):raise RuntimeError('Causal prefix/reset replay failed')
        reset(model)
        for i in range(15):forward(image(0))
        different,_=forward(image(15))
        effect=float(np.max(np.abs(different-outputs[-1])))
        if effect<=1e-5:raise RuntimeError('No detectable historical-state effect')
        reset(model);reset_first,_=forward(image(0))
        if not np.allclose(reset_first,single,**tolerance):raise RuntimeError('Sequence cache contaminated after reset')
        old=info.get('existing_vda',{})
        reused_errors=[]
        if old:
            for arm,index,new in [('VDA_SINGLE',0,single),('VDA_STREAM',0,outputs[0]),('VDA_STREAM',15,outputs[15])]:
                with np.load(pathlib.Path(old[arm])/f'{index:05d}.npz',allow_pickle=False) as data:d=data['depth']
                if not np.allclose(d,new,**tolerance):raise RuntimeError('Historical Day cache not numerically compatible')
                reused_errors.append(dict(arm=arm,index=index,max_abs_error=float(np.max(np.abs(d-new)))))
        write(out,dict(status='PASS',torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0),
          checkpoint_sha256=sha(weights),first_frame_agreement=True,prefix_replay_agreement=True,sequence_reset_isolated=True,
          history_effect_max_abs=effect,historical_day_cache_checks=reused_errors,
          one_frame_resources=resource,stream16_resources=resources,seconds=time.perf_counter()-start,
          GT_read=False,future_inputs_used=False))
        print('VDA_PREFLIGHT_PASS',effect,flush=True);return
    if args.arm is None or args.window is None:raise RuntimeError('Cache mode needs frozen window/arm')
    out=ROOT/'cache'/info['window']/args.arm;out.mkdir(parents=True,exist_ok=False)
    receipt=dict(status='STARTED',window=info['window'],environment=info['environment'],arm=args.arm,frames=[],
      checkpoint_sha256=sha(weights),model_revision=p['vda_asset']['revision'],input_size=518,image_hw=[360,640],
      torch=torch.__version__,cuda=torch.version.cuda,precision='official FP16 autocast',GT_read=False,
      context='RESET_PER_FRAME' if args.arm=='VDA_SINGLE' else 'ALL_EARLIER_WINDOW_FRAMES',remote_connections=0)
    write(out/'RECEIPT.json',receipt);reset(model)
    for i,f in enumerate(manifest['frames']):
        if args.arm=='VDA_SINGLE':reset(model)
        d,resources=forward(image(i))
        if args.arm=='VDA_STREAM' and (resources['official_id']!=i or max(resources['frame_ids'])>i):
            raise RuntimeError('Noncausal state receipt')
        if args.arm=='VDA_SINGLE' and (resources['official_id']!=0 or max(resources['frame_ids'])!=0):
            raise RuntimeError('Single-frame cache did not reset')
        path=out/f'{i:05d}.npz';np.savez_compressed(path,depth=d.astype(np.float32))
        receipt['frames'].append(dict(index=i,rgb_id=f['rgb_id'],rgb_sha256=f['sha256'],path=str(path),sha256=sha(path),
          maximum_input_index=i,**resources))
        write(out/'RECEIPT.json',receipt);print('VDA_FRAME',args.arm,info['environment'],i,flush=True)
    receipt['status']='COMPLETE_64';write(out/'RECEIPT.json',receipt)


if __name__=='__main__':main()
