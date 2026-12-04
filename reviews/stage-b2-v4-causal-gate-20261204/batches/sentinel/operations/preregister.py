"""Rehash the parent references and only the candidate cases admitted for reuse."""
import ast
import json
from pathlib import Path

from control import HERE,write
from io_utils import sha
from workflow_protocol import *

PIPELINE=HERE.parents[1]
OPS=PIPELINE.parent
BASE=OPS/'STAGE_B2_STANDARD_ROBUSTNESS_20261204'
STANDARD=OPS/'STAGE2C_STANDARD_ROBUSTNESS_20261202'
PRIOR=OPS/'STAGE_B2_V2_20261204'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def references(stage,arms,cases=None):
    matrix=read(stage/'MATRIX_COMPLETE.json')
    seal_path=stage/'PRE_GT_SEAL.json'
    digest=sha(seal_path)
    assert digest==matrix['seal_sha256']
    locked={r['path']:r for r in read(seal_path)['files']}
    needed=set(CASES if cases is None else cases)
    out=[]
    for row in matrix['runs']:
        if row['arm'] not in arms or (row['sequence'],row['seed']) not in needed:
            continue
        folder=Path(row['directory'])
        files={}
        for p in sorted(folder.rglob('*')):
            if not p.is_file():
                continue
            record=locked[str(p.resolve())]
            assert p.stat().st_size==record['bytes'] and sha(p)==record['sha256'],p
            files[p.relative_to(folder).as_posix()]={k:record[k] for k in ('bytes','sha256')}
        assert len(files)==row['files']
        out.append(dict(sequence=row['sequence'],arm=row['arm'],seed=row['seed'],directory=str(folder),
                        files=files,source_seal_sha256=digest,historical_stage=stage.name))
        print('FROZEN_REFERENCE',stage.name,row['sequence'],row['seed'],row['arm'],flush=True)
    assert {(r['sequence'],r['seed'],r['arm']) for r in out}=={(s,z,a) for s,z in needed for a in arms}
    assert len(out)==len(needed)*len(arms)
    return out


def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    committed={
        BASE:PLAN['endpoint_commit_B2'],
        PRIOR:PLAN['endpoint_commit_B2v2'],
        OPS/'STAGE_B2_V3_20261204':PLAN['endpoint_commit_B2v3'],
        OPS/'STAGE_B2_PHASE1D_PHYSICS_20261204':PLAN['parent_commit'],
    }
    for stage,commit in committed.items():
        record=read(stage/'review_delivery/PUBLICATION_RECEIPT.json')
        assert record['status']=='PUBLIC_VERIFIED' and record['commit']==commit
    assert sha(STANDARD/'score_stage2c.py')==PLAN['score_stage2c_sha256']

    def functions(path):
        tree=ast.parse(path.read_text(encoding='utf-8'))
        return {node.name:ast.dump(node) for node in tree.body if isinstance(node,ast.FunctionDef)}

    for filename,names in {
        'ba_adapter.py':('clean_static','filter_reliable_anchors','masked_strength','restore_similarity'),
        'b1_depth_adapter.py':('rng_snapshot','rng_restore','rng_equal'),
    }.items():
        before,after=functions(BASE/filename),functions(HERE/filename)
        assert all(before[n]==after[n] for n in names),filename
    frozen=read(BASE/'PRE_MATRIX_SEAL.json')['files']
    immutable={n:sha(HERE/n) for n in IMMUTABLE_ALGORITHM}
    assert immutable=={n:frozen[n] for n in immutable}
    input_seal=read(STANDARD/'PRE_GPU_CODE_SEAL.json')['files']
    for name in ('INPUTS_FROZEN.json','INPUT_PACKAGES.json'):
        assert sha(HERE/name)==input_seal[name]['sha256']
    algorithm=dict(external_arm=CANDIDATE,runtime_arm=RUNTIME_ARM,algorithm_files={
        **immutable, **{n:sha(HERE/n) for n in PLAN['provenance']['algorithm_files']}},
        frozen_CADP_sha256=CADP_SHA256,base_B2_pre_matrix_sha256=sha(BASE/'PRE_MATRIX_SEAL.json'))
    new_refs=[]
    previous=None
    if REUSE_CASES:
        previous_name='sentinel' if PHASE=='confirmation' else 'confirmation'
        previous=HERE.parent/previous_name
        previous_decision=read(previous/'scoring/PHASE_GATE.json')
        assert previous_decision['status']=='PASS' and previous_decision['candidate']==CANDIDATE
        assert previous_decision['pre_GT_seal_sha256']==sha(previous/'PRE_GT_SEAL.json')
        assert read(previous/'ALGORITHM_SNAPSHOT.json')==algorithm
        new_refs=references(previous,(CANDIDATE,),REUSE_CASES)
        assert len(new_refs)==len(REUSE_CASES)
    history=references(STANDARD,(PARENT,SAFE))
    write(HERE/'ALGORITHM_SNAPSHOT.json',algorithm)
    write(HERE/'HISTORICAL_REFERENCES.json',dict(runs=history,candidate_reuse=new_refs,GT_read=False))
    write(HERE/'PHASE1_REUSE_ADMISSION.json',dict(status='PASS',count=len(new_refs),cases=REUSE_CASES,
        previous_batch=previous.name if previous else None,algorithm=algorithm,
        previous_seal_sha256=sha(previous/'PRE_GT_SEAL.json') if previous else None))
    frozen_files={
        name:dict(path=str(STANDARD/name),sha256=sha(STANDARD/name))
        for name in ('scoring/ALL_TRAJECTORY_METRICS.csv','scoring/ALL_SUPPORTS_METRICS.csv','score_stage2c.py')}
    if PHASE=='full':
        for name in ('scoring/FINAL_FULL_HISTORICAL_COMPARISONS.csv','scoring/STAGE2C_FINAL_FULL_CHECKLIST.csv'):
            frozen_files['B2/'+name]=dict(path=str(BASE/name),sha256=sha(BASE/name))
    write(HERE/'FROZEN_SCORE_REFERENCES.json',dict(files=frozen_files,GT_read=False))
    write(HERE/'POWER_POLICY_OVERRIDE.json',dict(policy='KEEP_REMOTE_ONLINE',shutdown=False,reboot=False,destroy_instance=False))
    write(HERE/'PREREGISTRATION.json',dict(stage='B2-v4 Causal Agree Gate',phase=PHASE,batch=BATCH,arm=CANDIDATE,
        GT_before_complete_seal=False,cases=CASES,reused_candidate_cases=REUSE_CASES,
        new_GPU_runs=NEW_COUNT,history_count=HISTORY_COUNT,pairwise_support='PAIRWISE_INTERSECTION',
        algorithm=algorithm,seal_before_next_batch=True))
    (HERE/'TASK_SPEC.md').write_text(
        f'# Stage B2-v4 {PHASE}\n\n{CANDIDATE} has {NEW_COUNT} newly scheduled runs and '
        f'{len(new_refs)} reused candidate trajectories in this batch. The complete batch '
        'is sealed before scoring. The CADP extension, Free Pass 2 and Consensus gauge are frozen.\n',
        encoding='utf-8')
    print('PHASE_PREREGISTERED',BATCH,NEW_COUNT,HISTORY_COUNT,len(new_refs),flush=True)


if __name__=='__main__':
    main()
