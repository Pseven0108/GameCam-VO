"""CPU preprocessing equal to frozen BaseDataset.get_color/get_intrinsic."""
import csv,hashlib,json
from pathlib import Path
import cv2,numpy as np,yaml
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'REALWORLD_7SEQ_SERVER_20261201'
UP=HERE.parent.parent/'baselines/droid_w/upstream'
NATIVE={'downtown1':'native_downtown1_b560_server_a03','downtown3':'native_downtown3_b560_server_a01','bonn_crowd':'native_bonn_crowd_b560_server_a01','walking_xyz':'native_walking_xyz_b560_server_a01'}
OFFICIAL={'downtown1':'Dynamic/DROIDW/downtown1.yaml','downtown3':'Dynamic/DROIDW/downtown3.yaml','bonn_crowd':'Dynamic/Bonn/bonn_crowd.yaml','walking_xyz':'Dynamic/TUM_RGBD/freiburg3_walking_xyz.yaml'}
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
 return h.hexdigest()
def config(p):
 d=yaml.safe_load(Path(p).read_text());base=config(UP/d['inherit_from']) if d.get('inherit_from') else {}
 def merge(a,b):
  for k,v in b.items():
   if isinstance(v,dict):a.setdefault(k,{});merge(a[k],v)
   else:a[k]=v
 merge(base,d);return base
def cam(seq):return config(UP/'configs'/OFFICIAL[seq])['cam']
def K_out(seq):
 c=cam(seq);k=np.asarray([c[n] for n in ('fx','fy','cx','cy')],np.float32)
 h,w=c['H_out']+2*c['H_edge'],c['W_out']+2*c['W_edge']
 k[0]*=w/c['W'];k[1]*=h/c['H'];k[2]*=w/c['W'];k[3]*=h/c['H'];k[2]-=c['W_edge'];k[3]-=c['H_edge'];return k
def image_paths(seq):
 rows=json.loads((OLD/'LOCAL_DATA_TRANSFER_MANIFEST.json').read_text())[seq]
 index={r['relative_path']:Path(r['local_path']) for r in rows}
 if seq.startswith('downtown'):return [index[k] for k in sorted(index) if k.startswith('images_anonymized/') and k.endswith('.jpg')]
 # Frozen image associations from the prior successful run, no GT pose data.
 with (OLD/'evaluation'/NATIVE[seq]/'RGB_GT_ASSOCIATION.csv').open(encoding='utf-8-sig',newline='') as f:chosen=list(csv.DictReader(f))
 return [index[r['rgb_file']] for r in chosen]
def processed(seq,t):
 path=image_paths(seq)[int(t)];image=cv2.imread(str(path));c=cam(seq)
 if image is None or image.shape[:2]!=(c['H'],c['W']):raise ValueError('Raw image identity/dimensions')
 if c.get('distortion') is not None:
  k=np.array([[c['fx'],0,c['cx']],[0,c['fy'],c['cy']],[0,0,1.]],np.float64)
  image=cv2.undistort(image,k,np.asarray(c['distortion']))
 image=cv2.resize(image,(c['W_out']+2*c['W_edge'],c['H_out']+2*c['H_edge']))
 y,x=c['H_edge'],c['W_edge'];image=image[y:y+c['H_out'],x:x+c['W_out'],::-1].copy()
 return image
def native_video(seq):return OLD/'received'/NATIVE[seq]/'outputs'/({'bonn_crowd':'rgbd_bonn_crowd','walking_xyz':'rgbd_dataset_freiburg3_walking_xyz'}.get(seq,seq))/'video.npz'
def main():
 rows=[]
 for seq in NATIVE:
  path=native_video(seq)
  with np.load(path,allow_pickle=False) as z:
   ts=z['timestamps'].astype(int);ims=z['images'];ks=z['intrinsics']
   max_error=0.;mismatch=0
   for i,t in enumerate(ts):
    actual=processed(seq,t).transpose(2,0,1).astype(np.float32)/255.
    if not np.array_equal(actual,ims[i]):mismatch+=1;max_error=max(max_error,float(np.max(np.abs(actual-ims[i]))))
   k_error=float(np.max(np.abs(ks-K_out(seq)[None]/8)))
   row=dict(sequence=seq,images_checked=len(ts),pixel_mismatches=mismatch,max_pixel_error=max_error,K_out=K_out(seq).tolist(),max_K_low_error=k_error,processed_hw=list(ims.shape[-2:]),input_count=len(image_paths(seq)),video_sha256=sha(path),GT_used=False)
   rows.append(row)
   if mismatch or k_error>1e-6:raise RuntimeError('Input adapter mismatch '+str(row))
 result=dict(status='PIXEL_AND_K_EQUIVALENCE_PASS',sequences=rows)
 (HERE/'INPUT_ADAPTER_VERIFICATION.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
