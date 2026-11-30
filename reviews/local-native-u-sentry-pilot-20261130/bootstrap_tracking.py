"""Reuse audited native integration scaffolding in an isolated candidate."""
from sentry_utils import *
old=path('D:/aaa/GameCam-VO-U-ANYUP-PILOT-20261130')
for a,b in [('candidate/scripts/runtime_local.py','candidate/scripts/runtime_local.py'),('candidate/src/evaluation.py','candidate/src/evaluation.py'),('run_wsl.py','run_wsl.py'),('wait_local_gpu.py','wait_local_gpu.py')]:
    s=(old/a).read_text().replace('anyup_utils','sentry_utils');(ROOT/b).write_text(s,encoding='utf-8')
oldleap=path('D:/aaa/GameCam-VO-U-LEAP-PILOT-20261130')
(ROOT/'candidate/src/geometry_mass.py').write_text((oldleap/'candidate/src/motion_control.py').read_text().split('class Evidence:')[0].replace('or (spatial>1).any()',''),encoding='utf-8')
s=(old/'candidate/scripts/run_arm.py').read_text().replace('anyup_utils','sentry_utils')
s=s.replace('from feature_restore import install as install_restore, cache_loader\nfrom ba_observer import install as install_observer','from history_adapter import install as install_history\nfrom history_control import History')
a=s.index("    video._anyup_stage='INITIALIZATION'");b=s.index('    original_call=Frontend.__call__',a)
s=s[:a]+"    video._history_stage='INITIALIZATION'\n    history=History(a.window,p)\n    install_history(video,a.arm,history,out,p)\n"+s[b:]
s=s.replace('_anyup_stage','_history_stage').replace('_anyup_input_index','_history_input_index')
s=s.replace('        return original_call(front,*args,**kwargs)',"        result=original_call(front,*args,**kwargs)\n        if front.is_initialized:history.commit_video(front.video,getattr(front.video,'_history_input_index',-1))\n        return result")
s=s.replace("    assert all(not r['native_arguments_changed'] for r in calls)","    assert all(r['only_network_weight_may_change'] for r in calls)\n    write(out/'HISTORY_STATE.json',history.audit())")
s=s.replace("native_BA_calls=len(calls),feature_assignments=getattr(video,'_anyup_restore_counts',None),GT_deserialized=False,remote_connections=0)","native_BA_calls=len(calls),GT_deserialized=False,remote_connections=0)")
(ROOT/'candidate/scripts/run_arm.py').write_text(s,encoding='utf-8')
write(ROOT/'results/SCAFFOLD_SOURCE.json',dict(native_integration_source=str(old),geometry_mass_source=str(oldleap),new_module_files=['history_control.py','history_adapter.py'],original_files_modified=False))
print('SCAFFOLD_CREATED')
