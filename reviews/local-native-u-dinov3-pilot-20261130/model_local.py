"""Exact official architecture and strict checkpoint, without hub code downloads."""
import ast
import sys
import torch
from dinov3_utils import ROOT,path,SOURCE_WIN,plan,sha
sys.path.insert(0,str(ROOT/'upstream/dinov3'))
from dinov3.hub.backbones import dinov3_vits16

def load_model():
    p=plan()['dinov3']
    assert sha(ROOT/p['checkpoint'])==p['sha256']
    model=dinov3_vits16(pretrained=False).float().eval()
    state=torch.load(ROOT/p['checkpoint'],map_location='cpu',weights_only=True)
    strict=model.load_state_dict(state,strict=True)
    assert not strict.missing_keys and not strict.unexpected_keys
    model.requires_grad_(False)
    assert model.n_storage_tokens==4 and model.embed_dim==384
    assert all(p.dtype==torch.float32 for p in model.parameters())
    assert all(torch.isfinite(t).all() for t in model.state_dict().values())
    return model,str(strict)

def preprocess(image,device):
    # Execute exact owning source function, avoiding unrelated DROID imports on Windows.
    source=path(SOURCE_WIN)/'src/utils/mono_priors/img_feature_extractors.py'
    node=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='process_image')
    ns=dict(torch=torch,F=torch.nn.functional,nn=torch.nn)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(source),'exec'),ns)
    from torchvision.transforms import Normalize
    return ns['process_image'](image,16,Normalize([.485,.456,.406],[.229,.224,.225]),device)
