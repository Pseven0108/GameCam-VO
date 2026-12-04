"""Map the external candidate name to the immutable GentleCap tracking arm."""
import json
from pathlib import Path

import protocol as frozen
import stage2c_protocol as standard

HERE = Path(__file__).resolve().parent
EXECUTION = json.loads((HERE/'WORKFLOW_EXECUTION.json').read_text(encoding='utf-8'))
PHASE = EXECUTION['phase']
TASK = EXECUTION['task']
B2 = PHASE == 'B2'
B1E_TASK = 'STAGE_B1E_CONSENSUS_GAUGE_20261204'
B2_TASK = 'STAGE_B2_STANDARD_ROBUSTNESS_20261204'
assert TASK == (B2_TASK if B2 else B1E_TASK)
PARENT = frozen.PARENT
SAFE = frozen.SAFEP1
CANDIDATE = 'ArmB1e_SoftPass1_GentleCap_Consensus'
RUNTIME_ARM = frozen.SOFT_GENTLE
NEW_ARMS = (CANDIDATE,)
OLD_B1D_METHODS = (PARENT, *frozen.HISTORICAL_ARMS, *frozen.NEW_ARMS)
METHODS = (PARENT, SAFE, CANDIDATE) if B2 else (*OLD_B1D_METHODS, CANDIDATE)
SEQUENCES = standard.SEQUENCES if B2 else frozen.SEQUENCES
SEEDS = standard.SEEDS if B2 else frozen.SEEDS
LONG = standard.LONG if B2 else frozen.LONG
CANARY = standard.CANARY if B2 else frozen.CANARY
SCRATCH = '/root/' + TASK + '_scratch'
DATA = '/root/rivermind-data/' + TASK
INPUT_DATA = frozen.INPUT_DATA
ROOT_MIN_FREE, DATA_MIN_FREE, LOCAL_MIN_FREE = frozen.ROOT_MIN_FREE, frozen.DATA_MIN_FREE, frozen.LOCAL_MIN_FREE
CADP_PATH, CADP_SHA256 = frozen.CADP_PATH, frozen.CADP_SHA256
NEW_COUNT = 35 if B2 else 13
CANDIDATE_COUNT = 48 if B2 else 13
HISTORY_COUNT = 96 if B2 else 143
TOTAL_COUNT = HISTORY_COUNT + CANDIDATE_COUNT
IMMUTABLE_TRACKING = ('protocol.py','online_prior.py','b1_depth_adapter.py','launch.py','observer.py',
    'final_telemetry.py','probe_contract.py','frozen_launcher.py','gt_guard.py','depth_video_native.py',
    'prior_adapter.py','task011b_controller.py','reliability.py')

def run_name(seq,arm,seed,attempt='a01'):
    assert seq in SEQUENCES and arm == CANDIDATE and seed in SEEDS
    assert attempt.startswith('a') and attempt[1:].isdigit()
    return f'{seq}__{arm}__s{seed}_{attempt}'

def configure(meta,seed,run,base):
    build = standard.configure if B2 else frozen.configure
    cfg = build(meta,seed,run,base)
    cfg['data']['input_folder'] = f"{SCRATCH}/inputs/{meta['sequence']}"
    return cfg

def matrix_order():
    return [(seq,CANDIDATE,seed) for seed in SEEDS for seq in SEQUENCES
            if not (B2 and seed==43 and seq in frozen.SEQUENCES)]
