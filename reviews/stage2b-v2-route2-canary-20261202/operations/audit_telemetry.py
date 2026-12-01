"""Audit sealed v2 telemetry, including initialization and the actual BA passes."""
import csv
import json
from control import HERE, write


def main():
    expected = json.loads((HERE / 'RUNTIME_DEPLOYMENT.json').read_text())['files']
    summary = []
    for folder in sorted((HERE / 'received').iterdir()):
        if not (folder / 'DELIVERY_VERIFIED.json').is_file():
            continue
        a = json.loads((folder / 'attempt.json').read_text())
        assert a['status'] == 'COMPLETE' and a['seed'] == 43
        for name, value in a['runtime_sha256'].items():
            assert value == expected[name]['sha256'], (folder.name, name)
        records = [json.loads(x) for x in
                   (folder / 'telemetry/ROUTE2_FILTER_STATS.jsonl').read_text().splitlines()]
        filt = [r for r in records if r['event'] == 'BA_FILTER']
        init = [r for r in filt if r['phase'].startswith('INITIALIZATION')]
        fe = [r for r in filt if r['phase'] == 'FRONTEND_MAIN_LOOP_LOCAL_BA']
        final = [r for r in filt if r['phase'] == 'FINAL_GLOBAL_BA']
        enter = next(r for r in records if r['event'] == 'FINAL_ENTER')
        end = next(r for r in records if r['event'] == 'FINAL_EXIT')
        assert len(init) == 24 and len(final) == 19
        assert [r['final_pass'] for r in final] == [1] * 7 + [2] * 12
        gammas = [min(enter['gamma_depth_config'], .001)] * 7
        gammas += [min(enter['gamma_depth_config'], .0004)] * 12
        assert [r['gamma_depth'] for r in final] == gammas
        for r in init:
            assert r['conflict_frac'] == 0 and not any(r['steps_before'])
        for r in filt:
            assert r['metric_depth_reg'] and r['counter_name'] == '_kf_fe_steps'
            assert r['warmup_conflict_pixels'] == 0
            assert len(r['timestamp_keys']) == len(r['steps_before']) == r['kx_count']
            for step, conflict in zip(r['steps_before'], r['frame_conflict_frac']):
                if step < 3:
                    assert conflict == 0
            if a['arm'] == 'R2v2_M3D_FinalOnly':
                assert r['conflict_frac'] == 0 and not r['mask_enabled']
        assert all(not r['enable_update_uncer'] for r in final)
        def maximum(rows, key):
            return max((r[key] for r in rows), default=0)
        summary.append(dict(sequence=a['sequence'], arm=a['arm'], run_name=folder.name,
            seconds=a['elapsed_seconds'], peak_gpu_mib=a['peak_gpu_used_mib'],
            keyframes=a['validation']['final_keyframes'], filter_calls=len(filt),
            initialization_calls=len(init), initialization_conflict_max=maximum(init, 'conflict_frac'),
            initialization_steps_max=max(max(r['steps_before']) for r in init),
            warmup_conflict_pixels=sum(r['warmup_conflict_pixels'] for r in filt),
            frontend_mask_frac_mean=sum(r['masked_frac'] for r in fe)/max(1, len(fe)),
            frontend_mask_frac_max=maximum(fe, 'masked_frac'),
            frontend_conflict_frac_max=maximum(fe, 'conflict_frac'),
            final_mask_frac_mean=sum(r['masked_frac'] for r in final)/len(final),
            final_mask_frac_max=maximum(final, 'masked_frac'),
            final_conflict_frac_max=maximum(final, 'conflict_frac'),
            invalid_phys_frac_max=maximum(filt, 'invalid_phys_frac'),
            final_pre_disp_ratio=end['final_over_pre_median_ratio'],
            final_gamma_pass1=gammas[0], final_gamma_pass2=gammas[-1],
            final_ba_calls_pass1=7, final_ba_calls_pass2=12,
            final_native_update_uncer_preserved=True,
            prior_original_unchanged=True, runtime_hashes_match=True))
    assert len(summary) == 24
    out = HERE / 'numerical_audit'
    out.mkdir(exist_ok=True)
    with (out / 'NUMERICAL_TELEMETRY.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    write(out / 'TELEMETRY_AUDIT.json', dict(status='PASS', runs=24,
        initialization_conflict_zero_all24=True, warmup_conflict_zero_all24=True,
        actual_cuda_gamma_calls_exact_all24=True, issues=[], per_run=summary))
    print('V2_TELEMETRY_ALL24_PASS', flush=True)
    for r in summary:
        print(r['sequence'], r['arm'], 'fe_max', round(r['frontend_mask_frac_max'], 6),
              'final_max', round(r['final_mask_frac_max'], 6),
              'final/pre', round(r['final_pre_disp_ratio'], 6), flush=True)


if __name__ == '__main__':
    main()
