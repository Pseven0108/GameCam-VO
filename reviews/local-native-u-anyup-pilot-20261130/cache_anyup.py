"""Single-image AnyUp admission followed by a fixed 256-frame offline cache."""
import os
os.environ['PYTHONDONTWRITEBYTECODE']='1'
import datetime
import gc
import pathlib
import sys
import time
import traceback
import cv2
import numpy as np
import torch
from anyup_utils import *
sys.path.insert(0,str(ROOT/'upstream/anyup'))
from anyup.model import AnyUp


def main():
    verify_lock(execution=True)
    assert read(ROOT/'results/CPU_TESTS.json')['status']=='PASS'
    assert read(ROOT/'results/ANYUP_CPU_IMPORT.json')['status']=='PASS'
    assert not (ROOT/'CACHE_START.json').exists()
    free,total=torch.cuda.mem_get_info()
    assert free>5.7*1024**3, 'Insufficient VRAM; no automatic smaller workload'
    torch.cuda.set_per_process_memory_fraction(.8)
    torch.set_num_threads(4)
    torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    p=plan()['anyup']
    assert p['dtype']=='FP32' and not p['autocast'] and not p['use_natten']
    write(ROOT/'CACHE_START.json',dict(status='STARTED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),frames=256,
          torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),free_vram_bytes=free))
    model=AnyUp().eval()
    strict=model.load_state_dict(torch.load(ROOT/'weights/anyup_paper.pth',map_location='cpu',weights_only=True),strict=True)
    model=model.cuda()
    mean=torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None]
    std=torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
    records=[]
    for w in plan()['windows']:
        m=manifest(w['window']);data=path(w['data']);cache=path(w['cache'])
        folder=ROOT/'feature_cache'/w['window'];folder.mkdir(exist_ok=False)
        rows=[]
        for i,r in enumerate(m['frames']):
            if __import__('shutil').disk_usage(ROOT).free<10*1024**3:raise RuntimeError('Disk floor')
            rgb=data/'rgb'/r['filename']
            assert sha(rgb)==r['sha256']
            image=cv2.imread(str(rgb),cv2.IMREAD_COLOR)
            assert image is not None
            image=cv2.resize(image,(640,360))
            image=torch.from_numpy(image).float().permute(2,0,1)[[2,1,0]][None].cuda()/255.0
            image=(image-mean)/std
            with np.load(cache/'features'/f'{i:05d}.npz',allow_pickle=False) as z:
                feature=torch.from_numpy(z['feature'].copy()).permute(2,0,1)[None].cuda()
            assert feature.shape==(1,384,25,45) and feature.dtype==torch.float32
            torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();started=time.perf_counter()
            with torch.inference_mode(),torch.autocast('cuda',enabled=False):
                result=model(image,feature,output_size=(360,640),q_chunk_size=p['q_chunk_size'])
            torch.cuda.synchronize()
            elapsed=time.perf_counter()-started
            assert result.shape==(1,384,360,640) and result.dtype==torch.float32 and torch.isfinite(result).all()
            grid=result[0,:,3::8,3::8].contiguous().cpu().numpy()
            assert grid.shape==(384,45,80)
            file=folder/f'{i:05d}.npz'
            np.savez_compressed(file,grid=grid)
            row=dict(index=i,rgb_id=r['rgb_id'],rgb_sha256=r['sha256'],sha256=sha(file),shape=list(grid.shape),dtype=str(grid.dtype),
                     seconds=elapsed,peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved())
            if not records:
                write(ROOT/'results/ANYUP_GPU_SMOKE.json',dict(status='PASS',window=w['window'],**row,
                      full_output_shape=list(result.shape),model_strict_load=str(strict),GT_deserialized=False,
                      reused_as_first_cache_frame=True))
                print('ANYUP_GPU_SMOKE_PASS',json.dumps(row),flush=True)
            rows.append(row);records.append(dict(window=w['window'],**row))
            write(folder/'PARTIAL_RECEIPT.json',dict(status='IN_PROGRESS',records=rows))
            write(ROOT/'results/CACHE_PROGRESS.json',dict(window=w['window'],index=i,completed=len(records),total=256))
            print('CACHED',w['environment'],i,'of64',round(elapsed,3),'s',flush=True)
            del image,feature,result,grid
        write(folder/'COMPLETE.json',dict(status='COMPLETE',frames=64,records=rows,model_sha256=sha(ROOT/'weights/anyup_paper.pth'),
                  source_commit=ANYUP_COMMIT,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    del model
    gc.collect();torch.cuda.empty_cache()
    write(ROOT/'CACHE_COMPLETE.json',dict(status='COMPLETE',frames=len(records),records=records,
          inference_seconds=sum(r['seconds'] for r in records),GT_deserialized=False,remote_connections=0,
          utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('ANYUP_CACHE_COMPLETE',len(records),flush=True)


if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'CACHE_FAILURE.json',dict(status='FAILED',traceback=traceback.format_exc()))
        raise
