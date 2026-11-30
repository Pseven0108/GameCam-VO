"""One FP32 pass over 256 approved RGBs; each prediction sees one RGB only."""
import pathlib,sys,time,types,traceback
from dsine_utils import *
import numpy as np,cv2,torch,torch.nn.functional as F
DS=ROOT/'reference/DSINE'
sys.path.insert(0,str(DS))
import geffnet
from models.dsine.v02 import DSINE_v02
from utils.utils import get_padding

def smooth_mask(n):
    h,w=n.shape[:2];good=np.isfinite(n).all(-1)&(np.linalg.norm(n,axis=-1)>1e-6)
    out=good.copy();cos=np.cos(np.deg2rad(plan()['dsine']['smooth_max_degrees']))
    for dy in [-1,0,1]:
        for dx in [-1,0,1]:
            if dx==dy==0:continue
            rolled=np.roll(n,(dy,dx),(0,1));valid=np.roll(good,(dy,dx),(0,1))
            out &= valid&((n*rolled).sum(-1)>=cos)
    out[[0,-1],:]=False;out[:,[0,-1]]=False
    return out

def main():
    verify_lock(execution=True)
    assert not (ROOT/'results/NORMAL_CACHE_COMPLETE.json').exists()
    assert torch.cuda.mem_get_info()[0]>5.7*1024**3
    torch.cuda.set_per_process_memory_fraction(.8)
    torch.set_num_threads(4);torch.manual_seed(43);np.random.seed(43)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.allow_tf32=False;torch.backends.cuda.matmul.allow_tf32=False
    args=types.SimpleNamespace(NNET_encoder_B=5,NNET_decoder_NF=2048,NNET_decoder_BN=False,NNET_decoder_down=8,NNET_learned_upsampling=True,
        NNET_output_dim=3,NNET_feature_dim=64,NNET_hidden_dim=64,NRN_prop_ps=5,NRN_num_iter_train=5,NRN_num_iter_test=5,NRN_ray_relu=True)
    create=geffnet.create_model
    def empty_encoder(*a,**kw):
        kw['pretrained']=False
        return create(*a,**kw)
    geffnet.create_model=empty_encoder
    try:model=DSINE_v02(args)
    finally:geffnet.create_model=create
    ckpt=torch.load(ROOT/'assets/dsine_exp001_cvpr2024.pt',map_location='cpu',weights_only=True)
    state={k.removeprefix('module.'):v for k,v in ckpt['model'].items()}
    model.load_state_dict(state,strict=True);del ckpt,state
    model=model.cuda().float().eval()
    write(ROOT/'results/DSINE_MODEL.json',dict(status='STRICT_CHECKPOINT_LOADED',args=vars(args),
        source_sha=read(ROOT/'results/DSINE_SOURCE.json')['sha256'],empty_encoder_init_then_full_strict_load=True,
        training=False,autocast=False,TF32=False,torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0)))
    mean=torch.tensor([.485,.456,.406],device='cuda').view(1,3,1,1);std=torch.tensor([.229,.224,.225],device='cuda').view(1,3,1,1)
    torch.cuda.reset_peak_memory_stats();count=0;begun=time.perf_counter();summaries=[]
    with torch.inference_mode():
        for w in plan()['windows']:
            m=manifest(w['window']);folder=ROOT/'candidate/cache'/w['window'];folder.mkdir(exist_ok=False);records=[]
            fx,fy,cx,cy=m['K_640x360'];k=torch.tensor([[[fx,0,cx],[0,fy,cy],[0,0,1]]],dtype=torch.float32,device='cuda')
            for i,r in enumerate(m['frames']):
                file=path(w['data'])/'rgb'/r['filename'];assert sha(file)==r['sha256']
                bgr=cv2.resize(cv2.imread(str(file)),(640,360),interpolation=cv2.INTER_LINEAR)
                image=torch.from_numpy(bgr.copy()).float().permute(2,0,1)[[2,1,0]].unsqueeze(0).cuda()/255.
                l,rr,t,b=get_padding(360,640);padded=F.pad(image,(l,rr,t,b),mode='constant',value=0.)
                kk=k.clone();kk[:,0,2]+=l;kk[:,1,2]+=t;k_before=k.clone()
                torch.cuda.synchronize();start=time.perf_counter()
                pred=model((padded-mean)/std,intrins=kk,mode='test')[-1][:,:,t:t+360,l:l+640]
                torch.cuda.synchronize();seconds=time.perf_counter()-start
                assert torch.equal(k,k_before),'Original tracking K modified by DSINE'
                normal=pred[0].permute(1,2,0).cpu().numpy().copy();assert normal.shape==(360,640,3) and np.isfinite(normal).all()
                lengths=np.linalg.norm(normal,axis=-1);unit_error=float(np.max(np.abs(lengths-1.)));assert unit_error<1e-4
                yy,xx=np.mgrid[:360,:640];rays=np.stack([(xx-cx)/fx,(yy-cy)/fy,np.ones_like(xx)],-1)
                positive=float(((normal*rays).sum(-1)>0).mean());assert positive>.99,'Selected checkpoint normal sign inconsistent with official positive-RayReLU convention'
                smooth=smooth_mask(normal);dst=folder/f'{i:05d}.npz'
                np.savez_compressed(dst,normal=normal.astype(np.float32),smooth=smooth)
                rec=dict(index=i,rgb_id=r['rgb_id'],file=dst.name,sha256=sha(dst),inference_seconds=seconds,
                    unit_max_error=unit_error,ray_positive_fraction=positive,smooth_fraction=float(smooth.mean()),rgb_sha256=r['sha256'])
                records.append(rec);count+=1
                write(ROOT/'results/NORMAL_CACHE_PROGRESS.json',dict(completed=count,total=256,window=w['window'],index=i,peak_allocated_bytes=torch.cuda.max_memory_allocated()))
                if count==1:
                    write(ROOT/'results/DSINE_PREFLIGHT.json',dict(status='PASS',record=rec,padding=[l,rr,t,b],original_K_unchanged=True,
                        convention='right/down/front; current official RayReLU positive ray dot; no per-frame sign flipping',
                        peak_allocated_bytes=torch.cuda.max_memory_allocated(),batch=1,precision='FP32',GT_deserialized=False))
                    print('DSINE_SINGLE_FRAME_PREFLIGHT_PASS',seconds,torch.cuda.max_memory_allocated(),flush=True)
                if count%16==0:print('NORMAL_CACHE',count,'of256',w['environment'],i,flush=True)
            receipt=dict(status='COMPLETE',window=w['window'],records=records,frames=64,GT_deserialized=False,per_frame_independent=True)
            write(folder/'RECEIPT.json',receipt);summaries.append(dict(window=w['window'],frames=64,mean_smooth_fraction=float(np.mean([x['smooth_fraction'] for x in records]))))
    write(ROOT/'results/NORMAL_CACHE_COMPLETE.json',dict(status='COMPLETE',frames=count,seconds=time.perf_counter()-begun,
        inference_seconds=sum(r['inference_seconds'] for w in plan()['windows'] for r in read(ROOT/'candidate/cache'/w['window']/'RECEIPT.json')['records']),
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),windows=summaries,GT_deserialized=False,remote_connections=0))
    print('ALL_256_NORMALS_COMPLETE',flush=True)

if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'results/NORMAL_CACHE_FAILED.json',dict(status='FAILED',traceback=traceback.format_exc(),GT_deserialized=False));raise
