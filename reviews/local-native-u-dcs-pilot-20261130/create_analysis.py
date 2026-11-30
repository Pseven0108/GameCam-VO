"""Adapt the previously cross-checked scorer; no scores or GT are read here."""
import pathlib
ROOT=pathlib.Path(__file__).resolve().parent
code=(ROOT.parent/'GameCam-VO-U-DINOV3-PILOT-20261130/analyze_cpu.py').read_text(encoding='utf-8')
code=code.replace('dinov3_utils','dcs_utils').replace('dinov3_frozen_eval','dcs_frozen_eval').replace('DINOV3_U','DCS_U')
code=code.replace("spec=importlib.util.spec_from_file_location", "sys.path.insert(0,str(scorer.parent))\n    spec=importlib.util.spec_from_file_location")
code=code.replace("assert all(not r['native_arguments_changed'] and r['actual_native_feature_buffer'] and r['gamma_depth']==.01 for r in calls)","assert all(r['only_network_weight_may_change'] and r['actual_native_feature_buffer'] and r['gamma_depth']==.01 for r in calls)\n        assert all(not r['controlled'] for r in calls if r['stage']!='FRONTEND_MAIN_LOOP_LOCAL_BA')")
code=code.replace("        diag.append(dict(window=", "        active=[r for r in calls if r['controlled']]\n        total=sum(r['positive_mass_edge_pixel_visits'] for r in active);changed=sum(r['spatial_changed_visits'] for r in active)\n        matches=[v for r in active for v in r['same_state_matching']]\n        assert all(v['error']<=v['tolerance'] for v in matches)\n        diag.append(dict(positive_mass_visits=total,spatial_changed_visits=changed,spatial_changed_fraction=changed/total if total else 0.,\n            actual_changed_visits=sum(r['actual_changed_visits'] for r in active),floor_visits=sum(r['floor_visits'] for r in active),\n            adapter_seconds=sum(r['adapter_seconds'] for r in calls),\n            entry_base_mass=sum(r['entry_base_mass'] for r in active),entry_applied_mass=sum(r['entry_applied_mass'] for r in active),\n            max_mass_match_error=max((v['error'] for v in matches),default=0.),window=")
code=code.replace('if len(rows)!=3:continue','if len(rows)!=4:continue')
code=code.replace("[('BASE_U_1','BASE_U_2'),('BASE_U_1','DCS_U'),('BASE_U_2','DCS_U')]","[('BASE_U_1','BASE_U_2'),('BASE_U_1','DCS_U'),('BASE_U_2','DCS_U'),('UNIFORM_U','DCS_U'),('BASE_U_1','UNIFORM_U')]")
code=code.replace('all_36_complete=complete and len(successful)==36','all_48_complete=complete and len(successful)==48')
code=code.replace("    repeat=[r for r in pairs if r['candidate']=='BASE_U_2']", "    spatial_control=[r for r in windows if r['candidate']=='DCS_U' and r['control']=='UNIFORM_U']\n    spatial_change=float(np.mean([r['ATE_mean_paired_change_percent'] for r in spatial_control])) if spatial_control else None\n    gates['DCS_better_than_uniform']=spatial_change is not None and spatial_change<0\n    repeat=[r for r in pairs if r['candidate']=='BASE_U_2']")
code=code.replace("equal_window_ATE_change_percent=ate,", "DCS_vs_uniform_equal_window_ATE_change_percent=spatial_change,equal_window_ATE_change_percent=ate,")
assert 'DINOV3' not in code and 'all_36' not in code
(ROOT/'analyze_cpu.py').write_text(code,encoding='utf-8')
compile(code,str(ROOT/'analyze_cpu.py'),'exec')
print('DCS_SCORER_PREPARED_WITH_FROZEN_EVALUATOR_PATH')
