"""Observe the real native setter without replacing any assignment or formula."""
from functools import wraps
import json
import pathlib
import numpy as np
import torch
import torch.nn.functional as F
from ba_observer import summary

def native_grid(feature):
    single=feature.ndim==3
    source=feature.permute(2,0,1)[None] if single else feature.permute(0,3,1,2)
    result=F.interpolate(source,size=(360,640),mode='bilinear')[:,:,3::8,3::8]
    return result[0] if single else result

def install(video,out,arm):
    out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True)
    original=video._DepthVideo__item_setter
    initial=video.affine_weights.detach().clone()
    records={}
    video._dinov3_feature_assignments=0
    @wraps(original)
    def observe(index,item):
        result=original(index,item)
        if len(item)<=9 or item[9] is None:return result
        feature=item[9]
        expected=native_grid(feature)
        actual=video.dino_feats_resize[index]
        assert torch.equal(actual,expected),'Native feature buffer bypass or reconstruction mismatch'
        assert torch.equal(video.dino_feats[index],feature.cpu()),'Native coarse feature mismatch'
        current_y=actual.movedim(-3,-1)@video.affine_weights[:-1]+video.affine_weights[-1]
        assert torch.equal(video.temp_y_cdot[index],current_y),'Native affine mismatch'
        assert torch.equal(video.uncertainties[index],torch.log(1.1+torch.exp(current_y))),'Native U mismatch'
        assert torch.isfinite(actual).all() and torch.isfinite(video.uncertainties[index]).all()
        init_y=actual.movedim(-3,-1)@initial[:-1]+initial[-1]
        init_u=torch.log(1.1+torch.exp(init_y))
        stamps=video.timestamp[index].reshape(-1).detach().cpu().tolist()
        u_batched=init_u[None] if init_u.ndim==2 else init_u
        for stamp,umap in zip(stamps,u_batched):
            stamp=int(stamp)
            value=umap.detach().cpu().numpy().copy()
            if stamp in records:
                assert np.array_equal(value,records[stamp]),'Feature identity drift at same timestamp'
            else:records[stamp]=value
        count=len(stamps);video._dinov3_feature_assignments+=count
        row=dict(arm=arm,stage=getattr(video,'_dinov3_stage',None),timestamps=stamps,
            coarse_shape=list(feature.shape),actual_native_shape=list(actual.shape),
            exact_native_feature_match=True,exact_native_U_match=True,
            initial_head_U=summary(init_u),current_head_U=summary(video.uncertainties[index]))
        with (out/'FEATURE_ASSIGNMENTS.jsonl').open('a') as handle:handle.write(json.dumps(row,allow_nan=False)+'\n')
        return result
    video._DepthVideo__item_setter=observe
    def finish():
        stamps=sorted(records)
        np.savez_compressed(out/'initial_head_U.npz',timestamps=np.array(stamps),U=np.stack([records[s] for s in stamps]))
    video._dinov3_finish_feature_observer=finish
