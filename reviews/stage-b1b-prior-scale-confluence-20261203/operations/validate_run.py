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
 confluence=meta['arm']==CONFLUENCE
 assert [x['final_pass'] for x in calls]==[1]*7+[2]*12
 for x in calls:
  anchored=confluence and x['final_pass']==1
  assert x['phase']=='FINAL_GLOBAL_BA' and x['metric_depth_reg']==anchored
  actual=min(base,.005) if anchored else (0. if confluence else base)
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
  restored=stats[-1]
  assert restored['prior_values_restored']
  gauge,=[x for x in rows(tel/'BA_CALLS.jsonl') if x.get('event')=='GAUGE_RESTORE']
  assert .05<=gauge['s_restore']<=20. and 'pass1_px_kept' in gauge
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
  expected=min(max(.8/max(x['mean_strength_valid'],1e-4),1.),4.) if meta['arm'] in BUDGET_ARMS else 1.
  assert x['gamma_depth_base']==base and x['k_budget']==expected and x['gamma_depth_effective']==base*expected
 passes=rows(tel/'ONLINE_PASSTHROUGH.jsonl')
 assert set(INIT_PHASES)|{'FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}<={x['phase'] for x in passes}
 assert all(x['dispatch']=='FROZEN_NATIVE' for x in passes)
 assert sum(x['phase']=='FINAL_GLOBAL_BA' for x in passes)==19
 assert (tel/'PRIOR_STRENGTHS.npz').is_file()
 assert all(x['flip_rng_restored'] and x['native_depth_returned_unchanged'] and x['range_z0']>=3. for x in d)
 events=rows(tel/'CAUSAL_EVENTS.jsonl');assert events and receipt['emitted_poses']>0
 for path in [tel/'causal_emissions.npz',tel/'causal_updates.npz',tel/'pre_final_ba_state.npz',scene/'video.npz',scene/'traj/est_poses_full.txt']:
  assert path.is_file() and path.stat().st_size>0,path
 assert not list(run.rglob('gt_poses.txt'))
 return dict(phases=sorted(phases|{'FINAL_GLOBAL_BA'}),BA_calls=19,
  online_first_releases=receipt['emitted_poses'],final_keyframes=events[-1]['keyframes'],
  expected_full_trajectory_rows=meta['frames'],input_frames=len(k),depth_predictions=len(d),
  no_GT_files=True,trajectory_content_validation='Deferred until all52 B1a output seal',
  online_filter_calls=len(online),online_solver_hooks_installed=True,prior_restoration=restored)
