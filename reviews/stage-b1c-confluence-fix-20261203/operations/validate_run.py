"""GT-free audit of prior-only online intervention and native final dispatch."""
import json
from protocol import *
def rows(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]

def validate(run,meta):
 tel=run/'telemetry';scene=run/'outputs'/meta['config']['scene']
 seeds=rows(tel/'SEED_CONFIG_RECEIPT.jsonl');assert len(seeds)==1
 assert seeds[0]['setup_seed']==43 and seeds[0]['PYTHONHASHSEED']=='43'
 assert seeds[0]['tracking_buffer']==meta['config']['tracking']['buffer'] and seeds[0]['single_process_tracking']
 base=meta['config']['tracking']['uncertainty_params']['gamma_depth']
 calls=[x for x in rows(tel/'BA_CALLS.jsonl') if 'call' in x]
 first_steps,free_steps,anchor_limit=SCHEDULES[meta['arm']]
 confluence=meta['arm'] in TOP25_ARMS
 assert len(calls)==19 and [x['final_pass'] for x in calls]==[1]*first_steps+[2]*free_steps
 for x in calls:
  anchored=confluence and x['final_pass']==1
  assert x['phase']=='FINAL_GLOBAL_BA' and x['metric_depth_reg']==anchored
  actual=min(base,anchor_limit) if anchored else (0. if confluence else base)
  assert x['gamma_depth_effective']==actual and x['gamma_depth_base']==base
  assert x['gamma_prior_effective']==x['gamma_prior_base'] and x['alpha_prior']==1.
  assert x['enable_udba'] and not x['enable_update_uncer'] and not x['motion_only']
  assert x['dispatch_evidence']=='frozen_native_AST_and_C_call' and x['prior_buffer']==('mono_disps' if anchored else 'zeros')
  assert not x['native_entry_points_replaced']
 phases={x['phase'] for x in rows(tel/'NATIVE_PHASE_EVENTS.jsonl')}
 assert set(ONLINE_PHASES+INIT_PHASES)|{'TRAJECTORY_FILLER'}<=phases
 identities=rows(tel/'ENTRY_POINT_IDENTITY.jsonl')
 assert [x['event'] for x in identities]==['BEFORE_RUN','AFTER_RUN']
 assert all(x['DepthVideo_ba_replaced'] and not x['droid_backends_ba_replaced'] for x in identities)
 assert identities[-1]['profiler_restored']
 k=rows(tel/'INPUT_K.jsonl');d=rows(tel/'DEPTH_PREDICTIONS.jsonl')
 assert len(k)==meta['frames'] and d and all(x['shape']==meta['hw'] and x['native_depth_unchanged'] for x in d)
 if confluence:
  stats=rows(tel/'ROUTE2_FILTER_STATS.jsonl')
  assert [x['event'] for x in stats]==['FINAL_ENTER','FREE_PASS_ENTER','FINAL_EXIT','FINAL_RESTORED']
  entered=stats[0]
  assert entered['pass1_steps']==first_steps and entered['pass2_calls']==[free_steps]
  assert entered['gamma_depth_pass1']==min(base,anchor_limit)
  raw=entered['pass1_px_cs_raw'];kept=entered['pass1_px_kept'];mode=entered['filter_mode']
  assert 0<=kept<=raw and mode in ('top25','top50','cs_raw_fallback')
  if mode=='top25':
   assert kept==entered['pass1_px_top25']>=256 and entered['pass1_px_top50'] is None
  elif mode=='top50':
   assert entered['pass1_px_top25']<256 and kept==entered['pass1_px_top50']>=64
  else:
   assert entered['pass1_px_top25']<256 and entered['pass1_px_top50']<64 and kept==raw
  restored=stats[-1]
  assert restored['prior_values_restored']
  gauge,=[x for x in rows(tel/'BA_CALLS.jsonl') if x.get('event')=='GAUGE_RESTORE']
  assert .05<=gauge['s_restore']<=20. and gauge['pass1_px_kept']==kept
  assert gauge['gauge_anchor_mask']=='FILTERED_PASS1_MASK' and gauge['gauge_valid_pixels']<=kept
  assert gauge['wall_time']<restored['wall_time']<min(x['wall_time'] for x in rows(tel/'STORAGE_RECEIPT.jsonl'))
 else:
  restored,=rows(tel/'PARENT_FINAL_AUDIT.jsonl')
  assert restored['calls']==19
 assert restored['profiler_restored'] and restored['prior_storage_restored']
 assert restored['gamma_depth']==base and restored['metric_depth_reg']
 receipt=json.loads((tel/'OBSERVER_RECEIPT.json').read_text());assert receipt['online_solver_hooks_installed']
 online=rows(tel/'ONLINE_BA_CALLS.jsonl')
 assert online and all(x['intervention'] and x['dispatch']=='CADP_DR' and not x['motion_only'] for x in online)
 assert {x['phase'] for x in online}==set(ONLINE_PHASES)
 params=meta['config']['tracking']['uncertainty_params']
 for x in online:
  assert x['gamma_depth']==base and x['gamma_prior']==params['gamma_prior'] and x['gamma_data']==params['gamma_data']
  assert not x['geometry_enable'] and x['original_U_and_geometric_weights_forwarded']
  assert 0<=x['min_strength_valid']<=x['max_strength_valid']<=1
  raw_mult=min(max(.60/max(x['mean_strength_valid'],1e-4),1.),2.)
  expected=min(base*raw_mult,max(base,.010))
  assert x['gamma_depth_base']==base and x['k_budget']==expected/base and x['gamma_depth_effective']==expected
 passes=rows(tel/'ONLINE_PASSTHROUGH.jsonl')
 assert set(INIT_PHASES)|{'FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}<={x['phase'] for x in passes}
 assert all(x['dispatch']=='FROZEN_NATIVE' for x in passes)
 assert sum(x['phase']=='FINAL_GLOBAL_BA' for x in passes)==19
 assert (tel/'PRIOR_STRENGTHS.npz').is_file()
 assert all(x['flip_rng_restored'] and x['native_depth_returned_unchanged'] and x['range_z0']>=3.
            and x['range_factor_floor']==.12 and 0<=x['norm98']<=1 for x in d)
 events=rows(tel/'CAUSAL_EVENTS.jsonl');assert events and receipt['emitted_poses']>0
 for path in [tel/'causal_emissions.npz',tel/'causal_updates.npz',tel/'pre_final_ba_state.npz',scene/'video.npz',scene/'traj/est_poses_full.txt']:
  assert path.is_file() and path.stat().st_size>0,path
 assert not list(run.rglob('gt_poses.txt'))
 return dict(phases=sorted(phases|{'FINAL_GLOBAL_BA'}),BA_calls=19,
  online_first_releases=receipt['emitted_poses'],final_keyframes=events[-1]['keyframes'],
  expected_full_trajectory_rows=meta['frames'],input_frames=len(k),depth_predictions=len(d),
  no_GT_files=True,trajectory_content_validation='Deferred until all B1c outputs and references are sealed',
  online_filter_calls=len(online),online_solver_hooks_installed=True,prior_restoration=restored)
