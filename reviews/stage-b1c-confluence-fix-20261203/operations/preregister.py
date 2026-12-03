"""Record the complete comparison design and byte-verify reused outcomes without opening GT."""
import json
from pathlib import Path
import time

from control import HERE, write
from io_utils import sha
from protocol import *


def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    b1b = HERE.parent/'STAGE_B1B_PRIOR_SCALE_CONFLUENCE_20261203'
    references = []
    for folder, arms in [(b1b, (PARENT,*HISTORICAL_ARMS))]:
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
    assert len(references)==65 and len({(row['sequence'],row['arm']) for row in references})==65
    write(HERE/'HISTORICAL_REFERENCES.json',dict(
        runs=[row for row in references if row['arm']==PARENT],
        auxiliary=[row for row in references if row['arm']!=PARENT],
        reruns_required=[], GT_read=False, trajectory_content_read=False))
    previous = json.loads((b1b/'PREREGISTRATION.json').read_text(encoding='utf-8'))
    write(HERE/'PREREGISTRATION.json',dict(task=HERE.name, substage='B1c', seed=43, sequences=SEQUENCES,
        new_arms=NEW_ARMS, new_runs=39, parent_runs=13, historical_auxiliary_runs=52,
        online_phases=ONLINE_PHASES, native_phases=PASSTHROUGH,
        adaptive_distance=dict(quantile=.25,min_z0=3.,q25_multiplier=1.5,floor=.12,
                               no_valid_depth='z0=3; zero weights'),
        norm98=dict(domain='full-resolution native-valid depth before native-grid sampling',
                    min_valid_pixels=64,sparse_quantile_fallback=1.,minimum_divisor=.001),
        gamma_budget=dict(target=.60,minimum=1.,maximum=2.,mean_floor=1e-4,absolute_cap=.010,
            domain='positive original prior in current occupied video slots per args[3][:n]'),
        final=SCHEDULES,
        final_filter=dict(base='frozen CleanStatic',min_frame_candidate_pixels=16,
            top25_fallback_min_sequence_pixels=256,top50_fallback_min_sequence_pixels=64,
            quantiles=[.75,.50],inclusive_cutoff=True,below_16='omitted until CleanStatic fallback',
            gauge_mask='filtered Pass 1 mask intersected with finite d_p1 > .020'),
        geometry_enable=False, U_W_changed=False, CUDA_recompile=False,
        support=['OWN_OUTPUT_SUPPORT','INTERSECTION_OF_ALL_FOUR_METHODS','INTERSECTION_OF_ALL_EIGHT_METHODS'],
        eight_methods=[PARENT,*HISTORICAL_ARMS,*NEW_ARMS],
        gates=previous['gates'],
        additional_reporting=dict(real_in_pilot=9,full_Stage2C_real_set=12,
            real_final_full='SE3 <= Parent and Sim3 <= 1.05 * Parent, shown separately for nine real sequences',
            historical_viper='Final-full B1c SE3 <= Stage 2C SafeP1 SE3 for Day004, Rain031, Snow034',
            target_diagnostics='Report both scale and Sim3, and the s_restore and mask diagnostics where applicable.',
            B2_recommendation='Evaluate original 41 gates and the three SafeP1 VIPER comparators. Flag any sole real threshold overrun at or below 0.001 m for explanation with independent evidence. No automatic waiver or B2 launch.'),
        GT_before_seal=False, B2_started=False, time=time.time()))
    write(HERE/'POWER_POLICY_OVERRIDE.json',dict(policy='KEEP_REMOTE_ONLINE',shutdown=False,reboot=False,destroy_instance=False))
    write(HERE/'B1_FROZEN_SCORER_REFERENCE.json',dict(files={
        name:dict(path=str(b1b/name),sha256=sha(b1b/name))
        for name in ('score_b1b.py','report_b1b.py','scoring/HISTORICAL_METRIC_REPRODUCTION_CHECK.json')},
        historical_metric_math_reused=True,GT_read=False))
    (HERE/'TASK_SPEC.md').write_text(
        '# Stage B1c\n\nRun 39 new seed-43 trajectories on 13 frozen sequences. '
        'Reuse 13 parent runs and 52 historical outputs for the eight-method comparison. '
        'All arms use the same Norm98SafeCap online behavior. Compare native Final BA, Top25 7+12 and Top25 4+15. '
        'Verify both Final BA schedules on GPU before the matrix. Evaluate after the output seal. '
        'Keep the RTX 3090 online. Report B2 eligibility and leave execution for a separate decision.\n',encoding='utf-8')



if __name__=='__main__':
    main()

