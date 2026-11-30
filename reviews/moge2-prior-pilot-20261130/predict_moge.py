"""Thin official MoGe-v2 adapter; save raw outputs and matched-support inputs."""
import argparse
import os
import pathlib
import shutil
import sys
import time
import traceback
import numpy as np
from common import ROOT,plan,window_info,read,write,sha
from prior_contract import horizontal_fov,pixel_intrinsics,common_inputs


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['smoke','cache'],required=True);parser.add_argument('--window');args=parser.parse_args()
    p=plan();w=window_info(args.window or p['windows'][0]['window'])
    folder=ROOT/'cache'/w['window'];folder.mkdir(parents=True,exist_ok=True)
    target=folder/('SMOKE_RECEIPT.json' if args.mode=='smoke' else 'RAW_RECEIPT.json')
    if target.exists():raise RuntimeError('Preserve existing inference attempt')
    for key in ['TORCH_HOME','HF_HOME','XDG_CACHE_HOME']:os.environ[key]=str(ROOT/'toolchain/cache'/key.lower())
    os.environ['TMP']=os.environ['TEMP']=str(ROOT/'toolchain/tmp')
    import cv2
    import torch
    torch.set_num_threads(4)
    free,total=torch.cuda.mem_get_info()
    if free<2*1024**3 or shutil.disk_usage(ROOT).free<10*1024**3:raise RuntimeError('Inference resource gate')
    for label in ['moge','utils3d']:sys.path.insert(0,p['sources'][label])
    from moge.model.v2 import MoGeModel
    manifest=read(pathlib.Path(w['data'])/'INPUT_MANIFEST.json');k=manifest['K_640x360'];fov=horizontal_fov(k)
    weights=pathlib.Path(p['moge_weights'])
    if sha(weights)!=p['moge_asset']['files'][0]['sha256']:raise RuntimeError('Checkpoint drift')
    receipt=dict(status='STARTED',window=w['window'],environment=w['environment'],mode=args.mode,frames=[],GT_read=False,
      model='moge.model.v2.MoGeModel',checkpoint_sha256=sha(weights),source_revision=p['moge_source_revision'],
      resolution_level=0,fov_x_degrees=fov,native_K=k,precision='official FP16 autocast and FP32 geometry',
      raw_mask='Official threshold>.5 and camera Z>0;not dynamic mask or confidence',free_vram_before=free,torch=torch.__version__,cuda=torch.version.cuda)
    derived={arm:dict(status='STARTED',window=w['window'],arm=arm,frames=[],GT_read=False) for arm in ['BASE_COMMON','MOGE_COMMON']}
    def save():
        write(target,receipt)
        if args.mode=='cache':
            for arm,value in derived.items():write(folder/arm/'RECEIPT.json',value)
    save()
    try:
        checkpoint=torch.load(weights,map_location='cpu',weights_only=True)
        model=MoGeModel(**checkpoint['model_config'])
        loaded=model.load_state_dict(checkpoint['model'],strict=True);del checkpoint
        print('STRICT_LOAD',loaded,flush=True);model=model.cuda().eval()
        smoke=read(folder/'SMOKE_RECEIPT.json')['frames'][0] if args.mode=='cache' and (folder/'SMOKE_RECEIPT.json').exists() else None
        for i in range(1 if args.mode=='smoke' else 64):
            frame=manifest['frames'][i];rgb_path=pathlib.Path(w['data'])/'rgb'/frame['filename']
            if sha(rgb_path)!=frame['sha256']:raise RuntimeError('RGB identity drift')
            rawfile=folder/'MOGE_RAW'/f'{i:05d}.npz';rawfile.parent.mkdir(exist_ok=True)
            started=time.perf_counter();forward_seconds=None;peak=None
            if smoke is not None and i==0:
                if sha(rawfile)!=smoke['sha256'] or smoke['rgb_sha256']!=frame['sha256']:raise RuntimeError('Smoke prediction drift')
                with np.load(rawfile,allow_pickle=False) as data:fields={key:data[key].copy() for key in data.files}
                kind='SMOKE_REUSED'
            else:
                if rawfile.exists():raise RuntimeError('Preserve existing raw prediction')
                rgb=cv2.resize(cv2.cvtColor(cv2.imread(str(rgb_path)),cv2.COLOR_BGR2RGB),(640,360),interpolation=cv2.INTER_LINEAR)
                x=torch.from_numpy(rgb.copy()).permute(2,0,1).cuda().float()/255
                torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();t0=time.perf_counter()
                with torch.inference_mode():output=model.infer(x,resolution_level=0,fov_x=fov,apply_mask=False,use_fp16=True)
                torch.cuda.synchronize();forward_seconds=time.perf_counter()-t0;peak=torch.cuda.max_memory_allocated()
                raw=output['depth'].float().cpu().numpy();mask=output['mask'].cpu().numpy()
                fields=dict(raw_depth=raw,valid_mask=mask,depth=np.where(mask,raw,np.inf).astype(np.float32),intrinsics=output['intrinsics'].float().cpu().numpy())
                np.savez_compressed(rawfile,**fields);del output,x
                kind='NEW_FORWARD'
            raw,mask=fields['raw_depth'],fields['valid_mask']
            if raw.shape!=(360,640) or mask.dtype!=np.bool_ or not mask.any():raise RuntimeError('MoGe shape/mask error')
            if not (np.isfinite(raw[mask])&(raw[mask]>0)).all():raise RuntimeError('Invalid valid MoGe geometry')
            if not np.isposinf(fields['depth'][~mask]).all():raise RuntimeError('Official mask sentinel error')
            native_k=pixel_intrinsics(fields['intrinsics'])
            if np.max(np.abs(native_k-k))>5e-4:raise RuntimeError('FoV/pixel-centre convention mismatch')
            with np.load(pathlib.Path(w['common_cache'])/'depth'/f'{i:05d}.npz',allow_pickle=False) as data:native=data['native_depth'].copy()
            base,moge,support=common_inputs(native,raw,mask)
            row=dict(index=i,rgb_id=frame['rgb_id'],rgb_sha256=frame['sha256'],path=str(rawfile),sha256=sha(rawfile),
              maximum_input_index=i,mode=kind,seconds=time.perf_counter()-started,forward_seconds=forward_seconds,
              peak_allocated_bytes=peak,official_valid_fraction=float(mask.mean()),common_valid_fraction=float(support.mean()),
              common_lowres_valid_fraction=float(support[3::8,3::8].mean()),max_intrinsic_error_pixels=float(np.max(np.abs(native_k-k))),
              raw_valid_depth_percentiles=np.percentile(raw[mask],[0,1,50,99,100]).tolist())
            receipt['frames'].append(row)
            if args.mode=='cache':
                for arm,values in [('BASE_COMMON',base),('MOGE_COMMON',moge)]:
                    path=folder/arm/f'{i:05d}.npz';path.parent.mkdir(exist_ok=True)
                    if path.exists():raise RuntimeError('Preserve existing derived prediction')
                    np.savez_compressed(path,depth=values,support=support)
                    derived[arm]['frames'].append(dict(index=i,rgb_id=frame['rgb_id'],rgb_sha256=frame['sha256'],
                      path=str(path),sha256=sha(path),maximum_input_index=i,source_raw_sha256=row['sha256'],
                      common_valid_fraction=float(support.mean())))
            save()
            if i%8==0 or i==63:print('PRIOR',w['environment'],i+1,'/',1 if args.mode=='smoke' else 64,kind,flush=True)
        receipt['status']='COMPLETE_SMOKE' if args.mode=='smoke' else 'COMPLETE_64'
        receipt['strict_load']=True
        for value in derived.values():value['status']='COMPLETE_64'
        save();print('INFERENCE_COMPLETE',w['environment'],args.mode,flush=True)
    except BaseException as exc:
        receipt.update(status='FAILED',error=repr(exc),traceback=traceback.format_exc());save();raise


if __name__=='__main__':main()
