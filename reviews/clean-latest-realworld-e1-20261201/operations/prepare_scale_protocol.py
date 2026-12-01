"""Freeze scale rules before running the new real-world scale diagnostics."""
import json,time
from input_adapter import HERE,sha,K_out,NATIVE
from clean_latest import THRESHOLD
from part2_scale import GEOM_PATH,PROTOCOL_PATH,SETTINGS

target=HERE/'PART2_SCALE_PREREGISTRATION.json'
if target.exists():raise RuntimeError('Protocol already frozen; do not overwrite')
value=dict(time_unix=time.time(),GT_used_for_fit=False,GT_used_for_thresholds=False,threshold=THRESHOLD,minimum_admitted_frames=5,observation_window=12,clean_history_capacity=80,first_event='SKIP',history_updates='LATEST_PER_TIMESTAMP_ONLY_FROM_ADMITTED_CLEAN_WINDOW',scale_output='CAUSAL_TRANSLATION_INCREMENTS_AT_TRUE_EMISSION_TIME',final_uniform_diagnostic='TERMINAL_CAUSAL_SCALE_OFFLINE_NOT_AN_ONLINE_TRAJECTORY',native_causal='UNAVAILABLE_NO_HISTORICAL_ONLINE_STATE',inference=dict(source='EXISTING_LOCAL_UNIDEPTHV2_CACHE_AND_WEIGHTS',batch=1,precision='FP32',resolution_level=0,explicit_K_out=True,new_model_downloads=0),K_out={s:K_out(s).tolist() for s in NATIVE},geometry_support=SETTINGS,half_split='RGB_TIMESTAMP_MIDPOINT_FULL_SEQUENCE_OR_OBSERVED_WINDOW',source_hashes={p.name:sha(p) for p in (GEOM_PATH,PROTOCOL_PATH,HERE/'clean_latest.py',HERE/'part2_scale.py',HERE/'score_part2.py')})
target.write_text(json.dumps(value,indent=2)+'\n');print('PREREGISTERED',sha(target))
