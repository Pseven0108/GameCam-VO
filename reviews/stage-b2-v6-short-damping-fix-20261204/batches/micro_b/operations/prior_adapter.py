"""Task-isolated native Metric3D focal conversion and official DA3 inference."""
import copy
import hashlib
import json
import sys
import time
import types
from pathlib import Path
import numpy as np

DA3_HASH='bbea5b0b3ee389849cffa7ddae89de064a90abd2b055fc5aa99aac68db324776'


def effective_focal(hw,k):
    h,w=hw
    if h<=0 or w<=0 or not np.isfinite(k).all() or k[0]<=0:raise ValueError('Invalid input K or shape')
    return float(k[0])*min(616./h,1064./w)


def camera_matrix(k):
    return np.array([[k[0],0,k[2]],[0,k[1],k[3]],[0,0,1]],np.float32)


def restore_metric_depth(canonical,processed_k,hw):
    import cv2
    focal=float((processed_k[0,0,0]+processed_k[0,1,1])/2.)
    depth=cv2.resize(np.asarray(canonical,np.float32)*(focal/300.),(hw[1],hw[0]),interpolation=cv2.INTER_LINEAR)
    if not np.isfinite(depth).all() or (depth<=0).any():raise ValueError('DA3 returned invalid metric depth')
    ratio=float(np.mean((depth<1e-3)|(depth>300.)))
    return np.clip(depth,1e-3,300.),focal,ratio


def install(arm,context,log,assets):
    import torch
    from src import motion_filter as mf
    from src.utils.mono_priors import metric_depth_estimators as mde
    native_predict=mde._predict_metric3d_depth
    if arm=='M3D_FocalFix':
        def fixed(model,image,cfg,device):
            k=context['K'];fx=effective_focal(image.shape[-2:],k)
            patched=dict(cfg);patched['cam']=dict(cfg['cam'],fx=fx)
            result=native_predict(model,image,patched,device)
            log('DEPTH_PREDICTIONS.jsonl',dict(timestamp=context['timestamp'],arm=arm,shape=list(result.shape),fx_original=float(cfg['cam']['fx']),fx_eff=fx,conversion=fx/1000.,positive_finite_fraction=float((torch.isfinite(result)&(result>0)).float().mean()),zero_fraction=float((result==0).float().mean()),clamp_upper_fraction=float((result>=300).float().mean())))
            # Native Metric3D clamps bicubic undershoot to zero; DepthVideo
            # explicitly stores zero disparity there as an absent observation.
            if not torch.isfinite(result).all() or (result<0).any():raise RuntimeError('Invalid native focal-fixed depth')
            return result
        mde._predict_metric3d_depth=fixed
        return
    if arm not in ('DA3_Direct','DA3_ConflictGate'):raise ValueError(arm)

    def model_factory(cfg):
        source=Path(assets)/'da3_src';sys.path.insert(0,str(source))
        unused=types.ModuleType('depth_anything_3.utils.export')
        def forbidden(*a,**k):raise RuntimeError('Optional DA3 export disabled')
        unused.export=forbidden;sys.modules['depth_anything_3.utils.export']=unused
        from depth_anything_3.api import DepthAnything3
        from safetensors.torch import load_file
        weights=Path(assets)/'da3/model.safetensors'
        with weights.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
        assert h==DA3_HASH,'DA3 weight drift'
        model=DepthAnything3(**json.loads((weights.parent/'config.json').read_text()))
        status=model.load_state_dict(load_file(str(weights)),strict=True)
        model=model.to(cfg['device']).eval()
        log('MODEL_IDENTITY.jsonl',dict(model='DA3METRIC-LARGE',checkpoint_sha256=h,strict_load=str(status),source=str(source),precision='Official BF16 autocast',process_res=504))
        return model

    @torch.no_grad()
    def predict(model,idx,image,cfg,device,save_depth=True):
        k=context['K'];hw=tuple(image.shape[-2:]);t=time.perf_counter()
        raw=image[0].detach().float().cpu().permute(1,2,0).numpy()
        if raw.min()<0 or raw.max()>1:raise RuntimeError('Depth adapter received normalized RGB')
        rgb=np.rint(raw*255).astype(np.uint8)
        expected=context['rgb_sha256']
        assert hashlib.sha256(rgb.tobytes()).hexdigest()==expected,'Tracking input mutated before prior inference'
        kk=camera_matrix(k)
        with torch.inference_mode(),torch.autocast('cuda',enabled=False):
            _,_,kp=model.input_processor([rgb],intrinsics=kk[None],process_res=504,process_res_method='upper_bound_resize',num_workers=1,sequential=True)
            result=model.inference([rgb],intrinsics=kk[None],process_res=504,process_res_method='upper_bound_resize')
        depth,focal,clipped=restore_metric_depth(result.depth[0],kp,hw)
        tensor=torch.from_numpy(depth.copy()).to(device=device,dtype=torch.float32)
        log('DEPTH_PREDICTIONS.jsonl',dict(timestamp=int(idx),arm=arm,shape=list(tensor.shape),K_out=k.tolist(),processed_focal=focal,conversion=focal/300.,depth_quantiles=np.quantile(depth,[0,.01,.5,.99,1]).tolist(),clipped_fraction=clipped,seconds=time.perf_counter()-t,input_rgb_sha256=expected))
        return tensor
    # MotionFilter imported these symbols by name, so patch its bindings too.
    mde.get_metric_depth_estimator=model_factory;mf.get_metric_depth_estimator=model_factory
    mde.predict_metric_depth=predict;mf.predict_metric_depth=predict
