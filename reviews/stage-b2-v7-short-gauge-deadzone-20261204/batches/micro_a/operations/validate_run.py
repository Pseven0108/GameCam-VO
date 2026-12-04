"""GT-free audit of prior-only online intervention and phase-isolated Final BA dispatch."""
import hashlib
import json
import math
import numpy as np
from protocol import *
from workflow_protocol import CANDIDATE
def rows(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]

def validate_gate(row, expected_k, base, mean):
 tau=row['consistency_tau']
 k=row['consistency_confirmed_kf']
 n_mad,n_z90=(row['consistency_valid_kf_mad'],row['consistency_valid_kf_z90'])
 assert k==expected_k and 0<=n_mad<=k and 0<=n_z90<=k
 assert row['consistency_warmup']==(min(n_mad,n_z90)<10)
 rho,z90=row['consistency_rho'],row['consistency_z90']
 if row['consistency_warmup']:
  assert rho is None and z90 is None and tau==0.
  assert row['consistency_tau_agree']==row['consistency_tau_range']==0.
 else:
  assert math.isfinite(rho) and 0.<=rho<=1.25
  assert math.isfinite(z90) and .199999<=z90<=50.00001
  def smooth(x):
   t=min(max(x,0.),1.)
   return t*t*(3.-2.*t)
  agreement=1.-smooth((rho-.045)/(.060-.045))
  depth=smooth((z90-8.)/(12.-8.))
  assert row['consistency_tau_agree']==agreement and row['consistency_tau_range']==depth
  assert tau==agreement*depth and 0.<=tau<=1.
 assert math.isfinite(mean) and 0.<=mean<=1.
 agree,depth=(row['consistency_tau_agree'],row['consistency_tau_range'])
 conflict,short,long=1.-agree,agree*(1.-depth),tau
 assert math.isclose(conflict+short+long,1.,abs_tol=1e-15,rel_tol=0.)
 assert (row['w_conflict'],row['w_short'],row['w_long'])==(conflict,short,long)
 if depth==1. or agree==0.:
  target=(1.-tau)*.50+tau*1.25
  limit=(1.-tau)*1.50+tau*1.75
 else:
  target=conflict*.50+short*CLEAN_SHORT_BUDGET_TARGET+long*1.25
  limit=conflict*1.50+short*CLEAN_SHORT_BUDGET_MAX+long*1.75
 cap=(1.-tau)*.010+tau*.015
 assert row['budget_target_eff']==target and row['budget_max_eff']==limit and row['gamma_cap_eff']==cap
 floor=1. if CLEAN_SHORT_MIN_MULTIPLIER==1. or depth==1. or agree==0. else (1.-short)*1.+short*CLEAN_SHORT_MIN_MULTIPLIER
 assert row['min_budget_multiplier_eff']==floor
 return min(base*min(max(target/max(mean,1e-4),floor),limit),max(base,cap))


def validate(run,meta):
 tel=run/'telemetry';scene=run/'outputs'/meta['config']['scene']
 seeds=rows(tel/'SEED_CONFIG_RECEIPT.jsonl');assert len(seeds)==1
 assert seeds[0]['setup_seed']==meta['seed'] and seeds[0]['PYTHONHASHSEED']==str(meta['seed'])
 assert seeds[0]['tracking_buffer']==meta['config']['tracking']['buffer'] and seeds[0]['single_process_tracking']
 base=meta['config']['tracking']['uncertainty_params']['gamma_depth']
 calls=[x for x in rows(tel/'BA_CALLS.jsonl') if 'call' in x]
 assert meta['arm']==CANDIDATE
 first_steps,free_steps,anchor_limit=SCHEDULES[SOFT_GENTLE]
 soft=True
 stats=rows(tel/'ROUTE2_FILTER_STATS.jsonl')
 assert [x['event'] for x in stats]==['FINAL_ENTER','FREE_PASS_ENTER','FINAL_EXIT','FINAL_RESTORED']
 entered,_,exited,restored=stats
 assert len(calls)==19 and [x['final_pass'] for x in calls]==[1]*first_steps+[2]*free_steps
 assert [x['call'] for x in calls]==list(range(19))
 gamma1=validate_gate(entered,entered['n'],base,entered['strength_mean'])
 assert all(exited[key]==entered[key] for key in entered if key.startswith(('consistency_','budget_','gamma_cap_eff','min_budget_multiplier_eff','w_')))
 assert validate_gate(exited,entered['n'],base,exited['strength_mean'])==gamma1
 for x in calls:
  anchored=x['final_pass']==1
  assert x['phase']=='FINAL_GLOBAL_BA' and x['metric_depth_reg']==anchored
  assert x['gamma_depth_effective']==(gamma1 if anchored else 0.) and x['gamma_depth_base']==base
  assert x['gamma_prior_effective']==x['gamma_prior_base'] and x['alpha_prior']==1.
  assert x['enable_udba'] and not x['enable_update_uncer'] and not x['motion_only']
  assert x['prior_buffer']==('mono_disps' if anchored else 'zeros') and not x['native_entry_points_replaced']
  if anchored and soft:
   assert x['dispatch']=='CADP_DR_FINAL_PASS1' and x['dispatch_evidence']=='frozen_CADP_DR_actual_call'
   assert x['gamma_pass1_multiplier']==gamma1/base
   assert x['finite_updates'] and x['arguments_forwarded'] and x['strength_bounded']
   assert x['strength_zero_outside_clean_static'] and not x['geometry_enable']
   assert x['gamma_data']==meta['config']['tracking']['uncertainty_params']['gamma_data']
  else:
   assert x['dispatch']=='FROZEN_NATIVE' and x['dispatch_evidence']=='frozen_native_AST_and_C_call'
 phases={x['phase'] for x in rows(tel/'NATIVE_PHASE_EVENTS.jsonl')}
 assert set(ONLINE_PHASES+INIT_PHASES)|{'TRAJECTORY_FILLER'}<=phases
 identities=rows(tel/'ENTRY_POINT_IDENTITY.jsonl')
 assert [x['event'] for x in identities]==['BEFORE_RUN','AFTER_RUN']
 assert all(x['DepthVideo_ba_replaced'] and not x['droid_backends_ba_replaced'] for x in identities)
 assert identities[-1]['profiler_restored']
 k=rows(tel/'INPUT_K.jsonl');d=rows(tel/'DEPTH_PREDICTIONS.jsonl')
 assert len(k)==meta['frames'] and d and all(x['shape']==meta['hw'] and x['native_depth_unchanged'] for x in d)
 assert entered['pass1_steps']==first_steps and entered['pass2_calls']==[free_steps]
 assert entered['gamma_depth_pass1']==gamma1 and entered['agree_log_thresh']==1.25
 raw=entered['pass1_px_cs_raw'];kept=entered['pass1_px_kept'];mode=entered['filter_mode']
 assert 0<=entered['strength_positive_px']<=kept<=raw
 assert entered['strength_mask_bounded'] and entered['strength_zero_outside_clean_static']
 assert 0<=entered['pass1_unit_strength_pixels']<=kept
 if USE_SHORT_UNIT_FIELD and entered['w_short']==1.:
  assert entered['pass1_unit_strength_pixels']==kept
  assert gamma1==base
 if soft:
  assert mode=='clean_static_soft' and kept==raw
 elif mode=='top50':
  assert kept==entered['pass1_px_top50']>=64
 else:
  assert mode=='cs_raw_fallback' and entered['pass1_px_top50']<64 and kept==raw
 assert 0<=entered['gauge_anchor_px']<=raw
 gauge_mode=entered['gauge_filter_mode']
 if gauge_mode=='top25':
  assert entered['gauge_anchor_px']==entered['gauge_top25_px']>=256
  assert entered['gauge_top50_px'] is None
 elif gauge_mode=='top50':
  assert entered['gauge_top25_px']<256 and entered['gauge_anchor_px']==entered['gauge_top50_px']>=64
 else:
  assert gauge_mode=='cs_raw_fallback' and entered['gauge_top25_px']<256 and entered['gauge_top50_px']<64
  assert entered['gauge_anchor_px']==raw
 assert math.isfinite(exited['final_over_pre_median_ratio']) and exited['actual_kernel_calls']==19
 gauge,=[x for x in rows(tel/'BA_CALLS.jsonl') if x.get('event')=='GAUGE_RESTORE']
 assert gauge['gauge_anchor_mask']=='INDEPENDENT_TOP25_CLEAN_STATIC'
 assert gauge['gauge_filter_mode']==gauge_mode and gauge['pass1_px_kept']==kept
 assert 0<=gauge['gauge_t25_valid_pixels']<=gauge['gauge_anchor_px']==entered['gauge_anchor_px']
 assert 0<=gauge['gauge_cs_valid_pixels']<=raw
 assert gauge['gauge_consensus_log_limit']==.05
 has_both=gauge['gauge_t25_valid_pixels']>=64 and gauge['gauge_cs_valid_pixels']>=64
 disagreement=abs(math.log(gauge['s_t25']/gauge['s_cs'])) if has_both else None
 assert gauge['gauge_abs_log_disagreement']==disagreement
 fallback=has_both and disagreement>.05
 assert gauge['gauge_selection_source']==('clean_static_consensus_fallback' if fallback else 'top25')
 assert gauge['gauge_valid_pixels']==gauge['gauge_cs_valid_pixels' if fallback else 'gauge_t25_valid_pixels']
 assert gauge['s_restore_raw']==gauge['s_cs_raw' if fallback else 's_t25_raw']
 short=entered['w_short']
 deadzone=GAUGE_LOG_DEADZONE if short==0. else (
     (1.-short)*GAUGE_LOG_DEADZONE+short*CLEAN_SHORT_GAUGE_LOG_DEADZONE)
 assert .04999999<=gauge['s_restore']<=20.
 assert gauge['gauge_log_deadzone']==exited['gauge_log_deadzone']==deadzone
 assert gauge['gauge_log_deadzone_base']==exited['gauge_log_deadzone_base']==GAUGE_LOG_DEADZONE
 assert gauge['final_w_short']==short
 if gauge['gauge_valid_pixels']>=64:
  estimated=min(max(gauge['s_restore_raw'],.05),20.)
  assert math.isclose(gauge['s_restore'],estimated,rel_tol=1e-6)
  skip=abs(math.log(gauge['s_restore']))<=deadzone
  assert gauge['deadzone_skipped']==skip and gauge['gauge_applied']==(not skip)
  assert gauge['applied_scale']==(1. if skip else gauge['s_restore'])
 else:
  assert gauge['s_restore_raw'] is None and gauge['s_restore']==gauge['applied_scale']==1.
  assert not gauge['deadzone_skipped'] and not gauge['gauge_applied']
 assert gauge['wall_time']<restored['wall_time']<min(x['wall_time'] for x in rows(tel/'STORAGE_RECEIPT.jsonl'))
 assert all(restored[k] for k in ('profiler_restored','prior_storage_restored','prior_values_restored',
     'native_binding_restored','DepthVideo_ba_restored','soft_context_restored'))
 assert restored['gamma_depth']==base and restored['metric_depth_reg'] and not restored['native_entry_points_replaced']
 receipt=json.loads((tel/'OBSERVER_RECEIPT.json').read_text());assert receipt['online_solver_hooks_installed']
 online=rows(tel/'ONLINE_BA_CALLS.jsonl')
 assert online and all(x['intervention'] and x['dispatch']=='CADP_DR' and not x['motion_only'] for x in online)
 assert {x['phase'] for x in online}==set(ONLINE_PHASES)
 params=meta['config']['tracking']['uncertainty_params']
 previous=None
 for x in online:
  slots=x['keyframe_input_indices']
  assert x['consistency_refreshed']==(slots!=previous)
  if slots==previous:
   assert x['consistency_gate_seconds']==0.
  assert x['consistency_gate_seconds']>=0. and math.isfinite(x['consistency_gate_seconds'])
  previous=slots
  assert x['gamma_depth']==base and x['gamma_prior']==params['gamma_prior'] and x['gamma_data']==params['gamma_data']
  assert not x['geometry_enable'] and x['original_U_and_geometric_weights_forwarded']
  assert 0<=x['min_strength_valid']<=x['max_strength_valid']<=1
  expected=validate_gate(x,max(len(slots)-1,0),base,x['mean_strength_valid'])
  assert x['gamma_depth_base']==base and x['k_budget']==expected/base and x['gamma_depth_effective']==expected
  if USE_SHORT_UNIT_FIELD and x['w_short']==1.:
   # Positive disparities above 1e6 can only come from native depths at or below 1e-6.
   # The stored binary domain defines whether such pixels receive a unit strength.
   assert expected==base
 passes=rows(tel/'ONLINE_PASSTHROUGH.jsonl')
 assert set(INIT_PHASES)|{'FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}<={x['phase'] for x in passes}
 assert all(x['dispatch']=='FROZEN_NATIVE' for x in passes)
 assert sum(x['phase']=='FINAL_GLOBAL_BA' for x in passes)==(12 if soft else 19)
 with np.load(tel/'PRIOR_STRENGTHS.npz',allow_pickle=False) as weights:
  assert set(weights.files)=={'timestamps','strength_sel','strength_sat','strength_unit','strength','tau_final'}
  timestamps=weights['timestamps']
  assert np.array_equal(timestamps,np.sort([x['timestamp'] for x in d]))
  assert np.all(np.diff(timestamps)>0)
  sel,sat,unit=weights['strength_sel'],weights['strength_sat'],weights['strength_unit']
  assert sel.shape==sat.shape==unit.shape and len(sel)==len(d)
  assert unit.dtype==np.float32 and np.all((unit==0.)|(unit==1.))
  depth_logs={x['timestamp']:x for x in d}
  for row,ts in zip(unit,timestamps):
   assert hashlib.sha256(row.tobytes()).hexdigest()==depth_logs[int(ts)]['strength_unit_low_sha256']
   assert int(row.sum())==depth_logs[int(ts)]['strength_unit_valid_pixels']
  assert all(np.isfinite(w).all() and (0.<=w).all() and (w<=1.).all() for w in (sel,sat))
  tau=float(weights['tau_final'].item())
  assert tau==entered['consistency_tau']
  if USE_SHORT_UNIT_FIELD and entered['w_short']>0.:
   expected_field=(entered['w_conflict']*sel+entered['w_short']*unit+entered['w_long']*sat)
  else:
   expected_field=(1.-tau)*sel+tau*sat
  assert np.array_equal(weights['strength'],np.clip(expected_field,0.,1.))
 assert all(x['flip_rng_restored'] and x['native_depth_returned_unchanged']
     and 0.<=x['sel_norm_ref']<=1. and 0.<=x['sat_norm_ref']<=1.
     and x['sel_range_z0']==(max(RANGE_Z0,SEL_RANGE_Q50_MULTIPLIER*x['z_q50']) if x['z_q50'] is not None else RANGE_Z0)
     and x['sat_range_z0']==(max(RANGE_Z0,SAT_RANGE_Q50_MULTIPLIER*x['z_q50']) if x['z_q50'] is not None else RANGE_Z0)
     for x in d)
 events=rows(tel/'CAUSAL_EVENTS.jsonl');assert events and receipt['emitted_poses']>0
 for path in [tel/'causal_emissions.npz',tel/'causal_updates.npz',tel/'pre_final_ba_state.npz',scene/'video.npz',scene/'traj/est_poses_full.txt']:
  assert path.is_file() and path.stat().st_size>0,path
 assert not list(run.rglob('gt_poses.txt'))
 return dict(phases=sorted(phases|{'FINAL_GLOBAL_BA'}),BA_calls=19,
  CADP_final_calls=7 if soft else 0,native_final_calls=12 if soft else 19,
  online_first_releases=receipt['emitted_poses'],final_keyframes=events[-1]['keyframes'],
  expected_full_trajectory_rows=meta['frames'],input_frames=len(k),depth_predictions=len(d),
  no_GT_files=True,trajectory_content_validation='Deferred until complete output seal',
  gamma_depth_pass1=gamma1,gauge_selection_source=gauge['gauge_selection_source'],
  nonwarmup_gate_snapshots=sum(not x['consistency_warmup'] for x in online)+int(not entered['consistency_warmup']),
  final_gate={key:value for key,value in entered.items() if key.startswith('consistency_')},
  online_filter_calls=len(online),online_solver_hooks_installed=True,prior_restoration=restored)
