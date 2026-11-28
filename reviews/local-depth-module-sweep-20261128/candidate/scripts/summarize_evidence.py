"""CPU-only final evidence accounting; no model imports, repairs, or replays."""
import csv
import hashlib
import json
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
TASK = ROOT / 'candidate'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open('x', encoding='utf-8') as file:
        json.dump(value, file, indent=2)
        file.write('\n')


def write_csv(path, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open('x', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def main():
    protocol = json.loads((TASK / 'configs/PROTOCOL.json').read_text())
    failures = []
    for arm in protocol['order']:
        attempt = '002' if arm == 'BASE' else '001'
        out = TASK / 'outputs' / f'{arm}_{attempt}'
        if (out / 'COMPLETE.json').exists():
            continue
        record = dict(arm=arm, output_exists=out.exists(), complete=False)
        if arm == 'VDA_STREAM':
            log = TASK / 'reports/RUN_VDA_STREAM_001.log'
            text = log.read_text()
            assert 'CUDA driver error: device not ready' in text
            record.update(
                status='FAILED_CUDA_DRIVER_DEVICE_NOT_READY',
                last_motion_filter_receipt=json.loads((out / 'PROGRESS.json').read_text()),
                receipt_is_not_completed_frontend_frame=True,
                failure_location='src/modules/droid_net/corr.py::CorrBlock.cat / torch.cat',
                log_sha256=digest(log),
                root_cause='UNESTABLISHED: no evidence distinguishes driver/WSL/resource causes',
                OOM_claim=False,
                retry_count=0,
            )
        else:
            record.update(status='NOT_RUN_DEPENDENT_ON_FAILED_VDA_STREAM', retry_count=0)
        failures.append(record)
    write_json(TASK / 'reports/FAILURE_AND_NOT_RUN_ACCOUNTING.json', dict(
        planned_tracker_arms=13, completed_tracker_arms=10,
        failed_tracker_arms=1, dependent_not_run=2, arms=failures,
        premodel_failure=dict(attempt='BASE_001', reason='import-name collision before model construction',
                              actual_control='BASE_002', failed_GPU_workload_retried=False),
        scalix='BLOCKED_OFFICIAL_HEAD_AND_WEIGHTS_NOT_VERIFIED',
        all_GPU_workloads_terminated=True, remote_connections=0,
    ))
    with (TASK / 'reports/VDA_FAILURE_ANALYSIS.md').open('x', encoding='utf-8') as file:
        file.write('''# VDA streaming Tracker failure

All 64 raw single-frame, causal-stream and independent causal-flip predictions
were produced successfully, strictly loaded from the same official metric-small
checkpoint. VDA_SINGLE subsequently completed all 64 Tracker/Filler poses.

VDA_STREAM failed inside native correlation-volume concatenation with
`CUDA driver error: device not ready`. The last MotionFilter receipt is index29,
RGB1687, 23 keyframes; this does not certify completion of that frontend frame.
No complete stream trajectory exists, so no stream accuracy score is reported.
This exception is not an OOM diagnosis or evidence of VDA algorithm failure.
The driver/WSL/resource root cause is unestablished. A read-only inspection of
recent Windows System events found no matching display/power/WHEA event.

The serial launcher returned nonzero and stopped. VDA_TTA and VDA_UNIFORM were
not started. All raw predictions and partial Tracker evidence are retained.
No model workload was retried, no driver was changed, and no machine or WSL
instance was restarted. A new separately approved attempt would be needed to
complete those comparisons; there is no automatic expansion in this delivery.
''')

    resources = []
    checked = []
    for variant in ['unidepth', 'vda_single', 'vda_stream', 'vda_flip']:
        folder = TASK / 'prior_cache' / variant
        receipt = json.loads((folder / 'RECEIPT.json').read_text())
        records = receipt['frames']
        assert receipt['status'] == 'COMPLETE_64' and len(records) == 64
        for i, record in enumerate(records):
            path = folder / f'{i:05d}.npz'
            assert record['index'] == i and record['rgb_id'] == 1658 + i
            assert digest(path) == record['sha256']
            if variant.startswith('vda'):
                assert record['maximum_input_index'] == i
            with np.load(path, allow_pickle=False) as data:
                assert data['depth'].shape == (360, 640)
                assert data['depth'].dtype == np.float32
                assert np.isfinite(data['depth']).all() and (data['depth'] > 0).all()
                if variant == 'unidepth':
                    assert data['predicted_error'].shape == (360, 640)
                    assert np.isfinite(data['predicted_error']).all()
                    assert (data['predicted_error'] >= 0).all()
            checked.append(dict(variant=variant, index=i, rgb_id=record['rgb_id'], sha256=record['sha256']))
        timing = np.array([r['seconds'] for r in records])
        resources.append(dict(
            variant=variant, frames=64, strict_load=receipt['strict_load'],
            mean_cache_seconds=float(timing.mean()), median_cache_seconds=float(np.median(timing)),
            warm_median_cache_seconds=float(np.median(timing[2:])),
            peak_allocated_GiB=max(r['peak_allocated_bytes'] for r in records) / 1024**3,
            peak_reserved_GiB=max(r['peak_reserved_bytes'] for r in records) / 1024**3,
            timing_scope='inference + raw-array conversion/compression/hash, not pure network time',
        ))
    write_json(TASK / 'reports/PRIOR_CACHE_FINAL_AUDIT.json', dict(
        checked_files=len(checked), complete=True, fields=checked,
        no_pixel_depth_GT_accuracy_claim=True,
        causal_claim_basis='frozen official one-frame cache API + ordered identities, not just receipt labels',
    ))
    write_csv(TASK / 'reports/MODEL_RESOURCE_SUMMARY.csv', resources)

    timeline = list(csv.DictReader((TASK / 'evaluation_v2/JDSA_TIMELINE.csv').open(encoding='utf-8-sig')))
    aux = []
    for arm in ['SPLAT_JDSA', 'A5_SPLAT_JDSA', 'HI_GRID_JDSA', 'A5_HI_GRID_JDSA']:
        records = [r for r in timeline if r['arm'] == arm]
        aux.append(dict(arm=arm, events=len(records),
                        source_visits=sum(int(r['sources']) for r in records),
                        accepted_source_visits=sum(int(r['accepted']) for r in records),
                        rejected_source_visits=sum(int(r['rejected']) for r in records),
                        clamp_pixel_visits=sum(int(r['clamp_count']) for r in records),
                        maximum_small_system_condition=max(float(r['max_condition']) for r in records),
                        condition_scope='auxiliary scale/grid reduced system, not full native joint-BA condition'))
    write_csv(TASK / 'reports/JDSA_ACCEPTANCE_SUMMARY.csv', aux)
    endpoints = json.loads((TASK / 'outputs/BASE_002/ENDPOINT_CHECK.json').read_text())
    comparisons = endpoints['comparisons']
    assert comparisons and all(row['within_tolerance'] for row in comparisons)
    write_json(TASK / 'reports/FINAL_CHECK_COUNTS.json', dict(
        CPU_reliability=19, CPU_JDSA=13, CPU_offline_metric_known_answers=8,
        GPU_geometry_comparisons=12, real_state_endpoint_comparisons=len(comparisons),
        real_state_endpoint_tolerance=dict(atol=endpoints['atol'], rtol=endpoints['rtol']),
        real_state_endpoint_scope=endpoints['scope'],
        tests_do_not_establish_general_accuracy=True,
    ))
    print(json.dumps(dict(prior_files_checked=len(checked), resources=resources, auxiliary=aux,
                          endpoint_comparisons=len(comparisons)), indent=2))


if __name__ == '__main__':
    main()
