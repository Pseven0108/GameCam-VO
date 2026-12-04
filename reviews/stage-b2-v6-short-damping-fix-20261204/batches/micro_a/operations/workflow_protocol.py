"""Route explicitly admitted case sets through the frozen GentleCap Consensus adapter."""
import json
from pathlib import Path

import protocol as algorithm
import stage2c_protocol as standard

HERE=Path(__file__).resolve().parent
EXECUTION=json.loads((HERE/'WORKFLOW_EXECUTION.json').read_text(encoding='utf-8'))
PLAN=json.loads((HERE/'B2V6_PROTOCOL.json').read_text(encoding='utf-8'))
PHASE=EXECUTION['phase']
TASK=EXECUTION['task']
BATCH=EXECUTION['batch']
PARENT=algorithm.PARENT
SAFE=algorithm.SAFEP1
CANDIDATE=PLAN['arms'][EXECUTION['arm']]['name']
RUNTIME_ARM=algorithm.SOFT_GENTLE
NEW_ARMS=(CANDIDATE,)
METHODS=(PARENT,SAFE,CANDIDATE)
SEEDS=standard.SEEDS
LONG=standard.LONG
CANARY=standard.CANARY
MICRO=tuple(map(tuple,PLAN['micro_cases']))
V4_ELIGIBLE=tuple(map(tuple,PLAN['reusable_v4']))
FIXED_CONFIRM_NEW=tuple(map(tuple,PLAN['fixed_confirmation_new']))
ALL_CASES=tuple((s,z) for z in SEEDS for s in standard.SEQUENCES)
CONFIRM_CASES=MICRO+V4_ELIGIBLE+FIXED_CONFIRM_NEW
V4_ADMITTED=tuple(map(tuple,EXECUTION.get('admitted_v4',())))
REUSE_CASES={'micro':(),'confirmation':MICRO+V4_ADMITTED,'full':CONFIRM_CASES}[PHASE]
CASES={'micro':MICRO,'confirmation':CONFIRM_CASES,'full':ALL_CASES}[PHASE]
SEQUENCES=tuple(s for s in standard.SEQUENCES if any(seq==s for seq,_ in CASES))
SCRATCH='/root/'+TASK+'_scratch'
DATA='/root/rivermind-data/'+TASK
INPUT_DATA=algorithm.INPUT_DATA
LOCAL_MIN_FREE=algorithm.LOCAL_MIN_FREE
ROOT_MIN_FREE=algorithm.ROOT_MIN_FREE
DATA_MIN_FREE=algorithm.DATA_MIN_FREE
CADP_PATH=algorithm.CADP_PATH
CADP_SHA256=algorithm.CADP_SHA256
NEW_COUNT=len(CASES)-len(REUSE_CASES)
CANDIDATE_COUNT=len(CASES)
HISTORY_COUNT=2*CANDIDATE_COUNT
TOTAL_COUNT=HISTORY_COUNT+CANDIDATE_COUNT
PROBE_SEQUENCE=PLAN['probe']['sequence']
NEW_GPU_PROBE=BATCH=='micro_a'
IMMUTABLE_ALGORITHM=('launch.py','observer.py','final_telemetry.py','frozen_launcher.py',
    'gt_guard.py','depth_video_native.py','prior_adapter.py','task011b_controller.py','reliability.py')
assert CANDIDATE==RUNTIME_ARM and len(set(ALL_CASES))==48
assert len(MICRO)==3 and len(V4_ELIGIBLE)==11 and len(FIXED_CONFIRM_NEW)==9
assert len(set(CONFIRM_CASES))==23 and set(CONFIRM_CASES)<set(ALL_CASES)
assert set(V4_ADMITTED)<=set(V4_ELIGIBLE) and len(set(V4_ADMITTED))==len(V4_ADMITTED)
spec=PLAN['arms'][EXECUTION['arm']]
assert (algorithm.CLEAN_SHORT_BUDGET_TARGET,algorithm.CLEAN_SHORT_BUDGET_MAX,
        algorithm.CLEAN_SHORT_MIN_MULTIPLIER,algorithm.USE_SHORT_UNIT_FIELD)==(
            spec['short_target'],spec['short_max'],spec['short_min'],spec['unit_field'])


def run_name(seq,arm,seed,attempt='a01'):
    assert (seq,seed) in CASES and arm==CANDIDATE
    assert attempt.startswith('a') and attempt[1:].isdigit()
    return f'{seq}__{arm}__s{seed}_{attempt}'


def configure(meta,seed,run,base):
    cfg=standard.configure(meta,seed,run,base)
    cfg['data']['input_folder']=f"{SCRATCH}/inputs/{meta['sequence']}"
    return cfg


def matrix_order():
    return [(s,CANDIDATE,z) for s,z in CASES if (s,z) not in REUSE_CASES]
