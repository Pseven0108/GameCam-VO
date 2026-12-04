"""Route explicitly admitted case sets through the frozen GentleCap Consensus adapter."""
import json
from pathlib import Path

import protocol as algorithm
import stage2c_protocol as standard

HERE=Path(__file__).resolve().parent
EXECUTION=json.loads((HERE/'WORKFLOW_EXECUTION.json').read_text(encoding='utf-8'))
PLAN=json.loads((HERE/'B2V4_PROTOCOL.json').read_text(encoding='utf-8'))
PHASE=EXECUTION['phase']
TASK=EXECUTION['task']
BATCH=PHASE
PARENT=algorithm.PARENT
SAFE=algorithm.SAFEP1
CANDIDATE=PLAN['candidate']
RUNTIME_ARM=algorithm.SOFT_GENTLE
NEW_ARMS=(CANDIDATE,)
METHODS=(PARENT,SAFE,CANDIDATE)
SEEDS=standard.SEEDS
LONG=standard.LONG
CANARY=standard.CANARY
SENTINEL=tuple(map(tuple,PLAN['sentinel']))
CONFIRM_NEW=tuple(map(tuple,PLAN['confirmation']))
ALL_CASES=tuple((s,z) for z in SEEDS for s in standard.SEQUENCES)
REUSE_CASES={'sentinel':(),'confirmation':SENTINEL,'full':SENTINEL+CONFIRM_NEW}[PHASE]
CASES={'sentinel':SENTINEL,'confirmation':SENTINEL+CONFIRM_NEW,'full':ALL_CASES}[PHASE]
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
PROBE_SEQUENCE=PLAN['gpu_contract']['sequence']
NEW_GPU_PROBE=PHASE=='sentinel'
IMMUTABLE_ALGORITHM=('launch.py','observer.py','final_telemetry.py','frozen_launcher.py','gt_guard.py',
    'depth_video_native.py','prior_adapter.py','task011b_controller.py','reliability.py')
assert CANDIDATE==RUNTIME_ARM and (len(SENTINEL),len(CONFIRM_NEW),len(ALL_CASES))==(10,10,48)
assert len(set(ALL_CASES))==48
assert len(set(SENTINEL+CONFIRM_NEW))==20
assert set(SENTINEL+CONFIRM_NEW)<set(ALL_CASES)
assert (algorithm.SEL_BUDGET_TARGET,algorithm.SEL_BUDGET_MAX,algorithm.SEL_GAMMA_ABSOLUTE_CAP)==(.50,1.50,.010)
assert (algorithm.SAT_BUDGET_TARGET,algorithm.SAT_BUDGET_MAX,algorithm.SAT_GAMMA_ABSOLUTE_CAP)==(1.25,1.75,.015)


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
