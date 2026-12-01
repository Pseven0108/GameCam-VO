"""Task-isolated entry adapter; production sources and CUDA binaries stay frozen."""
import argparse,atexit,hashlib,inspect,json,os,runpy,shutil,sys,time
from pathlib import Path

def sha_array(value):
 import numpy as np
 array=np.asarray(value)
 return {'shape':list(array.shape),'dtype':str(array.dtype),'sha256':hashlib.sha256(array.tobytes(order='C')).hexdigest()}

def storage_guard():
 import numpy as np
 from storage_io import save_video_npz
 original=np.savez
 def guarded(file,*args,**kwargs):
  if isinstance(file,(str,Path)) and Path(file).name=='video.npz':
   save_video_npz(file,*args,**kwargs)
   return
  return original(file,*args,**kwargs)
 np.savez=guarded

def offline_cache():
 import torch
 old=torch.hub.load_state_dict_from_url
 def load(url,*args,**kwargs):
  from urllib.parse import urlparse
  name=kwargs.get('file_name') or Path(urlparse(url).path).name
  folder=Path(kwargs.get('model_dir') or Path(torch.hub.get_dir())/'checkpoints')
  if not (folder/name).is_file():raise RuntimeError('Offline-only: missing '+str(folder/name))
  return old(url,*args,**kwargs)
 torch.hub.load_state_dict_from_url=load

def native_fit3d():
 import timm
 old=timm.create_model
 def create(*args,**kwargs):
  name=args[0] if args else kwargs.get('model_name')
  if name=='vit_small_patch14_reg4_dinov2.lvd142m' and kwargs.get('pretrained') is True:
   kwargs['pretrained']=False
   print('[OFFLINE-FIT3D] Full audited FiT3D state dict is loaded strictly after architecture creation.',flush=True)
  return old(*args,**kwargs)
 timm.create_model=create

def geometry_control():
 from src.utils.mono_priors import metric_depth_estimators as mde,img_feature_extractors as ife
 from src.factor_graph import FactorGraph
 from src.depth_video import DepthVideo
 mde.get_metric_depth_estimator=lambda cfg:None
 mde.predict_metric_depth=lambda *a,**k:None
 ife.get_feature_extractor=lambda cfg:None
 ife.predict_img_features=lambda *a,**k:None
 counters={'update':0,'update_lowmem':0,'ba':0}
 def disable(original,name):
  signature=inspect.signature(original)
  def wrapped(*args,**kwargs):
   bound=signature.bind(*args,**kwargs);bound.apply_defaults()
   bound.arguments['enable_update_uncer']=False;bound.arguments['enable_udba']=False
   counters[name]+=1
   if name=='ba' and bound.arguments['self'].metric_depth_reg:raise RuntimeError('Geometry control depth prior unexpectedly enabled')
   return original(*bound.args,**bound.kwargs)
  return wrapped
 for name in ('update','update_lowmem'):setattr(FactorGraph,name,disable(getattr(FactorGraph,name),name))
 DepthVideo.ba=disable(DepthVideo.ba,'ba')
 def receipt():
  Path(os.environ['GAMECAM_ARM_RECEIPT']).write_text(json.dumps({'arm':'D0_W0_U0','calls':counters,'uncertainty_plumbing_allocated':True,'uncertainty_updates':False,'uba_weighting':False,'metric3d_inference':False,'fit3d_inference':False}))
 atexit.register(receipt)
 print('[GEOMETRY] D=0 W=0 U=0 in local/global BA and Filler; shared tensor plumbing retained for native binding.',flush=True)

def main():
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=('native','geometry'),required=True);p.add_argument('--config',required=True);a=p.parse_args()
 upstream=Path(os.environ['GAMECAM_DROIDW_UPSTREAM']);os.chdir(upstream);sys.path.insert(0,str(upstream))
 storage_guard();offline_cache()
 from e1_observer import install
 install()
 if a.mode=='geometry':geometry_control()
 else:native_fit3d()
 sys.argv=[str(upstream/'run.py'),'--config',a.config]
 runpy.run_path(str(upstream/'run.py'),run_name='__main__')

if __name__=='__main__':main()
