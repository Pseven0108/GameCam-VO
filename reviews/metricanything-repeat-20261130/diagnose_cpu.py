"""CPU-only descriptive diagnostics; features use current/past inputs, never GT."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json
import re
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.stats import spearmanr
from common import ROOT, plan, read, write, sha, localpath, load, save_table


def outpath(w,arm,seed):
    return ROOT/'outputs'/(w['window']+'__'+arm+'_seed'+str(seed)+'_001')


def load_depths(w, registry):
    native=[];ma=[]
    for i in range(64):
        with np.load(localpath(w['common_cache'])/'depth'/f'{i:05d}.npz',allow_pickle=False) as d:native.append(d['native_depth'].copy())
        with np.load(localpath(registry[w['window']]['frames'][i]['path']),allow_pickle=False) as d:ma.append(d['depth'].copy())
    return native,ma


def shared_pose_consistency(depths,poses,K):
    """Identical source samples, frozen historical pose, bilinear target sampling."""
    height,width=depths[0].shape
    yy,xx=np.mgrid[3:height:8,3:width:8]
    fx,fy,cx,cy=K
    rays=np.stack(((xx-cx)/fx,(yy-cy)/fy,np.ones_like(xx)),axis=-1).reshape(-1,3)
    relative=np.linalg.inv(poses[1])@poses[0]
    all_valid=np.ones(len(rays),dtype=bool);values=[]
    for first,second in [depths[:2],depths[2:]]:
        source=first[yy,xx].reshape(-1)
        finite_source=np.isfinite(source)&(source>0)
        safe=np.where(finite_source,source,1.)
        xyz=(rays*safe[:,None])@relative[:3,:3].T+relative[:3,3]
        z=xyz[:,2]
        u=fx*xyz[:,0]/np.maximum(z,1e-12)+cx
        v=fy*xyz[:,1]/np.maximum(z,1e-12)+cy
        projected=(z>1e-6)&(u>=0)&(u<width-1)&(v>=0)&(v<height-1)&np.isfinite(u)&np.isfinite(v)
        support=np.isfinite(second)&(second>0)
        sampled=map_coordinates(np.where(support,second,0.),[v,u],order=1,mode='constant',cval=0.,prefilter=False)
        sampled_support=map_coordinates(support.astype(float),[v,u],order=1,mode='constant',cval=0.,prefilter=False)
        valid=finite_source&projected&(sampled_support>1-1e-9)&(sampled>0)
        all_valid &= valid
        values.append((z,sampled))
    if not all_valid.any():
        return dict(shared_geometry_samples=0,base_geometry_abs_log_median=None,ma_geometry_abs_log_median=None,geometry_advantage_ma=None)
    residuals=[np.abs(np.log(z[all_valid])-np.log(sampled[all_valid])) for z,sampled in values]
    base,ma=[float(np.median(r)) for r in residuals]
    return dict(shared_geometry_samples=int(all_valid.sum()),shared_geometry_fraction=float(all_valid.mean()),
        base_geometry_abs_log_median=base,ma_geometry_abs_log_median=ma,geometry_advantage_ma=base-ma)


def main():
    if not (ROOT/'SCHEDULE_COMPLETE.json').exists() or not (ROOT/'results/SCORING_COMPLETE.json').exists():
        raise RuntimeError('Run all conditions and sealed primary scoring first')
    if (ROOT/'results/DIAGNOSTICS_COMPLETE.json').exists():raise RuntimeError('Diagnostics already sealed')
    p=plan();registry=read(ROOT/'CACHE_REGISTRY.json')
    pm=load('diagnostic_pose_conversion',localpath(p['sources']['pose_math']))
    features=[];own_state=[]
    for w in p['windows']:
        native,ma=load_depths(w,registry)
        manifest=read(localpath(w['data'])/'INPUT_MANIFEST.json');K=manifest['K_640x360']
        static=[]
        for t,(nd,md) in enumerate(zip(native,ma)):
            valid=np.isfinite(nd)&(nd>0)&np.isfinite(md)&(md>0)
            difference=np.log(md[valid])-np.log(nd[valid])
            static.append(dict(native_valid_fraction=float((np.isfinite(nd)&(nd>0)).mean()),
                ma_valid_on_native_fraction=float(valid.sum()/max(1,(np.isfinite(nd)&(nd>0)).sum())),
                ma_near_upper_fraction=float((md[valid]>=999.).mean()),
                ma_native_log_ratio_median=float(np.median(difference)),
                ma_native_log_ratio_spread=float(np.percentile(difference,90)-np.percentile(difference,10))))
        for seed in p['seeds']:
            base_out=outpath(w,'BASE',seed)
            prefixes=[]
            for path in sorted((base_out/'prefixes').glob('*.npz')):
                match=re.match(r'input_(\d+)_',path.name)
                if match:prefixes.append((int(match.group(1)),path))
            for t in range(64):
                row=dict(window=w['window'],environment=w['environment'],seed=seed,input_index=t,
                    feature_max_input_index=t,GT_read=False,**static[t])
                available=[v for v in prefixes if v[0]<t]
                if available:
                    source_input,path=max(available,key=lambda a:(a[0],a[1].name))
                    with np.load(path,allow_pickle=False) as d:
                        stamps=d['timestamps'].astype(int);raw=d['poses_w2c']
                    if len(stamps)>=2:
                        i,j=stamps[-2:]
                        assert i<j<=source_input<t
                        rotations,centres=pm.camera_centres(raw[-2:])
                        poses=np.repeat(np.eye(4)[None],2,axis=0);poses[:,:3,:3]=rotations;poses[:,:3,3]=centres
                        row.update(shared_pose_source_input=source_input,geometry_frame_i=int(i),geometry_frame_j=int(j),
                            shared_state='BASE_HISTORY_STRICTLY_BEFORE_CURRENT_INPUT',
                            **shared_pose_consistency([native[i],native[j],ma[i],ma[j]],poses,K))
                features.append(row)
            for arm in p['arms']:
                logpath=outpath(w,arm,seed)/'BA_CALLS.jsonl'
                if not logpath.exists():continue
                for line in logpath.read_text().splitlines():
                    c=json.loads(line)
                    if c['stage'] not in ['INITIALIZATION','INITIALIZATION_SECOND_STAGE','FRONTEND_MAIN_LOOP']:continue
                    pre=c['pre_update'];geo=pre.get('reprojection_residual_lowres_pixels',{})
                    own_state.append(dict(window=w['window'],environment=w['environment'],seed=seed,arm=arm,
                        input_index=c['input_timestamp'],stage=c['stage'],call=c['call'],
                        prior_map_log_median=pre['prior_map_log_discrepancy']['median'],
                        own_state_pre_reprojection_rmse=geo.get('rmse'),own_state_pre_reprojection_median=geo.get('median'),
                        common_state_comparison=False,GT_read=False))
        print('FEATURES',w['environment'],flush=True)
    save_table(ROOT/'results/CAUSAL_FEATURES_NO_GT.csv',features)
    save_table(ROOT/'results/OWN_STATE_PREUPDATE_DIAGNOSTICS.csv',own_state)
    write(ROOT/'results/DIAGNOSTIC_FEATURES_SEAL.json',dict(status='SEALED_BEFORE_GT_JOIN',GT_read=False,rows=len(features),
        features_sha256=sha(ROOT/'results/CAUSAL_FEATURES_NO_GT.csv'),
        limitations=['Shared pose is BASE-derived, not independent ground truth; no residual-based optimization or replay.',
            'Geometric diagnostic assumes static scene; source samples and common-valid intersection are identical, projected target coordinates depend on depth.',
            'No thresholds fitted; own-state arm residuals cannot establish counterfactual candidate superiority.']))
    lookup={(r['window'],r['seed'],r['input_index']):r for r in features}
    labeled=[]
    for w in p['windows']:
        with np.load(localpath(w['data'])/'offline_gt.npz',allow_pickle=False) as d:truth=d['gt_c2w'].copy()
        for seed in p['seeds']:
            records={}
            for arm in p['arms']:
                path=outpath(w,arm,seed)/'causal_emissions.npz'
                if path.exists():
                    with np.load(path,allow_pickle=False) as d:records[arm]={k:d[k].copy() for k in d.files}
            if len(records)!=2:continue
            common=sorted(set(records['BASE']['timestamps'].astype(int))&set(records['MA']['timestamps'].astype(int)))
            indices={a:{int(t):i for i,t in enumerate(r['timestamps'])} for a,r in records.items()}
            for first,second in zip(common,common[1:]):
                emission_time=max(int(records[a]['emitted_at'][indices[a][first]]) for a in p['arms'])
                # Bootstrap pairs already in the feature history are excluded, not called predictions.
                if emission_time>=second:continue
                row=dict(window=w['window'],environment=w['environment'],seed=seed,first=int(first),second=int(second),
                    feature_time=emission_time,prediction_horizon_frames=int(second-emission_time))
                f=lookup[(w['window'],seed,emission_time)]
                for key in ['ma_near_upper_fraction','ma_native_log_ratio_median','ma_native_log_ratio_spread','geometry_advantage_ma','shared_geometry_samples']:
                    row[key]=f.get(key)
                gt=truth[first,:3,:3].T@(truth[second,:3,3]-truth[first,:3,3])
                for arm in p['arms']:
                    r=records[arm];a=r['c2w'][indices[arm][first]];b=r['c2w'][indices[arm][second]]
                    delta=a[:3,:3].T@(b[:3,3]-a[:3,3])
                    row[arm.lower()+'_next_translation_error']=float(np.linalg.norm(delta-gt))
                row['motion_advantage_ma']=row['base_next_translation_error']-row['ma_next_translation_error']
                labeled.append(row)
    save_table(ROOT/'results/DIAGNOSTIC_FUTURE_MOTION_ASSOCIATIONS.csv',labeled)
    signals=['ma_near_upper_fraction','ma_native_log_ratio_median','ma_native_log_ratio_spread','geometry_advantage_ma']
    summaries=[]
    groups=[('ALL',None)]+[(w['environment'],w['environment']) for w in p['windows']]
    for label,env in groups:
        for feature in signals:
            group=[r for r in labeled if (env is None or r['environment']==env) and r.get(feature) is not None]
            x=np.array([r[feature] for r in group]);y=np.array([r['motion_advantage_ma'] for r in group])
            correlation=None
            if len(group)>=3 and np.ptp(x)>0 and np.ptp(y)>0:correlation=float(spearmanr(x,y).statistic)
            row=dict(environment=label,feature=feature,samples=len(group),spearman_descriptive_only=correlation,
                independent_sequences=(4 if env is None else 1),inference_validated=False)
            if feature=='geometry_advantage_ma' and group:
                non_ties=(x!=0)&(y!=0)
                row['sign_agreement_fraction']=float(np.mean((x[non_ties]>0)==(y[non_ties]>0))) if non_ties.any() else None
                row['non_tie_samples']=int(non_ties.sum())
            summaries.append(row)
    save_table(ROOT/'results/DIAGNOSTIC_ASSOCIATION_SUMMARY.csv',summaries)
    write(ROOT/'results/DIAGNOSTICS_COMPLETE.json',dict(status='COMPLETE',causal_feature_rows=len(features),own_state_BA_rows=len(own_state),
        future_motion_pairs=len(labeled),features_sealed_before_GT_join=True,source_sequences=4,
        thresholds_fitted=False,selector_trained=False,acceptance_or_fallback_implemented=False,
        independence_warning='Adjacent motion pairs share states; seeds share four image sequences. Correlations and sign agreements are descriptive, not held-out validation or calibrated confidence.',
        residual_reference_warning='Shared BASE pose may favor native prior; a successful diagnostic is not proof that switching depth preserves trajectory consistency.',
        remote_connections=0))
    print('DIAGNOSTICS_COMPLETE',len(features),len(labeled),flush=True)


if __name__=='__main__':main()
