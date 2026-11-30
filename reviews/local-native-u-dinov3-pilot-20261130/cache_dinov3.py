"""Single-frame FP32 admission, then approved 256-frame candidate cache."""
import os
os.environ['PYTHONDONTWRITEBYTECODE']='1'
import datetime
import argparse
import gc
import sys
import time
import traceback
import cv2
import numpy as np
import torch
from dinov3_utils import *
from model_local import load_model,preprocess

def main(phase):
    verify_lock(execution=True)
    for f in ['CPU_TESTS.json','DINOV3_CPU_IMPORT.json']:assert read(ROOT/'results'/f)['status']=='PASS'
    if phase=='smoke':
        assert not (ROOT/'CACHE_START.json').exists(),'No automatic cache reruns'
    else:
        assert read(ROOT/'CACHE_SMOKE_COMPLETE.json')['status']=='PASS'
        assert read(ROOT/'results/NATIVE_PREFLIGHT.json')['status']=='PASS'
        assert not (ROOT/'CACHE_FAILURE.json').exists() and not (ROOT/'CACHE_RESUME.json').exists()
        write(ROOT/'CACHE_RESUME.json',dict(status='STARTED_APPROVED_REMAINING255'))
    free,total=torch.cuda.mem_get_info();assert free>5.7*1024**3
    torch.cuda.set_per_process_memory_fraction(.8);torch.set_num_threads(4);torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    if phase=='smoke':
        write(ROOT/'CACHE_START.json',dict(status='STARTED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            frames=256,torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),free_vram_bytes=free))
    model,strict=load_model();model=model.cuda()
    dtypes={};hooks=[]
    def capture(name):
        def hook(module,args,value):
            def collect(x):
                if isinstance(x,torch.Tensor):return [str(x.dtype)]
                if isinstance(x,(list,tuple)):return [d for y in x for d in collect(y)]
                return []
            dtypes[name]=sorted(set(collect(value)))
        return hook
    for name,module in [('patch_embed',model.patch_embed),('first_block',model.blocks[0]),('last_block',model.blocks[-1]),('norm',model.norm),('rope',model.rope_embed)]:
        hooks.append(module.register_forward_hook(capture(name)))
    records=[] if phase=='smoke' else [read(ROOT/'CACHE_SMOKE_COMPLETE.json')['record']]
    for w in plan()['windows']:
        folder=ROOT/'feature_cache'/w['window']
        if phase=='full' and w['window']==plan()['windows'][0]['window']:
            rows=read(folder/'PARTIAL_RECEIPT.json')['records'];assert len(rows)==1
        else:
            folder.mkdir(exist_ok=False);rows=[]
        for i,r in enumerate(manifest(w['window'])['frames']):
            if i<len(rows):
                assert sha(folder/f'{i:05d}.npz')==rows[i]['sha256'];continue
            if shutil.disk_usage(ROOT).free<10*1024**3:raise RuntimeError('Disk floor')
            rgb=path(w['data'])/'rgb'/r['filename'];assert sha(rgb)==r['sha256']
            raw=cv2.imread(str(rgb),cv2.IMREAD_COLOR);assert raw is not None
            raw=cv2.resize(raw,(640,360))
            image=torch.from_numpy(raw).float().permute(2,0,1)[[2,1,0]][None].cuda()/255.0
            image=preprocess(image,'cuda');assert image.shape==(1,3,352,640)
            torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();started=time.perf_counter()
            with torch.inference_mode(),torch.autocast('cuda',enabled=False):
                output=model.forward_features(image)
                tokens=output['x_norm_patchtokens']
            torch.cuda.synchronize();elapsed=time.perf_counter()-started
            assert tokens.shape==(1,880,384) and tokens.dtype==torch.float32 and torch.isfinite(tokens).all()
            feature=tokens[0].reshape(22,40,384).contiguous().cpu().numpy()
            file=folder/f'{i:05d}.npz';np.savez_compressed(file,feature=feature)
            row=dict(index=i,rgb_id=r['rgb_id'],rgb_sha256=r['sha256'],sha256=sha(file),
                shape=list(feature.shape),dtype=str(feature.dtype),feature_mean=float(feature.mean()),feature_std=float(feature.std()),
                seconds=elapsed,peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved())
            if not records:
                with torch.inference_mode():
                    reference=model.norm(output['x_prenorm'])[:,1+model.n_storage_tokens:]
                    error=float((reference-tokens).abs().max())
                assert error==0,'Class/storage token selection or normalization mismatch'
                assert all(value==['torch.float32'] for value in dtypes.values()),dtypes
                write(ROOT/'results/DINOV3_GPU_SMOKE.json',dict(status='PASS',window=w['window'],**row,
                    parameter_dtype='torch.float32',internal_output_dtypes=dtypes,autocast=False,strict_model_load=strict,
                    normalized_patch_token_max_error=error,prefix_tokens_excluded=5,GT_deserialized=False,reused_as_first_cache_frame=True))
                for hook in hooks:hook.remove()
                print('DINOV3_GPU_SMOKE_PASS',row,flush=True)
            rows.append(row);records.append(dict(window=w['window'],**row))
            write(folder/'PARTIAL_RECEIPT.json',dict(status='IN_PROGRESS',records=rows))
            write(ROOT/'results/CACHE_PROGRESS.json',dict(window=w['window'],index=i,completed=len(records),total=256))
            print('CACHED',w['environment'],i,'of64',round(elapsed,3),'s',flush=True)
            if phase=='smoke':
                write(ROOT/'CACHE_SMOKE_COMPLETE.json',dict(status='PASS',record=records[0],inference_frames=1,model_process_exits_before_native_admission=True))
                print('SINGLE_FRAME_CACHE_ADMISSION_COMPLETE',flush=True);return
            del image,output,tokens,feature
        write(folder/'COMPLETE.json',dict(status='COMPLETE',frames=64,records=rows,model_sha256=plan()['dinov3']['sha256'],
            source_commit=plan()['dinov3']['commit'],protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    del model;gc.collect();torch.cuda.empty_cache()
    write(ROOT/'CACHE_COMPLETE.json',dict(status='COMPLETE',frames=len(records),records=records,
        inference_seconds=sum(r['seconds'] for r in records),peak_allocated_bytes=max(r['peak_allocated_bytes'] for r in records),
        GT_deserialized=False,remote_connections=0,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('DINOV3_CACHE_COMPLETE',len(records),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--phase',required=True,choices=['smoke','full']);args=parser.parse_args()
    try:main(args.phase)
    except BaseException:
        write(ROOT/'CACHE_FAILURE.json',dict(status='FAILED',traceback=traceback.format_exc()))
        raise
