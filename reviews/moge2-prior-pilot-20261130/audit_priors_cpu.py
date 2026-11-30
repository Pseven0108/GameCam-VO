"""Independently audit all raw outputs and both complete matched-support caches."""
import pathlib
import numpy as np
from common import ROOT,plan,read,write,sha,save_table


def main():
    p=plan();registry=read(ROOT/'CACHE_REGISTRY.json');rows=[]
    for w in p['windows']:
        rawreceipt=read(ROOT/'cache'/w['window']/'RAW_RECEIPT.json');assert rawreceipt['status']=='COMPLETE_64'
        native_path=pathlib.Path(w['common_cache'])/'depth'
        for i,row in enumerate(rawreceipt['frames']):
            assert row['index']==i and row['maximum_input_index']==i and sha(row['path'])==row['sha256']
            with np.load(row['path'],allow_pickle=False) as z:raw=z['raw_depth'];mask=z['valid_mask'];official=z['depth']
            with np.load(native_path/f'{i:05d}.npz',allow_pickle=False) as z:native=z['native_depth']
            support=mask&np.isfinite(raw)&(raw>0)&np.isfinite(native)&(native>0)
            assert np.isposinf(official[~mask]).all();np.testing.assert_array_equal(official[mask],raw[mask])
            for arm,source in [('BASE_COMMON',native),('MOGE_COMMON',raw)]:
                entry=registry[w['window']][arm]['frames'][i]
                assert entry['index']==i and entry['source_raw_sha256']==row['sha256'] and sha(entry['path'])==entry['sha256']
                with np.load(entry['path'],allow_pickle=False) as z:depth=z['depth'];stored=z['support']
                np.testing.assert_array_equal(stored,support);np.testing.assert_array_equal(depth[support],source[support])
                assert np.isposinf(depth[~support]).all()
                inv=np.divide(1.,depth,out=np.zeros_like(depth),where=depth>0)
                np.testing.assert_array_equal(inv>0,support)
                np.testing.assert_array_equal(inv[3::8,3::8]>0,support[3::8,3::8]);assert np.isfinite(inv).all()
            rows.append(dict(window=w['window'],environment=w['environment'],index=i,native_valid_fraction=float((native>0).mean()),
              official_valid_fraction=float(mask.mean()),common_valid_fraction=float(support.mean()),
              common_lowres_valid_fraction=float(support[3::8,3::8].mean()),
              median_moge_over_native=float(np.median(raw[support]/native[support])),
              maximum_input_index=i,B_C_support_exact=True,B_native_values_exact=True,C_moge_values_exact=True,
              zero_native_pixels=int((native==0).sum()),max_intrinsic_error_pixels=row['max_intrinsic_error_pixels']))
    assert len(rows)==256
    save_table(ROOT/'results/PRIOR_SUPPORT_AUDIT.csv',rows)
    summary=[]
    for w in p['windows']:
        selected=[r for r in rows if r['window']==w['window']]
        summary.append(dict(window=w['window'],environment=w['environment'],frames=len(selected),
          mean_common_valid_fraction=float(np.mean([r['common_valid_fraction'] for r in selected])),
          mean_lowres_common_valid_fraction=float(np.mean([r['common_lowres_valid_fraction'] for r in selected])),
          median_depth_ratio=float(np.median([r['median_moge_over_native'] for r in selected]))))
    write(ROOT/'results/PRIOR_AUDIT_COMPLETE.json',dict(status='PASS',raw_frames=256,derived_inputs=512,
      same_support_full_and_lowres=True,zero_or_inf_prior_disparity_zero=True,GT_read=False,summary=summary))
    print('PRIOR_AUDIT_PASS',len(rows),flush=True)


if __name__=='__main__':main()
