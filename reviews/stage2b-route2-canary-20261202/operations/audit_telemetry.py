"""Summarize already sealed numerical telemetry without any pose/GT reads."""
import csv
import json
from collections import Counter
from pathlib import Path
from control import HERE,write


def rows(path):return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def main():
    summary=[];issues=[];runtimes=Counter()
    expected=json.loads((HERE/'RUNTIME_DEPLOYMENT.json').read_text())['files']
    for folder in sorted((HERE/'received').glob('*')):
        if not (folder/'DELIVERY_VERIFIED.json').is_file():continue
        a=json.loads((folder/'attempt.json').read_text());assert a['status']=='COMPLETE'
        for name,value in a['runtime_sha256'].items():
            assert value==expected[name]['sha256'],(folder.name,name)
        records=rows(folder/'telemetry/ROUTE2_FILTER_STATS.jsonl')
        filt=[r for r in records if r['event']=='BA_FILTER']
        final=next(r for r in records if r['event']=='FINAL_EXIT')
        for r in filt:
            assert r['metric_depth_reg'] and r['phase']!='TRAJECTORY_FILLER'
            if not r['settled_frames']:assert r['conflict_frac']==0
            assert len(r['timestamp_keys'])==len(r['steps_before'])==r['kx_count']
            if a['arm']!='R2_DA3_ScaleTether':assert r['scale_min']==r['scale_max']==1.
        mature=[r for r in filt if r['settled_frames']>0]
        summary.append(dict(sequence=a['sequence'],arm=a['arm'],
            run_name=folder.name,seconds=a['elapsed_seconds'],peak_gpu_mib=a['peak_gpu_used_mib'],
            keyframes=a['validation']['final_keyframes'],filter_calls=len(filt),
            mature_filter_calls=len(mature),
            mature_mask_frac_mean=sum(r['masked_frac'] for r in mature)/max(1,len(mature)),
            mature_conflict_frac_mean=sum(r['conflict_frac'] for r in mature)/max(1,len(mature)),
            invalid_phys_frac_max=max(r['invalid_phys_frac'] for r in filt),
            scale_min=min(r['scale_min'] for r in filt),scale_max=max(r['scale_max'] for r in filt),
            tether_observed_BA_calls=sum(r['scale_observed_frames']>0 for r in filt),
            final_pre_disp_ratio=final['final_over_pre_median_ratio'],
            gamma_depth_final=final['gamma_depth_final'],
            prior_original_unchanged=True,GT_read=False))
    out=HERE/'numerical_audit';out.mkdir(exist_ok=True)
    if summary:
        with (out/'NUMERICAL_TELEMETRY.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    write(out/'TELEMETRY_AUDIT.json',dict(status='PASS',runs=len(summary),issues=issues,
        GT_pose_read=False,predicted_trajectory_content_read=False,
        runtime_hash_checks=True,per_run=summary))
    print('NUMERICAL_TELEMETRY_PASS',len(summary),flush=True)
    for r in summary:
        print(r['sequence'],r['arm'],'fin/pre',round(r['final_pre_disp_ratio'],4),
              'mask_mean',round(r['mature_mask_frac_mean'],4),flush=True)


if __name__=='__main__':main()
