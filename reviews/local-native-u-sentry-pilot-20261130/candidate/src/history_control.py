"""Strictly earlier source-time object history of raw native UBA factors."""
import json,pathlib,collections
import numpy as np
import torch
from geometry_mass import native_u_weight

class History:
    def __init__(self,name,protocol,evidence=None):
        self.p=protocol['history'];self.window=name;self.records={};self.events=[]
        if evidence is None:
            root=pathlib.Path(__file__).resolve().parents[2]
            from sentry_utils import read,sha
            folder=root/'predictions'/name;r=read(folder/'COMPLETE.json')
            assert r['evidence_sha256']==sha(folder/'evidence.npz')
            with np.load(folder/'evidence.npz',allow_pickle=False) as z:evidence={k:z[k].copy() for k in z.files}
        self.e=evidence
        self.mask=torch.as_tensor(evidence['grids'],dtype=torch.bool)
        assert self.mask.shape[0]==64 and self.mask.shape[2:]==(45,80)
        assert np.array_equal(evidence['max_rgb_index'],np.arange(64))
        assert not (self.mask.sum(dim=1)>1).any()
        self.objects=int(self.mask.shape[1]);self.device_masks={};self.commits=0
    def _prior(self,t,oid,trusted,details=False):
        rows=[(s,r) for s,r in self.records.items() if s<t and r['available_at']<t]
        vals=[]
        for s,r in sorted(rows,reverse=True):
            if t-s>self.p['max_age_rgb_frames']:break
            v=r['objects'][oid]
            if not v['valid'] or (trusted and not v['trusted']):break
            vals.append(dict(source_stamp=s,available_at=r['available_at'],raw_median=v['raw_median']) if details else v['raw_median'])
            if len(vals)==self.p['length'] or (trusted and v['reset']):break
        return vals
    def put(self,t,weights,available_at):
        assert t<=available_at and 0<=t<64
        if t in self.records:return False
        if not torch.isfinite(weights).all() or weights.min()<0 or weights.max()>1:raise ValueError('Invalid raw UBA')
        m=self.mask[t].to(weights.device);objects=[]
        for oid in range(self.objects):
            valid=bool(self.e['valid'][t,oid]) and int(m[oid].sum())>=self.p['min_ba_cells']
            value=float(weights[m[oid]].median()) if valid else None
            q=bool(valid and self.e['trusted'][t,oid]);prior=self._prior(t,oid,True)
            jump=bool(q and prior and abs(value-prior[0])>self.p['weight_jump_reset'])
            objects.append(dict(valid=valid,trusted=q,reset=not q or jump,raw_median=value))
        self.records[t]=dict(available_at=available_at,objects=objects);self.commits+=1
        return True
    def commit_video(self,video,available_at):
        n=int(video.counter.value);times=video.timestamp[:n].detach().cpu()
        assert torch.equal(times,times.round())
        for k,t in enumerate(times.long().tolist()):
            if t not in self.records:self.put(t,native_u_weight(video.uncertainties[k],True),available_at)
    def field(self,t,raw,trusted):
        assert 0<=t<64 and raw.shape==(45,80)
        out=raw.clone();rows=[]
        key=str(raw.device)
        if key not in self.device_masks:self.device_masks[key]=self.mask.to(raw.device)
        masks=self.device_masks[key][t]
        for oid in range(self.objects):
            valid=bool(self.e['valid'][t,oid]);q=bool(self.e['trusted'][t,oid]) if trusted else True
            previous=self._prior(t,oid,trusted,details=True)
            vals=[r['raw_median'] for r in previous]
            reason='insufficient_history';used=False;delta=0.
            if not valid:reason='invalid_mask'
            elif not q:reason='untrusted_identity'
            elif len(vals)>=self.p['min_entries']:
                m=masks[oid];current=float(raw[m].median())
                if trusted and abs(current-vals[0])>self.p['weight_jump_reset']:reason='weight_jump'
                else:
                    h=float(np.median(vals));change=(self.p['blend']*(h-raw[m])).clamp(-self.p['max_absolute_weight_change'],self.p['max_absolute_weight_change'])
                    out[m]=(raw[m]+change).clamp(0,1);used=True;reason='applied';delta=float(change.abs().mean())
            rows.append(dict(source_stamp=t,object_id=oid,history_entries=len(vals),history_sources=previous,trusted=q,reason=reason,used=used,mean_abs_delta=delta))
        return out,rows
    def audit(self):return dict(window=self.window,unique_commits=self.commits,records=self.records,stores='raw native UBA medians only; never filtered factors',future_source_records_used=0)
