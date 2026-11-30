"""Thin adapters around official model inference. Never reads trajectory GT."""
import argparse, hashlib, json, os, sys, time, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent;TASK=ROOT/'candidate';OLD=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128'
os.environ.setdefault('HF_HOME',str(ROOT/'toolchain/cache/huggingface'))
os.environ.setdefault('TORCH_HOME',str(ROOT/'toolchain/cache/torch'))
os.environ.setdefault('TMP',str(ROOT/'toolchain/tmp'));os.environ.setdefault('TEMP',str(ROOT/'toolchain/tmp'))
sys.path.insert(0,str(ROOT/'toolchain/deps'))
sys.path.insert(0,str(OLD/'toolchain/python_deps'))
import numpy as np
import cv2

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--model',required=True);ap.add_argument('--window');ap.add_argument('--attempt',default='001');ap.add_argument('--smoke',action='store_true');a=ap.parse_args()
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text(encoding='utf-8'))
    if a.window:
        w=next(w for w in protocol['windows'] if w['window']==a.window)
        samples=[dict(sample_id=f"{w['window']}__{i:05d}",window=w['window'],index=i,rgb_id=f['rgb_id'],environment=w['environment'],rgb_path=str(Path(w['data'])/'rgb'/f['filename']),rgb_sha256=f['sha256'],K=w['manifest']['K_640x360']) for i,f in enumerate(w['manifest']['frames'])]
    else:samples=protocol['samples']
    if a.smoke:samples=samples[:1]
    label=a.window or ('smoke' if a.smoke else 'five_environment')
    out=TASK/'prior_cache'/a.model/f'{label}_{a.attempt}';out.mkdir(parents=True,exist_ok=False)
    receipt=dict(status='STARTED',model=a.model,window=a.window,selected=len(samples),frames=[],offline_GT_access=False,remote_connections=0)
    def put(): (out/'RECEIPT.json').write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding='utf-8')
    put()
    try:
        # Reuse an exactly matching sealed prediction; never rewrite old evidence.
        reuse={}
        if a.model=='unidepth':
            cache=OLD/'candidate/prior_cache/unidepth';r=json.loads((cache/'RECEIPT.json').read_text())
            if r['status']!='COMPLETE_64':raise RuntimeError('Historical prediction incomplete')
            for f in r['frames']:reuse[('train_004_01658-01721',f['index'])]=(cache/f"{f['index']:05d}.npz",f['sha256'])
        if a.window:
            cache=TASK/'prior_cache'/a.model/'five_environment_001'
            if (cache/'RECEIPT.json').exists():
                r=json.loads((cache/'RECEIPT.json').read_text())
                if r['status']!='COMPLETE':raise RuntimeError('Incomplete source screening cache')
                for f in r['frames']:
                    reuse[(f['window'],f['index'])]=(cache/f['file'],f['sha256'])
        import torch
        torch.set_num_threads(4);torch.manual_seed(43)
        free,total=torch.cuda.mem_get_info()
        if free<5.5*1024**3:raise RuntimeError('Local free VRAM below admission; other processes untouched')
        torch.cuda.manual_seed_all(43)
        receipt.update(torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),free_vram_start=free)
        model=None
        if any((s['window'],s['index']) not in reuse for s in samples):
            if a.model=='unidepth':
                source=OLD/'upstream/UniDepth';sys.path.insert(0,str(source))
                from unidepth.models import UniDepthV2
                from safetensors.torch import load_file
                asset=json.loads((OLD/'candidate/reports/ASSET_unidepth.json').read_text())
                weights=OLD/'candidate/model_cache/unidepth/model.safetensors'
                if sha(weights)!=asset['files'][-1]['sha256']:raise RuntimeError('Checkpoint drift')
                model=UniDepthV2(json.loads((weights.parent/'config.json').read_text()))
                result=model.load_state_dict(load_file(str(weights)),strict=True)
                print('STRICT_LOAD',result,flush=True);model=model.cuda().eval();model.resolution_level=0
                receipt.update(checkpoint_sha256=asset['files'][-1]['sha256'],resolution_level=0,precision='Official infer autocast behavior, input uint8 RGB',source=str(source))
                def predict(rgb,k):
                    camera=torch.tensor([[k[0],0,k[2]],[0,k[1],k[3]],[0,0,1]],dtype=torch.float32,device='cuda')
                    z=model.infer(torch.from_numpy(rgb.copy()).permute(2,0,1),camera)
                    return dict(depth=z['depth'][0,0].float().cpu().numpy(),predicted_error=z['confidence'][0,0].float().cpu().numpy())
            elif a.model=='da3':
                source=ROOT/'upstream/Depth-Anything-3';sys.path.insert(0,str(source/'src'))
                # The official API eagerly imports optional mesh/COLMAP exporters.
                # This inference-only process forbids exports; skip that unused import.
                import types
                unused=types.ModuleType('depth_anything_3.utils.export')
                def forbidden_export(*args,**kwargs):raise RuntimeError('Optional DA3 exporters not enabled')
                unused.export=forbidden_export;sys.modules['depth_anything_3.utils.export']=unused
                from depth_anything_3.api import DepthAnything3
                from safetensors.torch import load_file
                asset=json.loads((TASK/'reports/ASSET_da3.json').read_text());weights=ROOT/'model_cache/da3/model.safetensors'
                if sha(weights)!=asset['files'][-1]['sha256']:raise RuntimeError('DA3 checkpoint drift')
                config=json.loads((weights.parent/'config.json').read_text())
                model=DepthAnything3(**config);result=model.load_state_dict(load_file(str(weights)),strict=True)
                print('STRICT_LOAD',result,flush=True);model=model.cuda().eval()
                receipt.update(source=str(source),checkpoint_sha256=asset['files'][-1]['sha256'],process_res=504,precision='Official BF16 autocast',scale='Explicit official focal / 300 conversion using processed fx/fy; API does not apply it for standalone metric model',optional_exporters='disabled; inference unchanged')
                def predict(rgb,k):
                    camera=np.array([[k[0],0,k[2]],[0,k[1],k[3]],[0,0,1]],dtype=np.float32)
                    _,_,processed_K=model.input_processor([rgb],intrinsics=camera[None],process_res=504,process_res_method='upper_bound_resize',num_workers=1,sequential=True)
                    z=model.inference([rgb],intrinsics=camera[None],process_res=504,process_res_method='upper_bound_resize')
                    d=np.asarray(z.depth[0],dtype=np.float32)
                    focal=float((processed_K[0,0,0]+processed_K[0,1,1])/2)
                    return dict(depth=cv2.resize(d*(focal/300.),(640,360),interpolation=cv2.INTER_LINEAR),canonical_depth=cv2.resize(d,(640,360),interpolation=cv2.INTER_LINEAR))
            elif a.model=='depthpro2':
                source=ROOT/'upstream/Depth-Pro-2';sys.path.insert(0,str(source/'src'))
                sys.path.insert(0,str(ROOT/'toolchain/depthpro_deps'))
                from dataclasses import replace
                from depth_pro_2 import create_model_and_transforms,PRESETS
                asset=json.loads((TASK/'reports/ASSET_depthpro2.json').read_text());weights=ROOT/'model_cache/depthpro2'/asset['files'][0]['file']
                if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('DepthPro2 checkpoint drift')
                config=replace(PRESETS['depthpro2-s'],checkpoint_uri=str(weights),fov_checkpoint_uri=None)
                model,transform=create_model_and_transforms(config,device='cuda',precision=torch.bfloat16)
                receipt.update(source=str(source),checkpoint_sha256=asset['files'][0]['sha256'],precision='Official BF16 autocast, FP32 heads',focal_source='Fixed calibrated fx; no learned FOV model',model_variant='depthpro2-s',strict_load=True)
                def predict(rgb,k):
                    z=model.infer(transform(rgb),f_px=float(k[0]))
                    d=z['depth'].float().cpu().numpy()
                    return dict(depth=d,valid_mask=np.isfinite(d)&(d>0),inverse_depth=z['inverse_depth'].float().cpu().numpy())
            elif a.model=='metricanything':
                source=ROOT/'upstream/MetricAnything/models/student_depthmap'
                sys.path.insert(0,str(source));sys.path.insert(0,str(ROOT/'toolchain/depthpro_deps'))
                os.chdir(source) # official torch.hub.load('network', source='local')
                from depth_model import MetricAnythingDepthMap
                from infer import make_transform
                asset=json.loads((TASK/'reports/ASSET_metricanything.json').read_text());weights=ROOT/'model_cache/metricanything/student_depthmap.pt'
                if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('MetricAnything checkpoint drift')
                model=MetricAnythingDepthMap.from_pretrained(weights,model_kwargs=dict(device='cpu',strict=True,map_location='cpu')).to(device='cuda',dtype=torch.bfloat16).eval()
                transform=make_transform()
                receipt.update(source=str(source),checkpoint_sha256=sha(weights),precision='BF16 model and autocast; bounded local candidate, not FP32 equivalence',strict_load=True,focal_source='Fixed fx',source_inference='Official MetricAnythingDepthMap.infer and infer.make_transform')
                def predict(rgb,k):
                    x=transform(rgb).unsqueeze(0).cuda().to(torch.bfloat16)
                    with torch.autocast('cuda',dtype=torch.bfloat16):z=model.infer(x,f_px=float(k[0]))
                    return dict(depth=z['depth'].float().cpu().numpy())
            elif a.model=='moge2':
                source=ROOT/'upstream/MoGe';sys.path.insert(0,str(source));sys.path.insert(0,str(ROOT/'upstream/utils3d-moge'))
                from moge.model.v2 import MoGeModel
                asset=json.loads((TASK/'reports/ASSET_moge2.json').read_text());weights=ROOT/'model_cache/moge2/model.pt'
                if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('MoGe2 checkpoint drift')
                checkpoint=torch.load(weights,map_location='cpu',weights_only=True)
                model=MoGeModel(**checkpoint['model_config'])
                result=model.load_state_dict(checkpoint['model'],strict=True);print('STRICT_LOAD',result,flush=True)
                model=model.cuda().eval()
                receipt.update(source=str(source),checkpoint_sha256=sha(weights),model_class='moge.model.v2.MoGeModel',variant='moge-2-vits-normal',resolution_level=0,precision='Official FP16 autocast and FP32 geometry',strict_load=True,mask='Official masked pixels retain +inf; no invented fill')
                def predict(rgb,k):
                    x=torch.from_numpy(rgb.copy()).permute(2,0,1).cuda().float()/255
                    fov=float(np.degrees(2*np.arctan(rgb.shape[1]/(2*k[0]))))
                    z=model.infer(x,resolution_level=0,fov_x=fov,apply_mask=True)
                    d=z['depth'].float().cpu().numpy();m=z['mask'].cpu().numpy()
                    return dict(depth=d,valid_mask=m)
            elif a.model=='vda':
                source=OLD/'upstream/Video-Depth-Anything';sys.path.insert(0,str(source))
                from video_depth_anything.video_depth_stream import VideoDepthAnything
                asset=json.loads((OLD/'candidate/reports/ASSET_vda.json').read_text());weights=OLD/'candidate/model_cache/vda'/asset['files'][0]['file']
                if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('VDA checkpoint drift')
                model=VideoDepthAnything(encoder='vits',features=64,out_channels=[48,96,192,384])
                result=model.load_state_dict(torch.load(weights,map_location='cpu',weights_only=True),strict=True);print('STRICT_LOAD',result,flush=True)
                model=model.cuda().eval()
                receipt.update(source=str(source),checkpoint_sha256=sha(weights),variant='Metric VDA Small, independent single frame',strict_load=True,precision='Official FP16 autocast',temporal_context='Reset on each input; not a causal-video performance claim')
                def predict(rgb,k):
                    model.transform=None;model.frame_cache_list=[];model.frame_id_list=[];model.id=-1
                    return dict(depth=model.infer_video_depth_one(rgb,input_size=518,device='cuda',fp32=False).astype(np.float32))
            else:raise RuntimeError('Model adapter not yet admitted: '+a.model)
        for s in samples:
            dest=out/(s['sample_id']+'.npz');key=(s['window'],s['index'])
            if sha(s['rgb_path'])!=s['rgb_sha256']:raise RuntimeError('Original RGB drift')
            start=time.perf_counter()
            if key in reuse:
                p,expected=reuse[key]
                if sha(p)!=expected:raise RuntimeError('Reused prediction drift')
                with np.load(p,allow_pickle=False) as z:fields={k:z[k].copy() for k in z.files}
                kind='REUSED_SEALED';peak=None
            else:
                rgb=cv2.resize(cv2.cvtColor(cv2.imread(s['rgb_path']),cv2.COLOR_BGR2RGB),(640,360),interpolation=cv2.INTER_LINEAR)
                torch.cuda.reset_peak_memory_stats()
                with torch.inference_mode():fields=predict(rgb,s['K'])
                torch.cuda.synchronize();peak=torch.cuda.max_memory_allocated();kind='NEW_FORWARD'
            np.savez_compressed(dest,**fields)
            d=fields['depth'];valid=np.isfinite(d)&(d>0)
            if d.shape!=(360,640) or not valid.any() or np.isnan(d).any() or (d<=0).any():raise RuntimeError('Invalid depth; raw output preserved, no silent clipping')
            if not valid.all() and not (a.model in {'depthpro2','moge2'} and np.isposinf(d[~valid]).all()):raise RuntimeError('Unexpected nonfinite depth')
            if any(not np.isfinite(v).all() for k,v in fields.items() if k!='depth'):raise RuntimeError('Nonfinite auxiliary output')
            receipt['frames'].append(dict(**{k:s[k] for k in ['sample_id','window','environment','index','rgb_id','rgb_sha256']},file=dest.name,sha256=sha(dest),seconds=time.perf_counter()-start,peak_allocated_bytes=peak,mode=kind,valid_fraction=float(valid.mean()),positive_infinity_pixels=int(np.isposinf(d).sum()),depth_percentiles=np.percentile(d[valid],[0,1,50,99,100]).tolist()))
            put();print('DEPTH',a.model,len(receipt['frames']),'/',len(samples),s['sample_id'],kind,flush=True)
        receipt['status']='COMPLETE';put()
    except BaseException as e:
        receipt.update(status='FAILED',error=repr(e),traceback=traceback.format_exc());put();raise

if __name__=='__main__':main()
