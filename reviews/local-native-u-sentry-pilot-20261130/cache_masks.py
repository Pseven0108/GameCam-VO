"""Official SENTRY-S2 Tiny causal streaming; no GT, native DROID or future reads."""
import os
os.environ['OMP_NUM_THREADS']='4';os.environ['PYTHONDONTWRITEBYTECODE']='1'
import sys,time,pathlib,json,traceback,gc,collections,dataclasses
from sentry_utils import *
import numpy as np,cv2,torch
from PIL import Image
from mask_rules import select,grid_mask,trust,iou
UP=ROOT/'upstream/SENTRY';sys.path[:0]=[str(UP/'src'),str(UP/'baseline/sam2')]
from sentry_tracking.backends import build_tracker
from sentry_tracking.config import SENTRYConfig
from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator
def safe(x):
    if dataclasses.is_dataclass(x):return safe(dataclasses.asdict(x))
    if isinstance(x,dict):return {str(k):safe(v) for k,v in x.items() if k not in ['selected_candidate','mask']}
    if isinstance(x,(list,tuple)):return [safe(a) for a in x]
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    return x
def main():
    p=plan();verify_lock();torch.set_num_threads(4)
    assert torch.cuda.mem_get_info()[0]>5.7*1024**3,'Free VRAM admission'
    torch.cuda.set_per_process_memory_fraction(.8);torch.manual_seed(43)
    f=ROOT/'results/INFERENCE_CODE_LOCK.json';assert not f.exists()
    write(f,dict(protocol_sha256=sha(ROOT/'PROTOCOL.json'),files=[dict(path=x,sha256=sha(ROOT/x)) for x in ['cache_masks.py','mask_rules.py','sentry_utils.py']]))
    c=SENTRYConfig.from_yaml(UP/p['sam']['sentry_config'])
    tracker=build_tracker(method='sentry',backend='sam2',config=c,tracker_name='sam21-T',checkpoint=str(ROOT/p['sam']['checkpoint']),device='cuda:0')
    runtime=tracker.backend.runtime
    captured={};original_track=tracker.backend.track
    def capture(frame):
        result=original_track(frame);captured['last']=result;return result
    tracker.backend.track=capture
    def image(w,t):
        m=manifest(w['window']);r=m['frames'][t];f=path(w['data'])/'rgb'/r['filename']
        assert sha(f)==r['sha256']
        b=cv2.imread(str(f));assert b is not None
        rgb=cv2.cvtColor(cv2.resize(b,(640,360),interpolation=cv2.INTER_LINEAR),cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)
    summary=[];smoke_done=False;first_started=time.perf_counter();torch.cuda.reset_peak_memory_stats()
    for w in p['windows']:
        folder=ROOT/'predictions'/w['window'];folder.mkdir(exist_ok=False)
        current=image(w,0)
        amg=SAM2AutomaticMaskGenerator(runtime.predictor,**p['sam']['amg'])
        with torch.inference_mode():proposals=amg.generate(np.asarray(current))
        chosen=select(proposals,p['sam']);del amg,proposals;gc.collect();torch.cuda.empty_cache()
        write(folder/'INITIAL_SELECTION.json',[dict(object_id=i,proposal_index=x['proposal_index'],score=x['selection_score'],area=int(x['area']),bbox=x['bbox']) for i,x in enumerate(chosen)])
        allmask=[];alltrust=[];allvalid=[];records=[]
        for oid,init in enumerate(chosen):
            grids=[];accepted=[];valid=[];masks=[];started=time.perf_counter()
            log=folder/f'object{oid}_diagnostics.jsonl'
            for t in range(64):
                frame=image(w,t)
                with torch.inference_mode():
                    r=tracker.initialize(frame,init['bbox'],mask=init['segmentation']) if t==0 else tracker.track(frame)
                m=r.mask if r.mask is not None else np.zeros((360,640),np.uint8)
                g=grid_mask(m,p['history']);v=int(g.sum())>=p['history']['min_ba_cells']
                q,reason=False,'initial_frame'
                if t:
                    d=r.diagnostics;sel=r.selected_candidate;primary=captured['last'].primary
                    quality=sel.predicted_iou if sel is not None else primary.predicted_iou
                    objscore=sel.object_score if sel is not None else primary.object_score
                    q,reason=trust(d,quality,objscore,sel.kind if sel else None,t,c)
                    verification=d['verification']
                    for err in [verification.get('error'),verification.get('kalman',{}).get('error')]+[x.get('error') for x in verification.get('candidates',[])]:
                        if err and err not in ['insufficient_history_for_selection','no_history']:raise RuntimeError('Official verifier error: '+err)
                q=bool(q and v);grids.append(g);accepted.append(q);valid.append(v);masks.append(np.packbits(np.asarray(m)>0,axis=1))
                with log.open('a',encoding='utf-8') as f:f.write(json.dumps(dict(index=t,max_RGB_index_read=t,object_id=oid,valid=v,trusted=q,reason=reason,source=r.source,diagnostics=safe(r.diagnostics)),allow_nan=False)+'\n')
                print('MASK',w['environment'],'object',oid,'frame',t,'trusted',q,'cells',int(g.sum()),flush=True)
                if not smoke_done and t==9:
                    torch.cuda.synchronize();smoke_done=True
                    write(ROOT/'results/GPU_ADMISSION.json',dict(status='PASS',model='SAM2.1 Tiny',precision='FP32',autocast=False,
                        smoke_frames=10,strict_weights=True,seconds=time.perf_counter()-first_started,peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                        torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),native_tracking_runs=0))
            allmask.append(np.stack(grids));alltrust.append(accepted);allvalid.append(valid)
            f=folder/f'object{oid}_masks.npz';np.savez_compressed(f,packed_masks=np.stack(masks),hw=[360,640])
            records.append(dict(object_id=oid,frames=64,seconds=time.perf_counter()-started,path=f.name,sha256=sha(f)))
            del masks;gc.collect();torch.cuda.empty_cache()
        n=len(chosen)
        grids=np.stack(allmask,axis=1) if n else np.zeros((64,0,45,80),bool)
        trusted=np.asarray(alltrust,bool).T if n else np.zeros((64,0),bool)
        valid=np.asarray(allvalid,bool).T if n else np.zeros((64,0),bool)
        conflicts=np.zeros((64,n),bool)
        for t in range(64):
            for i in range(n):
                for j in range(i+1,n):
                    if iou(grids[t,i],grids[t,j])>p['history']['overlap_conflict_iou']:conflicts[t,[i,j]]=True
        trusted&=~conflicts
        # Overlapping cells are excluded from all histories, never assigned by arbitrary object order.
        overlaps=grids.sum(axis=1)>1;grids&=~overlaps[:,None]
        valid &= grids.sum(axis=(2,3))>=p['history']['min_ba_cells'];trusted&=valid
        f=folder/'evidence.npz';np.savez_compressed(f,grids=grids,trusted=trusted,valid=valid,conflicts=conflicts,max_rgb_index=np.arange(64))
        area=float((grids&trusted[:,:,None,None]).any(axis=1).mean())
        frac=float(trusted.mean()) if n else 0.
        row=dict(window=w['window'],environment=w['environment'],objects=n,trusted_object_frame_fraction=frac,mean_trusted_grid_area=area,
            eligible=frac>=p['coverage_gate']['min_trusted_mask_frame_fraction'] and area>=p['coverage_gate']['min_trusted_ba_area_fraction'],
            evidence_sha256=sha(f),records=records)
        write(folder/'COMPLETE.json',dict(status='COMPLETE',**row));summary.append(row)
    verify_lock()
    passes=sum(x['eligible'] for x in summary)>=p['coverage_gate']['minimum_windows']
    write(ROOT/'results/MASK_COVERAGE_GATE.json',dict(status='PASS' if passes else 'STOP_INSUFFICIENT_COVERAGE',windows=summary,
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),seconds=time.perf_counter()-first_started,GT_deserialized=False,remote_connections=0))
    write(ROOT/'CACHE_COMPLETE.json',dict(status='COMPLETE',coverage_pass=passes,windows=summary))
    print('MASK_CACHE_COMPLETE',passes,flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        write(ROOT/'CACHE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',traceback=traceback.format_exc(),remote_connections=0));raise
