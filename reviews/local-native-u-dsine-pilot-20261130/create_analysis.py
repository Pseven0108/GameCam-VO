"""Adapt sealed metric formulas only, not any old experimental scores."""
from dsine_utils import *
s=(ROOT.parent/'GameCam-VO-U-DCS-PILOT-20261130/analyze_cpu.py').read_text(encoding='utf-8')
s=s.replace('dcs_utils','dsine_utils').replace('DCS_U','NORMAL_U').replace('DCS','NORMAL').replace('dcs_frozen_eval','normal_frozen_eval')
s=s.replace('all_48_complete','all_16_complete').replace('==48','==16').replace('both_wins>=2','both_wins>=1')
s=s.replace('full_three_seed_gate_evaluable','single_seed_gate_evaluable')
s=s.replace("    spatial_control=[r for r in windows", "    gates['ATE_improvement_vs_second_baseline_at_least3_percent']=bool(secondary) and float(np.mean([r['ATE_mean_paired_change_percent'] for r in secondary]))<=-3\n    gates['RPE15R_deterioration_at_most5_percent']=bool(primary) and float(np.mean([r['RPE15R_mean_paired_change_percent'] for r in primary]))<=5\n    spatial_control=[r for r in windows")
s=s.replace("Four known development windows; paired repeated executions are descriptive, not independent scenes or a significance test; no error-calibration or feedback-causality claim", "Four known development windows, seed43 only; baseline repetitions descriptive; no generalization, probability-calibration or feedback-causality claim")
(ROOT/'analyze_cpu.py').write_text(s,encoding='utf-8')
print('SCORER_CREATED')
