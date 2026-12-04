"""Stage 2C orchestration constants; no imports initialize CUDA or read GT."""
import copy
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
PARENT='M3D_FocalFix'
CANDIDATE='R2v4_M3D_SafeP1_Free12Gauge'
ARMS=(PARENT,CANDIDATE)
SEEDS=(43,44,45)
CANARY=('downtown1','downtown3','bonn_crowd','walking_xyz',
        'train_004_01658-01721','train_010_00245-00308',
        'train_031_00042-00105','train_034_00956-01019')
NEW=('bonn_balloon','sitting_static','walking_halfsphere',
     'downtown2','downtown4','downtown5','downtown6','downtown7')
SEQUENCES=CANARY+NEW
LONG=('downtown2','downtown4','downtown5','downtown6','downtown7')
SCRATCH='/root/STAGE2C_STANDARD_ROBUSTNESS_20261202_scratch'
DATA='/root/rivermind-data/STAGE2C_STANDARD_ROBUSTNESS_20261202'
LOCAL_MIN_FREE=40*1024**3
ROOT_MIN_FREE=2*1024**3
DATA_MIN_FREE=2*1024**3

def run_name(seq,arm,seed,attempt='a01'):
    assert seq in SEQUENCES and arm in ARMS and seed in SEEDS
    assert attempt.startswith('a') and attempt[1:].isdigit()
    return f'{seq}__{arm}__s{seed}_{attempt}'

def configure(meta,seed,run,base):
    assert seed in SEEDS
    cfg=copy.deepcopy(meta['config']);cfg.pop('inherit_from',None)
    cfg.update(stride=1,max_frames=-1,setup_seed=seed,device='cuda:0',
        fast_mode=True,debug=False,gui=False,droidvis=False,save_gt_poses=False)
    seq=meta['sequence']
    expected_buffer=900 if seq in LONG else (96 if seq.startswith('train_') else 560)
    assert cfg['tracking']['buffer']==expected_buffer
    expected_gamma=.01 if seq.startswith(('downtown','train_')) else .001
    assert cfg['tracking']['uncertainty_params']['gamma_depth']==expected_gamma
    cfg['data'].update(input_folder=f'{SCRATCH}/inputs/{seq}',output=str(run/'outputs'))
    cfg['mono_prior'].update(save_depth=False,save_feature=False)
    cfg['mapping'].update(enable=False,online_plotting=False,eval_before_final_ba=False)
    cfg['tracking']['uncertainty_params']['visualize']=False
    cfg['tracking']['pretrained']=str(base/'droid.pth')
    return cfg

def seed_env(seed):
    assert seed in SEEDS
    return {'PYTHONHASHSEED':str(seed),'GAMECAM_SINGLE_PROCESS_TRACKING':'1'}

def matrix_order():
    order=[('downtown2',a,43) for a in ARMS]+[('sitting_static',PARENT,43)]
    order += [(s,a,43) for s in NEW for a in ARMS]
    order += [(s,a,z) for z in (44,45) for s in SEQUENCES for a in ARMS]
    return list(dict.fromkeys(order))
