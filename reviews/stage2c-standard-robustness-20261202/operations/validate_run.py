"""GT-free validation of v4 final-only native dispatch and complete artifacts."""
import json


def rows(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]


def validate(run,meta):
    tel=run/'telemetry';scene=run/'outputs'/meta['config']['scene']
    seeds=rows(tel/'SEED_CONFIG_RECEIPT.jsonl');assert len(seeds)==1
    assert seeds[0]['setup_seed']==meta['seed'] and seeds[0]['PYTHONHASHSEED']==str(meta['seed'])
    assert seeds[0]['tracking_buffer']==meta['config']['tracking']['buffer'] and seeds[0]['single_process_tracking']
    from ba_adapter import SCHEDULES
    parent=meta['arm']=='M3D_FocalFix'
    p1,p2=(7,[12]) if parent else SCHEDULES[meta['arm']]
    records=rows(tel/'BA_CALLS.jsonl');calls=[x for x in records if 'call' in x]
    expected_passes=[1]*p1
    for index,steps in enumerate(p2,2):expected_passes+=[index]*steps
    assert [x['final_pass'] for x in calls]==expected_passes
    base=meta['config']['tracking']['uncertainty_params']['gamma_depth']
    for x in calls:
        first=x['final_pass']==1
        assert x['phase']=='FINAL_GLOBAL_BA' and x['metric_depth_reg']==(first and not parent)
        assert x['gamma_depth_effective']==(base if parent else (min(base,.005) if first else 0.))
        assert x['gamma_depth_base']==base
        assert x['gamma_prior_effective']==x['gamma_prior_base'] and x['alpha_prior']==1.
        assert x['enable_udba'] and not x['enable_update_uncer'] and not x['motion_only']
        assert x['dispatch_evidence']=='frozen_native_AST_and_C_call'
        assert not x['native_entry_points_replaced']
        assert x['prior_buffer']==('mono_disps' if first and not parent else 'zeros')
    assert len(calls)==p1+sum(p2)
    phases={x['phase'] for x in rows(tel/'NATIVE_PHASE_EVENTS.jsonl')}
    assert {'INITIALIZATION_FIRST_STAGE','INITIALIZATION_SECOND_STAGE','FRONTEND_MAIN_LOOP_LOCAL_BA','TRAJECTORY_FILLER'}<=phases
    identities=rows(tel/'ENTRY_POINT_IDENTITY.jsonl')
    assert [x['event'] for x in identities]==['BEFORE_RUN','AFTER_RUN']
    assert all(not x['DepthVideo_ba_replaced'] and not x['droid_backends_ba_replaced'] for x in identities)
    assert identities[-1]['profiler_restored']
    k=rows(tel/'INPUT_K.jsonl');d=rows(tel/'DEPTH_PREDICTIONS.jsonl')
    assert len(k)==meta['frames'] and d and all(x['shape']==meta['hw'] for x in d)
    if not parent:
        stats=rows(tel/'ROUTE2_FILTER_STATS.jsonl')
        assert [x['event'] for x in stats]==['FINAL_ENTER']+['FREE_PASS_ENTER']*len(p2)+['FINAL_EXIT','FINAL_RESTORED']
        enter=stats[0];end=stats[-2];restored=stats[-1]
        for x in (enter,end):
            assert x['pass1_steps']==p1 and x['pass2_calls']==p2 and x['agree_log_thresh']==1.25
            assert x['gamma_depth_pass1']==min(base,.005)
        assert restored['prior_storage_restored'] and restored['prior_values_restored']
        assert restored['gamma_depth']==base and restored['metric_depth_reg']
        assert restored['profiler_restored'] and not restored['native_entry_points_replaced']
        gauge=[x for x in records if x.get('event')=='GAUGE_RESTORE'];assert len(gauge)==1
        assert .05<=gauge[0]['s_restore']<=20.
        storage=rows(tel/'STORAGE_RECEIPT.jsonl')
        assert gauge[0]['wall_time']<restored['wall_time']<min(x['wall_time'] for x in storage)
    else:
        audit=rows(tel/'PARENT_FINAL_AUDIT.jsonl');assert len(audit)==1
        restored=audit[0];assert restored['profiler_restored'] and restored['prior_storage_restored']
        assert restored['gamma_depth']==base and restored['metric_depth_reg']
        end=dict(parent=True,actual_kernel_calls=len(calls))
    receipt=json.loads((tel/'OBSERVER_RECEIPT.json').read_text());assert not receipt['online_solver_hooks_installed']
    events=rows(tel/'CAUSAL_EVENTS.jsonl');assert events and receipt['emitted_poses']>0
    for path in [tel/'causal_emissions.npz',tel/'causal_updates.npz',tel/'pre_final_ba_state.npz',scene/'video.npz',scene/'traj/est_poses_full.txt']:
        assert path.is_file() and path.stat().st_size>0,path
    assert not list(run.rglob('gt_poses.txt'))
    return dict(phases=sorted(phases|{'FINAL_GLOBAL_BA'}),BA_calls=len(calls),
        online_first_releases=receipt['emitted_poses'],final_keyframes=events[-1]['keyframes'],
        expected_full_trajectory_rows=meta['frames'],input_frames=len(k),depth_predictions=len(d),
        no_GT_files=True,first_depth=d[0],trajectory_content_validation='Deferred until all96 output seal',
        filter_calls=len(calls),final_scale_diagnostic=end,online_filter_calls=0,
        online_solver_hooks_installed=False,prior_restoration=restored)
