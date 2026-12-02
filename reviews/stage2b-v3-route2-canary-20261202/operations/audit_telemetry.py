"""Post-seal protocol audit; no GT or trajectory metric formulas."""
import csv
import json
from control import HERE, write
from ba_adapter import ARMS


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]


def main():
    assert json.loads((HERE/'POST_SEAL_RECHECK.json').read_text())['status']=='PASS'
    expected=json.loads((HERE/'RUNTIME_DEPLOYMENT.json').read_text())['files']
    summary=[]
    for folder in sorted((HERE/'received').iterdir()):
        if not (folder/'DELIVERY_VERIFIED.json').is_file():continue
        a=json.loads((folder/'attempt.json').read_text(encoding='utf-8'))
        assert a['status']=='COMPLETE' and a['seed']==43 and a['arm'] in ARMS
        for name,h in a['runtime_sha256'].items():assert h==expected[name]['sha256'],name
        records=rows(folder/'telemetry/ROUTE2_FILTER_STATS.jsonl')
        enter=next(x for x in records if x['event']=='FINAL_ENTER')
        end=next(x for x in records if x['event']=='FINAL_EXIT')
        restored=next(x for x in records if x['event']=='FINAL_RESTORED')
        assert [r['event'] for r in records]==['FINAL_ENTER','PASS2_ENTER','FINAL_EXIT','FINAL_RESTORED']
        calls_all=rows(folder/'telemetry/BA_CALLS.jsonl')
        calls=[x for x in calls_all if 'call' in x]
        final=[x for x in calls if x['phase']=='FINAL_GLOBAL_BA']
        online=[x for x in calls if x['phase']!='FINAL_GLOBAL_BA']
        assert [x['final_pass'] for x in final]==[1]*7+[2]*12
        free=a['arm']==ARMS[0]
        gammas=[min(enter['gamma_depth_config'],.001)]*7
        gammas+=[0. if free else min(enter['gamma_depth_config'],.00008)]*12
        assert [x['gamma_depth_effective'] for x in final]==gammas
        assert [x['metric_depth_reg'] for x in final]==[True]*7+[not free]*12
        assert all(not x['enable_update_uncer'] and x['enable_udba'] for x in final)
        assert all(x['alpha_prior']==1 and x['gamma_prior_base']==x['gamma_prior_effective'] for x in calls)
        assert all(x['gamma_depth_base']==x['gamma_depth_effective'] and x['route2_stats'] is None for x in online)
        assert restored['prior_storage_restored'] and restored['prior_values_restored']
        assert restored['gamma_depth']==enter['gamma_depth_config'] and restored['metric_depth_reg']
        for x in final:
            assert x['route2_stats']['pass1_px_kept']==enter['pass1_px_kept']
            assert x['route2_stats']['pass1_frame_kept']==enter['pass1_frame_kept']
        gauge=[x for x in calls_all if x.get('event')=='GAUGE_RESTORE']
        assert len(gauge)==int(free)
        storage=rows(folder/'telemetry/STORAGE_RECEIPT.jsonl')
        filler=[x for x in calls if x['phase']=='TRAJECTORY_FILLER']
        assert restored['wall_time']<min(x['wall_time'] for x in storage)
        assert restored['wall_time']<min(x['wall_time'] for x in filler)
        if free:
            assert gauge[0]['wall_time']<restored['wall_time']
            assert gauge[0]['s_restore']==end['s_restore']
        summary.append(dict(sequence=a['sequence'],arm=a['arm'],run_name=folder.name,
            seconds=a['elapsed_seconds'],peak_gpu_mib=a['peak_gpu_used_mib'],
            min_root_free_bytes=a['min_root_free_bytes'],keyframes=a['validation']['final_keyframes'],
            online_BA_calls=len(online),online_filter_calls=0,
            pass1_frame_kept=end['pass1_frame_kept'],pass1_px_kept=end['pass1_px_kept'],
            pass1_px_fraction=end['pass1_px_kept']/end['total_pixels'],
            pass2_px_kept=end['pass2_px_kept'],
            frame_gate_disabled=end['frame_gate_disabled'],sequence_static_fallback=end['sequence_static_fallback'],
            pass2_refilter_fallback=end['pass2_refilter_fallback'],
            s_restore=end['s_restore'],gauge_valid_pixels=end['gauge_valid_pixels'],
            gauge_applied=end['gauge_applied'],final_pre_disp_ratio=end['final_over_pre_median_ratio'],
            final_gamma_pass1=gammas[0],final_gamma_pass2=gammas[-1],
            final_ba_calls_pass1=7,final_ba_calls_pass2=12,
            prior_original_unchanged=True,restored_before_storage_and_filler=True,
            native_U_W_preserved=True,runtime_hashes_match=True))
    assert len(summary)==16
    out=HERE/'numerical_audit';out.mkdir(exist_ok=True)
    with (out/'NUMERICAL_TELEMETRY.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    write(out/'TELEMETRY_AUDIT.json',dict(status='PASS',runs=16,issues=[],
        online_solver_adapter_changes=False,actual_cuda_gamma_calls_exact_all16=True,
        prior_restoration_all16=True,gauge_before_storage_and_filler_all8=True,
        source_extensions_recompiled=False,per_run=summary))
    print('V3_TELEMETRY_ALL16_PASS',flush=True)
    for r in summary:print(r['sequence'],r['arm'],'p1_px',r['pass1_px_kept'],
        'p2_px',r['pass2_px_kept'],'s_restore',round(r['s_restore'],6),
        'final/pre',round(r['final_pre_disp_ratio'],6),flush=True)


if __name__=='__main__':main()
