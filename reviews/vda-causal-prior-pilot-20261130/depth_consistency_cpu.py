"""Fixed BASE frontend geometry diagnostic,not depth GT or online gating.

q=log(model_depth / BASE_map_depth); compare q along the same BASE reference
correspondences. A constant source scale cancels; no scale correction feeds
back to SLAM. Incorrect BASE geometry can still bias this diagnostic.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from common import ROOT,plan,read,write,load,localpath,save_table


def main():
    if not (ROOT/'SCHEDULE_COMPLETE.json').exists():raise RuntimeError('Tracking incomplete')
    if (ROOT/'results/DEPTH_CONSISTENCY_COMPLETE.json').exists():raise RuntimeError('Diagnostic already sealed')
    p=plan();geometry=load('reused_fixed_geometry',localpath(p['sources']['pose_math']))
    settings=read(ROOT.parent/'GameCam-VO-FIXED-SHAPE-SCALE-20261129/PROTOCOL.json')['geometry_support']
    registry=read(ROOT/'CACHE_REGISTRY.json');rows=[];summaries=[]
    for window in p['windows']:
        run=ROOT/'outputs'/(window['window']+'__BASE_seed43_001')
        with np.load(run/'frontend_state.npz',allow_pickle=False) as data:
            times=data['timestamps'].astype(int);poses=data['poses_w2c'];disps=data['disps'].astype(float)
        manifest=read(localpath(window['data'])/'INPUT_MANIFEST.json');K=np.asarray(manifest['K_640x360'])/8
        support,_=geometry.geometric_support(disps,poses,K,settings)
        rotation,centre=geometry.camera_centres(poses)
        valid=np.isfinite(disps)&(disps>1e-5);depth_map=np.divide(1.,disps,out=np.zeros_like(disps),where=valid)
        priors={}
        for arm in p['arms']:
            values=[]
            files={r['index']:r for r in registry[window['window']][arm]['frames']} if arm!='BASE' else None
            for stamp in times:
                file=localpath(files[int(stamp)]['path']) if files else localpath(window['common_cache'])/'depth'/f'{stamp:05d}.npz'
                with np.load(file,allow_pickle=False) as data:values.append(data['depth' if files else 'native_depth'][3::8,3::8])
            priors[arm]=np.asarray(values,dtype=float)
        h,w=disps.shape[-2:];yy,xx=np.mgrid[:h,:w];fx,fy,cx,cy=K
        rays=np.stack(((xx-cx)/fx,(yy-cy)/fy,np.ones_like(xx)),axis=-1)
        collected={arm:[] for arm in p['arms']};fixed_pixels=0;possible_pixels=0
        for i in range(len(times)-1):
            j=i+1
            world=(rays*depth_map[i,...,None])@rotation[i].T+centre[i]
            target=(world-centre[j])@rotation[j];z=target[...,2]
            with np.errstate(divide='ignore',invalid='ignore'):
                px=fx*target[...,0]/z+cx;py=fy*target[...,1]/z+cy
            inside=np.isfinite(px+py+z)&(z>0)&(px>=0)&(px<=w-1)&(py>=0)&(py<=h-1)
            coords=[np.where(inside,py,0),np.where(inside,px,0)]
            target_valid=map_coordinates(valid[j].astype(float),coords,order=1,mode='constant',cval=0,prefilter=False)>1-1e-8
            sampled_map=map_coordinates(depth_map[j],coords,order=1,mode='constant',cval=0,prefilter=False)
            target_support=map_coordinates(support[j].astype(float),coords,order=1,mode='constant',cval=0,prefilter=False)>1-1e-8
            mask=support[i]&inside&target_valid&target_support
            mask &= np.abs(sampled_map-z)/np.maximum(np.maximum(sampled_map,z),1e-12)<=.05
            sampled={}
            for arm,depths in priors.items():
                admissible=np.isfinite(depths[j])&(depths[j]>0)
                target_admitted=map_coordinates(admissible.astype(float),coords,order=1,mode='constant',cval=0,prefilter=False)>1-1e-8
                sampled[arm]=map_coordinates(depths[j],coords,order=1,mode='constant',cval=0,prefilter=False)
                mask &= np.isfinite(depths[i])&(depths[i]>0)&target_admitted&(sampled[arm]>0)
            pixels=int(mask.sum());possible_pixels+=int(mask.size);fixed_pixels+=pixels
            for arm,depths in priors.items():
                residual=np.log(depths[i][mask]/depth_map[i][mask])-np.log(sampled[arm][mask]/sampled_map[mask])
                collected[arm].append(residual)
                rows.append(dict(window=window['window'],environment=window['environment'],arm=arm,
                    source_index=int(times[i]),target_index=int(times[j]),frame_interval=int(times[j]-times[i]),
                    same_reference_pixels=pixels,reference_coverage=float(mask.mean()),
                    median_abs_log_ratio_residual=float(np.median(np.abs(residual))) if pixels else None,
                    log_ratio_RMSE=float(np.sqrt(np.mean(residual**2))) if pixels else None,
                    reference='BASE_frontend_termination_before_Final_BA',GT_used=False))
        for arm,parts in collected.items():
            values=np.concatenate(parts) if parts else np.array([])
            summaries.append(dict(window=window['window'],environment=window['environment'],arm=arm,
                reference_keyframe_pairs=len(times)-1,fixed_common_pixels=fixed_pixels,possible_pixels=possible_pixels,
                reference_coverage=fixed_pixels/possible_pixels if possible_pixels else 0.,
                median_abs_log_ratio_residual=float(np.median(np.abs(values))) if len(values) else None,
                log_ratio_RMSE=float(np.sqrt(np.mean(values**2))) if len(values) else None,GT_used=False))
    save_table(ROOT/'results/DEPTH_REFERENCE_PAIRS.csv',rows);save_table(ROOT/'results/DEPTH_REFERENCE_SUMMARY.csv',summaries)
    write(ROOT/'results/DEPTH_CONSISTENCY_COMPLETE.json',dict(status='COMPLETE',rows=len(rows),summary=summaries,
      interpretation='Identical BASE-derived correspondences and common valid pixels across all methods. Residual compares prior/map log depth ratios along reference warps. Internal,offline,reference-dependent diagnostic;not pixel-depth GT,static ground truth,online availability,or trajectory accuracy. No gate or model selection uses this proxy.'))
    print('DEPTH_REFERENCE_DIAGNOSTIC_COMPLETE',len(rows))


if __name__=='__main__':main()
