"""Freeze the matrices, original files and historical comparisons before GPU work."""
import json
from pathlib import Path

from control import HERE, write
from io_utils import sha
from workflow_protocol import *

B1D = HERE.parent/'STAGE_B1D_FINAL_CONFLUENCE_20261203'
STAGE2C = HERE.parent/'STAGE2C_STANDARD_ROBUSTNESS_20261202'
B1E = HERE.parent/B1E_TASK


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def frozen_runs(stage, arms):
    matrix = read(stage/'MATRIX_COMPLETE.json')
    source = stage/'PRE_GT_SEAL.json'
    digest = sha(source)
    assert digest == matrix['seal_sha256']
    locked = {r['path']:r for r in read(source)['files']}
    references = []
    for row in matrix['runs']+matrix.get('auxiliary',[]):
        if row['arm'] not in arms:
            continue
        folder = Path(row['directory'])
        files = {}
        for p in sorted(folder.rglob('*')):
            if not p.is_file():
                continue
            record = locked[str(p.resolve())]
            assert p.stat().st_size==record['bytes'] and sha(p)==record['sha256'], p
            files[p.relative_to(folder).as_posix()] = {k:record[k] for k in ('bytes','sha256')}
        assert len(files)==row['files']
        references.append(dict(sequence=row['sequence'],arm=row['arm'],seed=row['seed'],
            directory=str(folder),files=files,source_seal_sha256=digest,historical_stage=stage.name))
        print('FROZEN_REFERENCE',row['sequence'],row['seed'],row['arm'],flush=True)
    return references


def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    old = read(B1D/'PRE_MATRIX_SEAL.json')['files']
    frozen = {name:sha(HERE/name) for name in IMMUTABLE_TRACKING}
    assert frozen=={name:old[name] for name in frozen}
    import ast
    def protected(path):
        return {node.name:ast.dump(node,include_attributes=False) for node in ast.parse(path.read_bytes()).body
                if isinstance(node,ast.FunctionDef) and node.name in ('clean_static','filter_reliable_anchors','masked_strength','install')}
    assert protected(HERE/'ba_adapter.py')==protected(B1D/'ba_adapter.py')
    algorithm = dict(immutable_tracking=frozen,final_adapter_sha256=sha(HERE/'ba_adapter.py'),
                     upstream_tracking_seal=sha(B1D/'PRE_MATRIX_SEAL.json'),kernel_sha256=CADP_SHA256,
                     external_arm=CANDIDATE,frozen_online_arm=RUNTIME_ARM)
    if B2:
        decision=read(B1E/'scoring/B2_ADMISSION.json')
        assert decision['status']=='PASS' and decision['practical_B2_admission']
        assert decision['pre_GT_seal_sha256']==sha(B1E/'PRE_GT_SEAL.json')
        assert decision['engineering_pass'] and decision['stage2c_passes']==54 and decision['bonn_online_pass']
        assert algorithm==read(B1E/'ALGORITHM_SNAPSHOT.json')
        previous=frozen_runs(B1E,(CANDIDATE,))
        historical=frozen_runs(STAGE2C,(PARENT,SAFE))
        assert len(previous)==13 and {(r['sequence'],r['seed']) for r in previous}=={(s,43) for s in frozen_protocol_sequences()}
        history_stage=STAGE2C
    else:
        previous=[]
        historical=frozen_runs(B1D,OLD_B1D_METHODS)
        history_stage=B1D
    assert len(historical)==HISTORY_COUNT
    assert {(r['sequence'],r['arm'],r['seed']) for r in historical}=={
        (s,a,z) for s in SEQUENCES for z in SEEDS for a in METHODS if a!=CANDIDATE}
    write(HERE/'ALGORITHM_SNAPSHOT.json',algorithm)
    write(HERE/'HISTORICAL_REFERENCES.json',dict(runs=historical,candidate_reuse=previous,GT_read=False))
    write(HERE/'FROZEN_SCORE_REFERENCES.json',dict(files={
        name:dict(path=str(history_stage/name),sha256=sha(history_stage/name))
        for name in ('scoring/ALL_TRAJECTORY_METRICS.csv','scoring/ALL_SUPPORTS_METRICS.csv',
                     'score_stage2c.py' if B2 else 'score_b1d.py')},GT_read=False))
    write(HERE/'POWER_POLICY_OVERRIDE.json',dict(policy='KEEP_REMOTE_ONLINE',shutdown=False,reboot=False,destroy_instance=False))
    write(HERE/'PREREGISTRATION.json',dict(phase=PHASE,task=TASK,sequences=SEQUENCES,seeds=SEEDS,
        candidate=CANDIDATE,online_arm=RUNTIME_ARM,methods=METHODS,new_GPU_runs=NEW_COUNT,
        candidate_reused=len(previous),history_runs=HISTORY_COUNT,algorithm=algorithm,
        consensus=dict(min_valid_each=64,log_disagreement=.05,scale_clamp=[.05,20.],
            top25='Frozen B1d Top25/Top50/CleanStatic selection intersected with finite Pass 1 disparity > 0.020',
            full_static='All CleanStatic pixels with finite positive post-Pass 2 disparity above 1e-4',
            insufficient_top25='Skip gauge when fewer than 64 Top25 pixels qualify',
            log_deadzone=.025),
        gamma_pass1=dict(target=.50,max_multiplier=1.5,gamma_cap=.010,mean_domain='Frozen CleanStatic strength_mean'),
        schedule=['7 CADP_DR_FINAL_PASS1','12 FROZEN_NATIVE'],
        B2_admission=dict(final_full_required='54/54',bonn_online_SE3_parent_ratio_max=1.05,
            bonn_online_Sim3_parent_ratio_max=1.05,coverage_required=1.,engineering_and_seals_required=True),
        GT_before_complete_seal=False))
    (HERE/'TASK_SPEC.md').write_text(
        f'# Stage {PHASE} · Consensus Gauge and GentleCap Final Pass 1\n\n'
        f'Run {NEW_COUNT} new trajectories and verify {CANDIDATE_COUNT} candidate trajectories on seed set {list(SEEDS)}. '
        f'Reuse {HISTORY_COUNT} frozen historical trajectories. Use the frozen B1d GentleCap frontend. '
        'The Stage B1e admission applies the user-specified 54 final-full checks and both Bonn online metrics. '
        'Keep the remote RTX 3090 online. Seal all run artifacts before the independent scorer.\n',encoding='utf-8')
    print('FROZEN_REGISTRATION',PHASE,len(historical),len(previous),NEW_COUNT,flush=True)


def frozen_protocol_sequences():
    from protocol import SEQUENCES
    return SEQUENCES


if __name__=='__main__':
    main()
