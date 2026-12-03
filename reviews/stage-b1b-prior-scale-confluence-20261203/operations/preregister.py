"""Record the complete comparison design and byte-verify reused outcomes without opening GT."""
import json
from pathlib import Path
import time

from control import HERE, write
from io_utils import sha
from protocol import *


def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    b1a = HERE.parent/'STAGE_B1_PRIOR_SCALE_20261203'
    stage2c = HERE.parent/'STAGE2C_STANDARD_ROBUSTNESS_20261202'
    references = []
    for folder, arms in [(b1a, (PARENT,RANGE_HISTORY)), (stage2c, (SAFEP1,))]:
        matrix = json.loads((folder/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
        seal_path = folder/'PRE_GT_SEAL.json'
        seal_digest = sha(seal_path)
        assert seal_digest == matrix['seal_sha256']
        expected = {row['path']:row for row in json.loads(seal_path.read_text(encoding='utf-8'))['files']}
        for row in matrix['runs']:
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
    assert len(references)==39 and len({(row['sequence'],row['arm']) for row in references})==39
    write(HERE/'HISTORICAL_REFERENCES.json',dict(
        runs=[row for row in references if row['arm']==PARENT],
        auxiliary=[row for row in references if row['arm']!=PARENT],
        reruns_required=[], GT_read=False, trajectory_content_read=False))
    previous = json.loads((b1a/'PREREGISTRATION.json').read_text(encoding='utf-8'))
    write(HERE/'PREREGISTRATION.json',dict(task=HERE.name, substage='B1b', seed=43, sequences=SEQUENCES,
        new_arms=NEW_ARMS, new_runs=39, parent_runs=13, historical_auxiliary_runs=26,
        online_phases=ONLINE_PHASES, native_phases=PASSTHROUGH,
        adaptive_distance=dict(quantile=.25,min_z0=3.,q25_multiplier=1.5,floor=.05,
                               no_valid_depth='z0=3; zero weights'),
        norm98=dict(domain='full-resolution native-valid pixels before low-resolution sampling',
                    min_valid_pixels=64,sparse_quantile_fallback=1.,minimum_divisor=.001),
        gamma_budget=dict(target=.80,minimum=1.,maximum=4.,mean_floor=1e-4,
            domain='positive original prior in current occupied video slots per args[3][:n]'),
        final={NORM:'native free 7+12',BUDGET:'native free 7+12',CONFLUENCE:SAFEP1},
        geometry_enable=False, U_W_changed=False, CUDA_recompile=False,
        support=['OWN_OUTPUT_SUPPORT','INTERSECTION_OF_ALL_FOUR_METHODS','INTERSECTION_OF_ALL_FIVE_METHODS',
                 'ORTHOGONAL_PARENT_BUDGET_SAFEP1_CONFLUENCE'],
        five_methods=[PARENT,RANGE_HISTORY,*NEW_ARMS],
        orthogonal_methods=[PARENT,BUDGET,SAFEP1,CONFLUENCE],
        gates=previous['gates'], 
        gate_support_clarification='Own plus common support of Parent and three new arms for the original 41 gates. Also report the same gates on five-method support.',
        additional_reporting=dict(real_in_pilot=9, full_Stage2C_real_set=12,
            real_final_full='Show lower-or-equal SE3 and <=1.05x Sim3 counts on the nine current real sequences, separately from fixed 41 checks.',
            canary='Report the existing 10 checks per metric across five sequences and two stages.',
            full_B2='Not part of this authorization. Document whether the pilot supports advancing.'),
        GT_before_seal=False, B2_started=False, time=time.time()))
    write(HERE/'POWER_POLICY_OVERRIDE.json',dict(policy='KEEP_REMOTE_ONLINE',shutdown=False,reboot=False,destroy_instance=False))
    write(HERE/'B1_FROZEN_SCORER_REFERENCE.json',dict(files={
        name:dict(path=str(b1a/name),sha256=sha(b1a/name))
        for name in ('score_b1.py','report_b1.py','scoring/HISTORICAL_METRIC_REPRODUCTION_CHECK.json')},
        historical_metric_math_reused=True, GT_read=False))
    (HERE/'TASK_SPEC.md').write_text(
        '# Stage B1b\n\nRun 39 new seed 43 trajectories on 13 frozen sequences. '
        'Reuse 13 parents and 26 reference outputs for the two common-support comparisons. '
        'Use the existing binary and frozen SafeP1 adapter. Evaluate after output sealing. '
        'Keep the RTX 3090 online after completion.\n',encoding='utf-8')


if __name__=='__main__':
    main()

