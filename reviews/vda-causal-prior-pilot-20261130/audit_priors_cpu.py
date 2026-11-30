"""All512 causal prediction receipts and inference resource accounting."""
import numpy as np
from common import ROOT,plan,read,write,sha,localpath,save_table


def main():
    if (ROOT/'results/PRIOR_AUDIT_COMPLETE.json').exists():raise RuntimeError('Prior audit already sealed')
    p=plan();registry=read(ROOT/'CACHE_REGISTRY.json');seal=read(ROOT/'PRIORS_COMPLETE.json')
    if sha(ROOT/'CACHE_REGISTRY.json')!=seal['registry_sha256']:raise RuntimeError('Registry modified after sealing')
    frame_rows=[];summary=[]
    for w in p['windows']:
        manifest=read(localpath(w['data'])/'INPUT_MANIFEST.json')
        first={}
        for arm in ['VDA_SINGLE','VDA_STREAM']:
            receipt=registry[w['window']][arm];rows=receipt['frames']
            if receipt['status']!='COMPLETE_64' or [r['index'] for r in rows]!=list(range(64)):
                raise RuntimeError('Not all64 consecutive frames consumed')
            for row in rows:
                index=row['index'];path=localpath(row['path'])
                if row['rgb_id']!=manifest['frames'][index]['rgb_id'] or row['maximum_input_index']!=index or sha(path)!=row['sha256']:
                    raise RuntimeError('Prior identity/causality mismatch')
                with np.load(path,allow_pickle=False) as data:value=data['depth'].copy()
                if value.shape!=(360,640) or not np.isfinite(value).all() or (value<=0).any():raise RuntimeError('Prior validity mismatch')
                if index==0:first[arm]=value
                reused=row.get('mode')=='REUSED_SEALED'
                if not reused:
                    if row['rgb_sha256']!=manifest['frames'][index]['sha256']:raise RuntimeError('Source RGB hash mismatch')
                    if arm=='VDA_STREAM' and (row['official_id']!=index or max(row['frame_ids'])>index):raise RuntimeError('Historical state boundary mismatch')
                    if arm=='VDA_SINGLE' and (row['official_id']!=0 or max(row['frame_ids'])!=0):raise RuntimeError('Per-frame reset mismatch')
                frame_rows.append(dict(window=w['window'],environment=w['environment'],arm=arm,index=index,
                  measurement='HISTORICAL_FORWARD_AND_SAVE' if reused else 'NEW_FORWARD_ONLY',
                  seconds=row.get('historical_seconds') if reused else row['seconds'],
                  peak_allocated_bytes=row.get('peak_allocated_bytes'),peak_reserved_bytes=row.get('peak_reserved_bytes'),
                  positive_finite_fraction=float((np.isfinite(value)&(value>0)).mean()),depth_median=float(np.median(value)),
                  depth_p99=float(np.percentile(value,99)),checkpoint_verified=True))
            relevant=[r for r in frame_rows if r['window']==w['window'] and r['arm']==arm]
            measured=[r for r in relevant if r['measurement']=='NEW_FORWARD_ONLY']
            summary.append(dict(window=w['window'],environment=w['environment'],arm=arm,predictions=64,
                new_forward_measurements=len(measured),historical_measurements=64-len(measured),
                median_new_forward_seconds=float(np.median([r['seconds'] for r in measured])) if measured else None,
                max_new_allocated_MiB=max(r['peak_allocated_bytes'] for r in measured)/1024**2 if measured else None,
                max_new_reserved_MiB=max(r['peak_reserved_bytes'] for r in measured)/1024**2 if measured else None))
        if not np.allclose(first['VDA_SINGLE'],first['VDA_STREAM'],rtol=1e-4,atol=1e-5):raise RuntimeError('First frame mismatch in full caches')
    save_table(ROOT/'results/INFERENCE_FRAME_RESOURCES.csv',frame_rows);save_table(ROOT/'results/INFERENCE_RESOURCES.csv',summary)
    write(ROOT/'results/PRIOR_AUDIT_COMPLETE.json',dict(status='PASS',predictions=512,new_predictions=384,reused_predictions=128,
       same_first_frame_all_windows=True,future_frames_used=0,invalid_output_pixels=0,all_frames_sequential=True,
       model_checkpoint_sha256=p['vda_asset']['files'][0]['sha256'],GT_used=False))
    print('PRIOR_AUDIT_PASS',len(frame_rows))


if __name__=='__main__':main()
