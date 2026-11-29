"""Official frozen LEAP/Pi3 forwards in separate local GPU processes; no GT."""
import argparse,gc,importlib.util,json,sys,time,traceback
import numpy as np
from PIL import Image
from pilot_utils import *

def load_images(indices,hw):
    import torch
    imgs=[]
    for index in indices:
        with Image.open(rgb_paths()[index]) as im:
            imgs.append(np.asarray(im.convert('RGB').resize(tuple(hw[::-1]),Image.Resampling.BILINEAR)).copy())
    return torch.from_numpy(np.stack(imgs)).permute(0,3,1,2).float()[None].cuda()

def run_leap(smoke):
    import torch
    from omegaconf import OmegaConf
    p=plan()['leap'];sys.path.insert(0,str(LEAP/'main'))
    from leap.leap_kernel import LeapKernel
    model=LeapKernel(OmegaConf.load(LEAP/'configs/demo.yaml'))
    state=torch.load(LEAP_WEIGHT,map_location='cpu',weights_only=True)
    model.load_state_dict(state.get('state_dict',state),strict=True);del state
    model.eval().cuda()
    # Query at native BA grid origins, with explicit half-pixel resizing.
    xx=torch.linspace(2,77,p['query_grid']).round()*8
    yy=torch.linspace(2,42,p['query_grid']).round()*8
    yy,xx=torch.meshgrid(yy,xx,indexing='ij')
    xy=torch.stack((xx.flatten(),yy.flatten()),-1)
    xy=(xy+.5)*torch.tensor([p['input_hw'][1]/640,p['input_hw'][0]/360])-.5
    querytimes=[0] if smoke else p['query_frames_per_chunk']
    q=torch.cat([torch.cat((torch.full((len(xy),1),float(t)),xy),-1) for t in querytimes])[None].cuda()
    rows=[]
    for a,b in p['chunks'][:1] if smoke else p['chunks']:
        out=ROOT/'predictions/leap'/('SMOKE.npz' if smoke else f'chunk_{a:02d}_{b:02d}.npz')
        if out.exists():raise FileExistsError(out)
        x=load_images(range(a,b),p['input_hw']);torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();t=time.perf_counter()
        with torch.inference_mode():
            tracks,_,vis,(cx,cy),dyn,_=model(x,q,iters=p['iters'])
            if not smoke:
                qi=q.clone();qi[:,:,0]=(b-a)-1-qi[:,:,0]
                it,_,iv,(icx,icy),idy,_=model(x.flip(1).clone(),qi,iters=p['iters'])
                # Exact official backward-completion rule, then restore query positions.
                missing=tracks==0;mask=missing[:,:,:,0]
                tracks[missing]=it.flip(1)[missing]
                vis[mask]=iv.flip(1)[mask];cx[mask]=icx.flip(1)[mask];cy[mask]=icy.flip(1)[mask];dyn[mask]=idy.flip(1)[mask]
                for j in range(q.shape[1]):
                    qt=int(q[0,j,0]);tracks[0,qt,j]=q[0,j,1:];vis[0,qt,j]=1
        torch.cuda.synchronize();elapsed=time.perf_counter()-t
        arrays={name:z.detach().float().cpu().numpy() for name,z in [('tracks',tracks),('visibility',vis),('cov_x',cx),('cov_y',cy),('dynamic',dyn),('queries',q)]}
        if not all(np.isfinite(v).all() for v in arrays.values()):raise RuntimeError('LEAP nonfinite')
        if min(arrays['cov_x'].min(),arrays['cov_y'].min())<0:raise RuntimeError('Negative LEAP scale')
        np.savez_compressed(out,**arrays,input_indices=np.arange(a,b),rgb_ids=np.arange(1658+a,1658+b),input_hw=p['input_hw'])
        row=dict(start=a,end=b,queries=q.shape[1],seconds=elapsed,peak_allocated_bytes=torch.cuda.max_memory_allocated(),sha256=sha(out),dynamic_fraction_gt09=float((arrays['dynamic']>.9).mean()),path=out.name)
        rows.append(row);write(ROOT/'predictions/leap'/('SMOKE.json' if smoke else 'PROGRESS.json'),dict(rows=rows))
        print('LEAP_CHUNK',row,flush=True)
        del x,tracks,vis,cx,cy,dyn,arrays
        if not smoke:del it,iv,icx,icy,idy
        gc.collect();torch.cuda.empty_cache()
    write(ROOT/'predictions/leap'/('SMOKE_COMPLETE.json' if smoke else 'COMPLETE.json'),dict(status='COMPLETE',rows=rows,weight_sha256=sha(LEAP_WEIGHT),whole_LEAP_VO=False,DROID_or_GT_access=False))

def run_pi3():
    import torch,types
    old=platform_path('D:/aaa/GameCam-VO-TASK010-A/experiments/TASK010-A/scripts/infer_candidates.py')
    spec=importlib.util.spec_from_file_location('frozen_task010_inference',old);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    folder=ROOT/'predictions/pi3';frames=manifest()['frames'];oldlock=json.loads((PI3_OLD/'PREDICTION_SHA256.json').read_text());rows=[]
    # Preserve and directly reuse the already matched 32 frozen score maps.
    for f in frames[:32]:
        name=f'{f["rgb_id"]:05d}.npz';path=PI3_OLD/name
        if sha(path)!=oldlock[name]:raise RuntimeError('Pi3 frozen prediction changed')
        rows.append(dict(rgb_id=f['rgb_id'],path=str(path),sha256=sha(path),reused=True))
    ds=dict(rgb_ids=[f['rgb_id'] for f in frames],rgb_dir=str(DATA/'rgb'))
    original_read=module.read_inputs
    def reader(ds,limit):
        result=[];pil=[]
        for path in rgb_paths():
            with Image.open(path) as im:
                image=im.convert('RGB');pil.append(image.copy());wh=module.resize_size(*image.size,limit)
                result.append(torch.from_numpy(np.asarray(image.resize(wh,Image.Resampling.LANCZOS)).copy()).permute(2,0,1).float()/255)
        return result,pil
    module.read_inputs=reader
    source=platform_path('D:/aaa/external_models/Pi3MOS-SLAM_TASK008_FRESH');sys.path.insert(0,str(source))
    from pi3.models.pi3 import Pi3
    from safetensors.torch import load_file
    checkpoint=platform_path('D:/aaa/external_models/pi3mos_task008_weights/pi3mos_official.pth')
    with module.empty_parameters():model=Pi3()
    model.load_state_dict(load_file(str(checkpoint)),strict=True,assign=True);model.cuda().eval()
    imgs,_=reader(ds,255000);records=[]
    for index in range(32,64):
        ids=[max(0,index+o) for o in [-10,-5,0]];x=torch.stack([imgs[t] for t in ids])[None].cuda()
        torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();t=time.perf_counter()
        with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16):pred=model(x)
        torch.cuda.synchronize();elapsed=time.perf_counter()-t
        r=module.save_prediction(folder,1658+index,[1658+i for i in ids],pred['dynamic_masks'][0,-1,0,:,:,0],pred['conf'][0,-1,:,:,0],pred['local_points'][0,-1,:,:,2])
        path=folder/f'{1658+index:05d}.npz'
        rows.append(dict(rgb_id=1658+index,path=str(path),sha256=sha(path),reused=False))
        records.append(dict(index=index,seconds=elapsed,peak_allocated_bytes=torch.cuda.max_memory_allocated(),**r))
        write(folder/'PROGRESS.json',dict(records=records));print('PI3_FRAME',index,round(elapsed,3),flush=True)
        del x,pred
    write(folder/'COMPLETE.json',dict(status='COMPLETE',rows=rows,records=records,weight_sha256=sha(checkpoint),new_forwards=32,reused_predictions=32,GT_access=False))

def main():
    import torch
    ap=argparse.ArgumentParser();ap.add_argument('model',choices=['leap-smoke','leap','pi3']);a=ap.parse_args()
    verify_lock();torch.set_num_threads(2);torch.manual_seed(43);torch.cuda.manual_seed_all(43);np.random.seed(43)
    if torch.cuda.mem_get_info()[0]<5.5*1024**3:raise RuntimeError('Insufficient free VRAM; no other process touched')
    torch.cuda.set_per_process_memory_fraction(.8)
    receipt=ROOT/'logs'/f'{a.model}_execution.json'
    try:
        if a.model=='pi3':run_pi3()
        else:run_leap(a.model.endswith('smoke'))
        write(receipt,dict(status='COMPLETE',model=a.model,torch=torch.__version__,gpu=torch.cuda.get_device_name(),remote_connections=0))
    except BaseException:
        write(receipt,dict(status='FAILED',traceback=traceback.format_exc(),model=a.model));raise
if __name__=='__main__':main()
