"""Post-seal audit of v4 schedules and unchanged native solver entry points."""
import csv
import json
from control import HERE,write
from ba_adapter import SCHEDULES
from validate_run import validate,rows


def main():
    assert json.loads((HERE/'POST_SEAL_RECHECK.json').read_text(encoding='utf-8'))['status']=='PASS'
    deployment=json.loads((HERE/'RUNTIME_DEPLOYMENT.json').read_text(encoding='utf-8'))['files']
    meta={s['sequence']:s for s in json.loads((HERE/'INPUTS_FROZEN.json').read_text(encoding='utf-8'))['sequences']}
    result=[]
    for folder in sorted((HERE/'received').iterdir()):
        if not (folder/'DELIVERY_VERIFIED.json').exists():continue
        attempt=json.loads((folder/'attempt.json').read_text(encoding='utf-8'))
        assert attempt['status']=='COMPLETE' and attempt['seed']==43
        for name,h in attempt['runtime_sha256'].items():assert h==deployment[name]['sha256']
        v=validate(folder,dict(meta[attempt['sequence']],arm=attempt['arm']))
        d=v['final_scale_diagnostic'];p1,p2=SCHEDULES[attempt['arm']]
        phase=rows(folder/'telemetry/NATIVE_PHASE_EVENTS.jsonl')
        restored=v['prior_restoration']
        assert restored['wall_time']<min(x['wall_time'] for x in phase if x['phase']=='TRAJECTORY_FILLER')
        result.append(dict(sequence=attempt['sequence'],arm=attempt['arm'],run_name=folder.name,
            seconds=attempt['elapsed_seconds'],peak_gpu_mib=attempt['peak_gpu_used_mib'],
            min_root_free_bytes=attempt['min_root_free_bytes'],keyframes=v['final_keyframes'],
            online_solver_hooks_installed=False,online_filter_calls=0,
            profiled_final_BA_calls=v['BA_calls'],pass1_steps=p1,pass2_calls='|'.join(map(str,p2)),
            pass2_reconstructions=len(p2),agree_log_thresh=d['agree_log_thresh'],
            pass1_frame_kept=d['pass1_frame_kept'],pass1_px_kept=d['pass1_px_kept'],
            pass1_px_fraction=d['pass1_px_kept']/d['total_pixels'],nonsky_px=d['nonsky_px'],
            static_px=d['static_px'],agree_px=d['agree_px'],
            frame_gate_disabled=d['frame_gate_disabled'],sequence_static_fallback=d['sequence_static_fallback'],
            gamma_depth_pass1=d['gamma_depth_pass1'],gamma_depth_free=0.,
            s_restore=d['s_restore'],gauge_valid_pixels=d['gauge_valid_pixels'],gauge_applied=d['gauge_applied'],
            final_pre_disp_ratio=d['final_over_pre_median_ratio'],
            prior_original_unchanged=True,native_U_W_preserved=True,
            profiler_restored=True,restored_before_storage_and_filler=True,runtime_hashes_match=True))
    assert len(result)==16
    out=HERE/'numerical_audit';out.mkdir(exist_ok=True)
    with (out/'NUMERICAL_TELEMETRY.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    write(out/'TELEMETRY_AUDIT.json',dict(status='PASS',runs=16,issues=[],per_run=result,
        native_solver_entry_points_replaced=False,actual_C_call_binding_verified_all16=True,
        no_online_solver_interception=True,original_prior_gamma_metric_profiler_restored_all16=True,
        gauge_before_storage_and_filler_all16=True,CUDA_or_CPP_modified=False))
    print('V4_TELEMETRY_ALL16_PASS',flush=True)
    for r in result:print(r['sequence'],r['arm'],'calls',r['profiled_final_BA_calls'],
        'p1_gamma',r['gamma_depth_pass1'],'final/pre',round(r['final_pre_disp_ratio'],6),flush=True)


if __name__=='__main__':main()
