"""Route explicitly admitted case sets through the frozen GentleCap Consensus adapter."""
import json
from pathlib import Path

import protocol as algorithm
import stage2c_protocol as standard

HERE=Path(__file__).resolve().parent
EXECUTION=json.loads((HERE/'WORKFLOW_EXECUTION.json').read_text(encoding='utf-8'))
PLAN=json.loads((HERE/'B2V3_PROTOCOL.json').read_text(encoding='utf-8'))
PHASE=EXECUTION['phase']
VARIANT=EXECUTION['variant']
TASK=EXECUTION['task']
BATCH=EXECUTION['batch']
PARENT=algorithm.PARENT
SAFE=algorithm.SAFEP1
CANDIDATE=PLAN['candidate_arms'][VARIANT]['name']
RUNTIME_ARM=algorithm.SOFT_GENTLE
NEW_ARMS=(CANDIDATE,)
METHODS=(PARENT,SAFE,CANDIDATE)
SEEDS=standard.SEEDS
LONG=standard.LONG
CANARY=standard.CANARY
SENTINEL=tuple(map(tuple,PLAN['sentinel_cases']))
CONFIRM_NEW=tuple(map(tuple,PLAN['confirm_new_cases']))
ALL_CASES=tuple((s,z) for z in SEEDS for s in standard.SEQUENCES)
CASES={'sentinel':SENTINEL,'confirmation':SENTINEL+CONFIRM_NEW,'full':ALL_CASES}[PHASE]
REUSE_CASES={'sentinel':(),'confirmation':SENTINEL,'full':SENTINEL+CONFIRM_NEW}[PHASE]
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
HISTORY_COUNT=2*len(CASES)
TOTAL_COUNT=HISTORY_COUNT+CANDIDATE_COUNT
PROBE_SEQUENCE='train_004_01658-01721'
NEW_GPU_PROBE=PHASE=='sentinel' and VARIANT=='c'
IMMUTABLE_ALGORITHM=('ba_adapter.py','b1_depth_adapter.py','launch.py','observer.py',
    'final_telemetry.py','probe_contract.py','frozen_launcher.py','gt_guard.py','depth_video_native.py',
    'prior_adapter.py','task011b_controller.py','reliability.py')
assert PHASE in ('sentinel','confirmation','full') and VARIANT in ('c','d')
assert algorithm.RANGE_FACTOR_FLOOR==PLAN['candidate_arms'][VARIANT]['range_factor_floor']
assert algorithm.RANGE_Q50_MULTIPLIER==PLAN['candidate_arms'][VARIANT]['z_q50_multiplier']
assert algorithm.NORM_QUANTILE==PLAN['candidate_arms'][VARIANT]['norm_quantile']
assert algorithm.STRENGTH_SAT_C==PLAN['candidate_arms'][VARIANT]['strength_sat_c']
assert algorithm.GAMMA_ABSOLUTE_CAP==.010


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
