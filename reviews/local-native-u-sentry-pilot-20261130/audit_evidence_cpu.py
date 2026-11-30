"""Independently rebuild all BA masks and trust labels from saved records."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json,numpy as np
from sentry_utils import *
from mask_rules import grid_mask,iou
def main():
    assert (ROOT/'CACHE_COMPLETE.json').exists();p=plan();rows=[]
    for w in p['windows']:
        folder=ROOT/'predictions'/w['window'];receipt=read(folder/'COMPLETE.json');n=receipt['objects'];allm=[];allq=[];allv=[]
        for o in range(n):
            record=receipt['records'][o];f=folder/record['path'];assert sha(f)==record['sha256']
            with np.load(f,allow_pickle=False) as z:
                assert np.array_equal(z['hw'],[360,640]);full=np.unpackbits(z['packed_masks'],axis=2)
            assert full.shape==(64,360,640)
            entries=[json.loads(l) for l in (folder/f'object{o}_diagnostics.jsonl').read_text(encoding='utf-8').splitlines()]
            assert len(entries)==64 and [r['index'] for r in entries]==list(range(64))
            assert all(r['max_RGB_index_read']==r['index']==r['diagnostics']['frame_idx'] for r in entries)
            grids=np.stack([grid_mask(m,p['history']) for m in full]);valid=grids.sum(axis=(1,2))>=p['history']['min_ba_cells']
            assert np.array_equal(valid,[r['valid'] for r in entries])
            q=np.asarray([r['trusted'] for r in entries],bool)
            for r in entries:
                if not r['trusted']:continue
                assert r['index']>=3
                d=r['diagnostics'];score=d['verification']['baseline' if r['source']=='baseline' else 'candidate']
                assert score['mean_iou']>=.65 and score['min_iou']>=.20 and score['coverage']>=.75 and score['expected_frames']>=3
            allm.append(grids);allq.append(q);allv.append(valid)
        grids=np.stack(allm,axis=1) if n else np.zeros((64,0,45,80),bool)
        q=np.stack(allq,axis=1) if n else np.zeros((64,0),bool)
        valid=np.stack(allv,axis=1) if n else np.zeros((64,0),bool)
        conflicts=np.zeros((64,n),bool)
        for t in range(64):
            for i in range(n):
                for j in range(i+1,n):
                    if iou(grids[t,i],grids[t,j])>p['history']['overlap_conflict_iou']:conflicts[t,[i,j]]=True
        q&=~conflicts;grids&=~(grids.sum(1)>1)[:,None]
        valid&=grids.sum((2,3))>=p['history']['min_ba_cells'];q&=valid
        with np.load(folder/'evidence.npz',allow_pickle=False) as z:
            for k,v in [('grids',grids),('trusted',q),('valid',valid),('conflicts',conflicts)]:assert np.array_equal(z[k],v),k
            assert np.array_equal(z['max_rgb_index'],np.arange(64))
        rows.append(dict(window=w['window'],environment=w['environment'],objects=n,object_frame_records=64*n,mask_grid_reconstruction_exact=True,trust_reconstruction_exact=True,
          trusted_counts_per_object=q.sum(0).tolist(),forward_indices_exact=True))
    verify_lock();write(ROOT/'results/EVIDENCE_CPU_AUDIT.json',dict(status='PASS',windows=rows,GT_deserialized=False))
    print('EVIDENCE_CPU_AUDIT_PASS',sum(r['object_frame_records'] for r in rows))
if __name__=='__main__':main()
