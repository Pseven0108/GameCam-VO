"""Record the complete comparison design and byte-verify reused outcomes without opening GT."""
import json
from pathlib import Path
import time

from control import HERE, write
from io_utils import sha
from protocol import *


def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    b1c = HERE.parent/'STAGE_B1C_CONFLUENCE_FIX_20261203'
    references = []
    for folder, arms in [(b1c, (PARENT,*HISTORICAL_ARMS))]:
        matrix = json.loads((folder/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
        seal_path = folder/'PRE_GT_SEAL.json'
        seal_digest = sha(seal_path)
        assert seal_digest == matrix['seal_sha256']
        expected = {row['path']:row for row in json.loads(seal_path.read_text(encoding='utf-8'))['files']}
        for row in matrix['runs']+matrix['auxiliary']:
            if row['sequence'] not in SEQUENCES or row['arm'] not in arms or row['seed']!=43:
                continue
            path = Path(row['directory'])
            files = {}
            for file in sorted(path.rglob('*')):
                if not file.is_file():
                    continue
                record = expected[str(file.resolve())]
                assert sha(file) == record['sha256'] and file.stat().st_size == record['bytes'], file
                files[file.relative_to(path).as_posix()] = {k:record[k] for k in ('sha256','bytes')}
            assert len(files)==row['files']
            references.append(dict(sequence=row['sequence'], arm=row['arm'], seed=43,
                directory=str(path), files=files, historical_seal_sha256=seal_digest, historical_stage=folder.name))
            print('FROZEN_REFERENCE',row['sequence'],row['arm'],flush=True)
    assert len(references)==104 and len({(row['sequence'],row['arm']) for row in references})==104
    write(HERE/'HISTORICAL_REFERENCES.json',dict(
        runs=[row for row in references if row['arm']==PARENT],
        auxiliary=[row for row in references if row['arm']!=PARENT],
        reruns_required=[], GT_read=False, trajectory_content_read=False))
    previous = json.loads((b1c/'PREREGISTRATION.json').read_text(encoding='utf-8'))
    write(HERE/'PREREGISTRATION.json',dict(task=HERE.name, substage='B1d', seed=43, sequences=SEQUENCES,
        new_arms=NEW_ARMS, new_runs=39, parent_runs=13, historical_auxiliary_runs=91,
        online_phases=ONLINE_PHASES, native_phases=PASSTHROUGH,
        adaptive_distance=dict(quantile=.25,min_z0=3.,q25_multiplier=1.5,floor=RANGE_FACTOR_FLOOR,
                               no_valid_depth='z0=3; zero weights'),
        norm98=dict(domain='full-resolution native-valid depth before native-grid sampling',
                    min_valid_pixels=64,sparse_quantile_fallback=1.,minimum_divisor=.001),
        gamma_budget=dict(target=BUDGET_TARGET, minimum=1., maximum=BUDGET_MAX, mean_floor=1e-4,
            absolute_cap=GAMMA_ABSOLUTE_CAP, pure_norm98_arm=SOFT_PURE, pure_multiplier=1.,
            domain='positive original prior in current occupied video slots per args[3][:n]'),
        final=SCHEDULES,
        final_filter=dict(base='frozen CleanStatic',min_frame_candidate_pixels=16,
            top25_fallback_min_sequence_pixels=256,top50_fallback_min_sequence_pixels=64,
            quantiles=[.75,.50],inclusive_cutoff=True,below_16='omitted until CleanStatic fallback',
            top50_pass1='top50 of CleanStatic, raw CleanStatic if fewer than 64 selected',
            soft_pass1='all CleanStatic with masked online strength, original gamma, frozen CADP',
            pass2='all arms native 12 calls with gamma 0 and metric depth disabled',
            gauge_mask='independent Top25 then Top50 then CleanStatic intersected with finite d_p1 > .020',
            gauge_min_valid=64, gauge_scale_clamp=[.05,20.], gauge_log_deadzone=GAUGE_LOG_DEADZONE),
        geometry_enable=False, U_W_changed=False, CUDA_recompile=False,
        support=['OWN_OUTPUT_SUPPORT','INTERSECTION_OF_ALL_FOUR_METHODS','INTERSECTION_OF_ALL_ELEVEN_METHODS'],
        eleven_methods=[PARENT,*HISTORICAL_ARMS,*NEW_ARMS],
        gates=previous['gates'],
        additional_reporting=dict(real_in_pilot=9,full_Stage2C_real_set=12,
            real_final_full='Stage2C pair gates, absolute caps, and seed43 proxies for the multiseed mean gates',
            historical_viper='Final-full B1d SE3 <= Stage 2C SafeP1 SE3 for Day004, Rain031, Snow034; also report the exact deficits',
            target_diagnostics='Report both scale and Sim3, and the s_restore and mask diagnostics where applicable.',
            B2_recommendation='Require 41/41, seed43 Stage2C final-full proxies and pair checks, and both stays and improvements in the focus checks. Use exact SafeP1 as the benchmark and report closeness. No gate waiver or automatic B2 launch.',
            focus=['Bonn online SE3 and Sim3 <= 1.05x Parent',
                'halfsphere final-full SE3 <= Parent', 'downtown3 final-full Sim3 <= 1.05x Parent',
                'downtown1/2/6/7 final-full SE3 <= best of B1c Top25 7+12 and 4+15',
                'Day/Rain/Snow final-full SE3 <= SafeP1 and lower than Parent']),
        GT_before_seal=False, B2_started=False, time=time.time()))
    write(HERE/'POWER_POLICY_OVERRIDE.json',dict(policy='KEEP_REMOTE_ONLINE',shutdown=False,reboot=False,destroy_instance=False))
    write(HERE/'B1_FROZEN_SCORER_REFERENCE.json',dict(files={
        name:dict(path=str(b1c/name),sha256=sha(b1c/name))
        for name in ('score_b1c.py','report_b1c.py','scoring/ALL_TRAJECTORY_METRICS.csv')},
        historical_metric_math_reused=True,GT_read=False))
    (HERE/'TASK_SPEC.md').write_text(
        '# Stage B1d\n\nRun 39 new seed-43 trajectories on 13 frozen sequences. '
        'Reuse 13 parent runs and 91 historical outputs for the eleven-method comparison. '
        'Compare Top50 native Final BA with Soft Pass 1 under GentleCap and PureNorm98. Use floor 0.05 and the independent Top25 gauge with a 0.025 log deadzone. '
        'Verify all three arms on GPU before the matrix. Evaluate after the output seal. '
        'Keep the RTX 3090 online. Report B2 eligibility and leave execution for a separate decision.\n',encoding='utf-8')



if __name__=='__main__':
    main()

