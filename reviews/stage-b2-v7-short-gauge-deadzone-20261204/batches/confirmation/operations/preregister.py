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
V4=OPS/'STAGE_B2_V4_CAUSAL_GATE_20261204'
V4_BATCH=V4/'batches/confirmation'
V6=OPS/'STAGE_B2_V6_SHORT_DAMPING_FIX_20261204'
V6A=V6/'batches/micro_a'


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
        ref=dict(sequence=row['sequence'],arm=row['arm'],seed=row['seed'],directory=str(folder),
                 files=files,source_seal_sha256=digest,historical_stage=stage.name)
        if row.get('bit_identical_v4'):
            ref.update(bit_identical_v4=True,source_arm=row['source_arm'],v4_reuse_receipt=row['v4_reuse_receipt'])
        out.append(ref)
        print('FROZEN_REFERENCE',stage.name,row['sequence'],row['seed'],row['arm'],flush=True)
    assert {(r['sequence'],r['seed'],r['arm']) for r in out}=={(s,z,a) for s,z in needed for a in arms}
    assert len(out)==len(needed)*len(arms)
    return out


def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    committed={
        BASE:PLAN['parent_B2'],
        OPS/'STAGE_B2_V5_CAUSAL_SIMPLEX_20261204':PLAN['parent_B2v5'],
        V4:PLAN['parent_B2v4'],
        V6:PLAN['parent_B2v6'],
    }
    for stage,commit in committed.items():
        record=read(stage/'review_delivery/PUBLICATION_RECEIPT.json')
        assert record['status']=='PUBLIC_VERIFIED' and record['commit']==commit
    assert sha(STANDARD/'score_stage2c.py')==PLAN['scorer_sha256']
    v4_seal=read(V4_BATCH/'PRE_MATRIX_SEAL.json')['files']
    v6a_seal=read(V6A/'PRE_MATRIX_SEAL.json')['files']
    immutable={n:sha(HERE/n) for n in (*IMMUTABLE_ALGORITHM,*PLAN['unchanged_v6_algorithm_files'])}
    assert {n:immutable[n] for n in IMMUTABLE_ALGORITHM}=={n:v4_seal[n] for n in IMMUTABLE_ALGORITHM}
    assert immutable=={n:v6a_seal[n] for n in immutable}
    assert all(sha(V6A/n)==digest for n,digest in immutable.items())
    protocol=(V6A/'protocol.py').read_text(encoding='utf-8').replace(
        PLAN['probe']['origin_arm'],CANDIDATE).replace('GAUGE_LOG_DEADZONE=.025',
        'GAUGE_LOG_DEADZONE=.025\nCLEAN_SHORT_GAUGE_LOG_DEADZONE=0.0')
    assert (HERE/'protocol.py').read_text(encoding='utf-8')==protocol
    for n in PLAN['algorithm_files']:
        assert sha(V4_BATCH/n)==v4_seal[n]

    def sources(path):
        source=path.read_text(encoding='utf-8')
        return {node.name:ast.get_source_segment(source,node) for node in ast.parse(source).body
                if isinstance(node,ast.FunctionDef)}

    for filename,names in {
        'ba_adapter.py':('clean_static','filter_reliable_anchors','masked_strength'),
        'online_prior.py':('adaptive_strength_dual','_row_quantile','_smoothstep','agreement_factors',
                           'causal_consistency_trust','blend_strength','slot_fields'),
        'b1_depth_adapter.py':('rng_snapshot','rng_restore','rng_equal'),
    }.items():
        before,after=sources(V4_BATCH/filename),sources(HERE/filename)
        assert all(before[n]==after[n] for n in names),filename
    assert sha(V6A/'ba_adapter.py')==v6a_seal['ba_adapter.py']
    v6_restore=sources(V6A/'ba_adapter.py')['restore_similarity']
    expected_restore=(v6_restore.replace('gauge_anchors, mask_cs):',
        'gauge_anchors, mask_cs, *, log_deadzone=GAUGE_LOG_DEADZONE):')
        .replace('abs(math.log(scale)) <= GAUGE_LOG_DEADZONE','abs(math.log(scale)) <= log_deadzone')
        .replace('gauge_log_deadzone=GAUGE_LOG_DEADZONE,',
                 'gauge_log_deadzone=log_deadzone, gauge_log_deadzone_base=GAUGE_LOG_DEADZONE,'))
    assert sources(HERE/'ba_adapter.py')['restore_similarity']==expected_restore
    v5=OPS/'STAGE_B2_V5_CAUSAL_SIMPLEX_20261204/batches/micro_a'
    frozen_v5=read(v5/'PRE_MATRIX_SEAL.json')['files']
    assert sha(v5/'online_prior.py')==frozen_v5['online_prior.py']
    v5_functions=sources(v5/'online_prior.py')
    new_functions=sources(HERE/'online_prior.py')
    for name in ('adaptive_strength_dual','causal_consistency_trust','simplex_weights','blend_budget_params'):
        assert v5_functions[name]==new_functions[name],name
    old=ast.parse(sources(V4_BATCH/'online_prior.py')['blended_slot_strength']).body[0].body
    new=ast.parse(new_functions['blended_slot_strength']).body[0].body
    assert [ast.dump(x) for x in old[:2]]==[ast.dump(x) for x in new[:2]]
    assert [ast.dump(x) for x in old[2:]]==[ast.dump(x) for x in new[2].body]

    def gate_constants(path):
        tree=ast.parse(path.read_text(encoding='utf-8'))
        return {n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                and isinstance(n.targets[0],ast.Name) and n.targets[0].id.startswith('CONSISTENCY_')}
    assert len(gate_constants(HERE/'protocol.py'))==7
    assert gate_constants(HERE/'protocol.py')==gate_constants(V4_BATCH/'protocol.py')

    input_seal=read(STANDARD/'PRE_GPU_CODE_SEAL.json')['files']
    for name in ('INPUTS_FROZEN.json','INPUT_PACKAGES.json'):
        assert sha(HERE/name)==input_seal[name]['sha256']
    algorithm=dict(external_arm=CANDIDATE,runtime_arm=RUNTIME_ARM,algorithm_files={
        **immutable, **{n:sha(HERE/n) for n in PLAN['algorithm_files']}},
        frozen_CADP_sha256=CADP_SHA256,baseline_v4_pre_matrix_sha256=sha(V4_BATCH/'PRE_MATRIX_SEAL.json'))
    new_refs=[]
    previous=None
    if REUSE_CASES:
        previous=HERE.parent/('micro_'+EXECUTION['arm'] if PHASE=='confirmation' else 'confirmation')
        previous_decision=read(previous/'scoring/PHASE_GATE.json')
        assert previous_decision['status']=='PASS' and previous_decision['candidate']==CANDIDATE
        assert previous_decision['pre_GT_seal_sha256']==sha(previous/'PRE_GT_SEAL.json')
        assert read(previous/'ALGORITHM_SNAPSHOT.json')==algorithm
        new_refs=references(previous,(CANDIDATE,),MICRO if PHASE=='confirmation' else REUSE_CASES)
        if PHASE=='confirmation':
            reuse_file=PIPELINE/'BIT_IDENTICAL_B2V4_REUSE_ADMISSION.json'
            assert sha(HERE/reuse_file.name)==sha(reuse_file)
            receipt=read(reuse_file)
            assert receipt['candidate']==CANDIDATE and receipt['status']=='AUDITED'
            assert receipt['winning_algorithm_sha256']=={n:sha(HERE/n) for n in PLAN['algorithm_files']}
            expected={(r['sequence'],r['seed']) for r in receipt['runs'] if r['admitted']}
            assert expected==set(V4_ADMITTED)
            original_arm=receipt['source_arm']
            for row in references(V4_BATCH,(original_arm,),V4_ADMITTED):
                row.update(arm=CANDIDATE,source_arm=original_arm,bit_identical_v4=True,
                           v4_reuse_receipt=sha(reuse_file))
                new_refs.append(row)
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
    write(HERE/'PREREGISTRATION.json',dict(stage='B2-v7 Short-Range Gauge Deadzone',phase=PHASE,batch=BATCH,arm=CANDIDATE,
        GT_before_complete_seal=False,cases=CASES,reused_candidate_cases=REUSE_CASES,
        new_GPU_runs=NEW_COUNT,history_count=HISTORY_COUNT,pairwise_support='PAIRWISE_INTERSECTION',
        algorithm=algorithm,seal_before_next_batch=True))
    (HERE/'TASK_SPEC.md').write_text(
        f'# Stage B2-v7 {PHASE}\n\n{CANDIDATE} has {NEW_COUNT} newly scheduled runs and '
        f'{len(new_refs)} reused candidate trajectories in this batch. The complete batch '
        'is sealed before scoring. The CADP extension, Free Pass 2 and Consensus gauge are frozen.\n',
        encoding='utf-8')
    print('PHASE_PREREGISTERED',BATCH,NEW_COUNT,HISTORY_COUNT,len(new_refs),flush=True)


if __name__=='__main__':
    main()
