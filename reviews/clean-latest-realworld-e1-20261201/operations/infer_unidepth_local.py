"""Independent frozen UniDepthV2 inference; never supplies a BA input."""
import argparse,hashlib,json,os,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
SWEEP=HERE.parents[2]/'GameCam-VO-MODULE-SWEEP-20261128'
sys.path.insert(0,str(SWEEP/'toolchain/python_deps'))
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HOME=str(SWEEP/'toolchain/cache/huggingface'),WANDB_MODE='disabled')
import numpy as np
import torch
from safetensors.torch import load_file
from input_adapter import cam,K_out,processed,native_video,NATIVE,sha

def required():
 req={seq:set() for seq in NATIVE}
 for seq in req:
  with np.load(native_video(seq),allow_pickle=False) as z:req[seq].update(z['timestamps'].astype(int).tolist())
 for seq in req:
  attempt=HERE/'received'/f'e1_{seq}_b560_s43_a01';obs=attempt/'observer'
  if not (attempt/'LOCAL_RECEIPT.json').exists():continue
  for path in (obs/'states').glob('*.npz'):
   with np.load(path,allow_pickle=False) as z:req[seq].update(z['timestamps'].astype(int).tolist())
  for path in (obs/'frontend_state.npz',attempt/'outputs'/({'bonn_crowd':'rgbd_bonn_crowd','walking_xyz':'rgbd_dataset_freiburg3_walking_xyz'}.get(seq,seq))/'video.npz'):
   with np.load(path,allow_pickle=False) as z:req[seq].update(z['timestamps'].astype(int).tolist())
 return req
def main():
 p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');p.add_argument('--watch',action='store_true');a=p.parse_args()
 if not (HERE/'INPUT_ADAPTER_VERIFICATION.json').exists():raise RuntimeError('Missing exact pixel/K admission')
 free,total=torch.cuda.mem_get_info()
 if free<5.*1024**3:raise RuntimeError('Local UniDepth requires >=5GiB free; other apps untouched')
 torch.set_num_threads(4);torch.manual_seed(43);torch.cuda.manual_seed_all(43)
 sys.path.insert(0,str(SWEEP/'upstream/UniDepth'))
 from unidepth.models import UniDepthV2
 asset=json.loads((SWEEP/'candidate/reports/ASSET_unidepth.json').read_text());weights=SWEEP/'candidate/model_cache/unidepth/model.safetensors'
 if sha(weights)!=asset['files'][-1]['sha256']:raise RuntimeError('UniDepth weight changed')
 model=UniDepthV2(json.loads((weights.parent/'config.json').read_text()));model.load_state_dict(load_file(str(weights)),strict=True)
 model=model.cuda().eval();model.resolution_level=0
 out=HERE/'unidepth';out.mkdir(exist_ok=True)
 receipt=out/f'INFERENCE_SESSION_{time.time_ns()}.json'
 records=[];header=dict(model_revision=asset['revision'],weight_sha256=asset['files'][-1]['sha256'],device=torch.cuda.get_device_name(0),torch=torch.__version__,cuda=torch.version.cuda,resolution_level=0,precision='native FP32, no additional autocast',K_source='Exact frozen BaseDataset K_out verified against DepthVideo intrinsics * 8',GT_used=False,BA_feedback=False,records=records)
 while True:
  req=required();missing=[(seq,t) for seq in NATIVE for t in sorted(req[seq]) if not (out/seq/f'{t:05d}.npz').exists()]
  if a.smoke:missing=missing[:1]
  for seq,t in missing:
   rgb=processed(seq,t);k=K_out(seq)
   matrix=torch.tensor([[k[0],0,k[2]],[0,k[1],k[3]],[0,0,1.]],dtype=torch.float32,device='cuda')
   tensor=torch.from_numpy(rgb.copy()).permute(2,0,1)
   torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
   with torch.inference_mode():result=model.infer(tensor,matrix.clone())
   torch.cuda.synchronize();depth=result['depth'][0,0].float().cpu().numpy();err=result['confidence'][0,0].float().cpu().numpy()
   c=cam(seq)
   if depth.shape!=(c['H_out'],c['W_out']) or not np.isfinite(depth).all() or np.any(depth<=0):raise RuntimeError('Invalid native UniDepth output')
   dest=out/seq/f'{t:05d}.npz';dest.parent.mkdir(exist_ok=True)
   if dest.exists():raise RuntimeError('Unexpected concurrent prior writer')
   np.savez_compressed(dest,depth=depth,predicted_error=err,K_out=k,input_rgb_sha256=hashlib.sha256(rgb.tobytes()).hexdigest())
   row=dict(sequence=seq,timestamp=t,seconds=time.perf_counter()-start,peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),sha256=sha(dest),bytes=dest.stat().st_size)
   records.append(row);receipt.write_text(json.dumps(header,indent=2));print(json.dumps(row),flush=True)
   del result,tensor,matrix
  if a.smoke:break
  if not a.watch:break
  if (HERE/'E1_SERIAL_BLOCKER.json').exists():raise RuntimeError('E1 run blocked; stop further inference')
  if (HERE/'E1_SERIAL_COMPLETE.json').exists() and not missing:break
  time.sleep(20)
 header['status']='SMOKE_PASSED' if a.smoke else 'COMPLETE_FOR_AVAILABLE_INPUTS';receipt.write_text(json.dumps(header,indent=2));print(header['status'],flush=True)
if __name__=='__main__':main()
