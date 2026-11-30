"""Current-image depth discrepancy features, independent of poses and GT."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from common import ROOT, plan, read, write, localpath, save_table, sha


def features(native,ma):
    valid=np.isfinite(native)&(native>0)&np.isfinite(ma)&(ma>0)
    difference=np.log(ma[valid])-np.log(native[valid])
    row=dict(native_valid_fraction=float((np.isfinite(native)&(native>0)).mean()),
        ma_valid_on_native_fraction=float(valid.sum()/max(1,(np.isfinite(native)&(native>0)).sum())),
        ma_near_upper_fraction=float((ma[valid]>=999.).mean()),
        ma_native_log_ratio_median=float(np.median(difference)),
        ma_native_log_ratio_spread=float(np.percentile(difference,90)-np.percentile(difference,10)))
    for label,ys,xs in [('upper_left',slice(None,180),slice(None,320)),('upper_right',slice(None,180),slice(320,None)),
                        ('lower_left',slice(180,None),slice(None,320)),('lower_right',slice(180,None),slice(320,None))]:
        mask=valid[ys,xs]
        if mask.any():
            diff=np.log(ma[ys,xs][mask])-np.log(native[ys,xs][mask])
            row[label+'_log_ratio_median']=float(np.median(diff))
    return row


def main():
    p=plan();registry=read(ROOT/'CACHE_REGISTRY.json');rows=[]
    for w in p['windows']:
        for index in range(64):
            with np.load(localpath(w['common_cache'])/'depth'/f'{index:05d}.npz',allow_pickle=False) as d:native=d['native_depth'].copy()
            with np.load(localpath(registry[w['window']]['frames'][index]['path']),allow_pickle=False) as d:ma=d['depth'].copy()
            rows.append(dict(window=w['window'],environment=w['environment'],input_index=index,max_input_index=index,GT_read=False,**features(native,ma)))
    save_table(ROOT/'results/INPUT_FEATURES_NO_GT.csv',rows)
    summary=[]
    for w in p['windows']:
        group=[r for r in rows if r['window']==w['window']]
        summary.append(dict(environment=w['environment'],frames=64,
            mean_near_upper_fraction=float(np.mean([r['ma_near_upper_fraction'] for r in group])),
            median_log_ratio=float(np.median([r['ma_native_log_ratio_median'] for r in group])),
            median_log_ratio_spread=float(np.median([r['ma_native_log_ratio_spread'] for r in group]))))
    save_table(ROOT/'results/INPUT_FEATURE_SUMMARY.csv',summary)
    write(ROOT/'results/INPUT_FEATURES_COMPLETE.json',dict(status='COMPLETE',frames=256,GT_read=False,GPU_used=False,
        features_sha256=sha(ROOT/'results/INPUT_FEATURES_NO_GT.csv'),predictive_value_established=False))
    print('INPUT_FEATURES_COMPLETE',len(rows),flush=True)


if __name__=='__main__':main()
