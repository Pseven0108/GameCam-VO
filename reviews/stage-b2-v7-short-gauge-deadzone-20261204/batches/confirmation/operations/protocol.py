"""Seed-43 B1d design and frozen launch configuration."""
import copy
from pathlib import Path

HERE=Path(__file__).resolve().parent
PARENT='M3D_FocalFix'
TOP50='ArmB1d_Top50_DeadzoneGauge'
SOFT_GENTLE='ArmB2v7_ShortUnitGauge_Consensus'
SOFT_PURE='ArmB1d_SoftPass1_PureNorm98'
HIST_C_NATIVE='ArmB1c_Norm98SafeCap_NativeFinal'
HIST_C_TOP25='ArmB1c_Confluence_Top25_7p12'
HIST_C_LITE='ArmB1c_Confluence_Top25_4p15Lite'
HIST_NORM='ArmB1b_InitNative_zAd_Norm98'
HIST_BUDGET='ArmB1b_InitNative_zAd_GammaBudget'
HIST_CONFLUENCE='ArmB1b_Confluence_GammaBudget_SafeP1'
SAFEP1='R2v4_M3D_SafeP1_Free12Gauge'
SOFT_ARMS=(SOFT_GENTLE,SOFT_PURE)
NEW_ARMS=(TOP50,*SOFT_ARMS)
HISTORICAL_ARMS=(HIST_NORM,HIST_BUDGET,HIST_CONFLUENCE,SAFEP1,HIST_C_NATIVE,HIST_C_TOP25,HIST_C_LITE)
SCHEDULES={TOP50:(7,12,.005), SOFT_GENTLE:(7,12,None), SOFT_PURE:(7,12,None)}
GAUGE_LOG_DEADZONE=.025
CLEAN_SHORT_GAUGE_LOG_DEADZONE=0.0
ARMS=(PARENT,)+NEW_ARMS
SEEDS=(43,)
SEQUENCES=('downtown1','downtown3','bonn_crowd','walking_xyz','walking_halfsphere','downtown2','downtown6','downtown7','sitting_static','train_004_01658-01721','train_010_00245-00308','train_031_00042-00105','train_034_00956-01019')
LONG=('downtown2','downtown6','downtown7')
TARGET=('downtown6','downtown7','downtown2','walking_halfsphere')
CANARY=('downtown1','downtown3','bonn_crowd','walking_xyz','sitting_static')
INIT_PHASES=('INITIALIZATION_FIRST_STAGE','INITIALIZATION_SECOND_STAGE')
ONLINE_PHASES=('FRONTEND_MAIN_LOOP_LOCAL_BA',)
PASSTHROUGH=INIT_PHASES+('UNMARKED','FINAL_GLOBAL_BA','TRAJECTORY_FILLER','ONLINE_GLOBAL_BA')
NORM_MIN_PIXELS=64
RANGE_Z0=3.
SEL_RANGE_Q50_MULTIPLIER=2.0
SEL_RANGE_FACTOR_FLOOR=0.45
SEL_NORM_QUANTILE=0.98
CLEAN_SHORT_BUDGET_TARGET=1.00
CLEAN_SHORT_BUDGET_MAX=1.00
CLEAN_SHORT_MIN_MULTIPLIER=1.00
USE_SHORT_UNIT_FIELD=True
SEL_BUDGET_TARGET=0.50
SEL_BUDGET_MAX=1.50
SEL_GAMMA_ABSOLUTE_CAP=0.010
SAT_RANGE_Q50_MULTIPLIER=2.5
SAT_RANGE_FACTOR_FLOOR=0.60
SAT_NORM_QUANTILE=0.80
SAT_STRENGTH_SAT_C=0.07
SAT_BUDGET_TARGET=1.25
SAT_BUDGET_MAX=1.75
SAT_GAMMA_ABSOLUTE_CAP=0.015
CONSISTENCY_MIN_KEYFRAMES=10
CONSISTENCY_MIN_PIXELS=32
CONSISTENCY_MAD_LO=0.045
CONSISTENCY_MAD_HI=0.060
CONSISTENCY_Z90_LO=8.0
CONSISTENCY_Z90_HI=12.0
CONSISTENCY_AGREE_LOG_THRESH=1.25
CADP_PATH='/root/rivermind-data/GAMECAM_TASK011B_20261127_AMP_NATIVE_R2/build_001/task011b_cadp_dr_c3414af6.so'
CADP_SHA256='23da805f13e8aed23576564f1d453e452414f1cbc03855b0e5f597b49d2a91bd'
INPUT_DATA='/root/rivermind-data/STAGE2C_STANDARD_ROBUSTNESS_20261202'
SCRATCH='/root/STAGE_B1D_FINAL_CONFLUENCE_20261203_scratch'
DATA='/root/rivermind-data/STAGE_B1D_FINAL_CONFLUENCE_20261203'
LOCAL_MIN_FREE=8*1024**3
ROOT_MIN_FREE=2*1024**3
DATA_MIN_FREE=2*1024**3

def run_name(seq,arm,seed,attempt='a01'):
    assert seq in SEQUENCES and arm in NEW_ARMS and seed in SEEDS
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
    return [(s,a,43) for s in SEQUENCES for a in NEW_ARMS]
