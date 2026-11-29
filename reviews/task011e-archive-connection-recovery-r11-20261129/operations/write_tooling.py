"""Derive one-shot R11 deployment tools with reviewed exact substitutions."""
from pathlib import Path

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R10_20261129'

def replace_exact(text,before,after):
    if before not in text:raise ValueError('Missing substitution: '+before)
    return text.replace(before,after)

def main():
    text=(OLD/'reclose_r10_predeploy.py').read_text(encoding='utf-8').replace('R10','R11').replace('r10','r11')
    text=replace_exact(text,'"observer_fields.py", "test_observer_fields.py", "collect_snapshots.py",','"sealed_terminal_reuse.py", "test_sealed_terminal_reuse.py", "observer_fields.py", "test_observer_fields.py", "collect_snapshots.py",')
    text=replace_exact(text,'][79:],','][99:],')
    text=replace_exact(text,'reuse_prefix=79,','reuse_prefix=99,')
    (BASE/'reclose_r11_predeploy.py').write_text(text,encoding='utf-8')
    text=(OLD/'deploy_r10.py').read_text(encoding='utf-8').replace('R10','R11').replace('r10','r11')
    text=replace_exact(text,"checkpoint['terminal']==80 and checkpoint['checkpoint_after_order']==80","checkpoint['terminal']==100 and checkpoint['checkpoint_after_order']==100")
    text=replace_exact(text,"registry['approved_reuse_prefix']==79","registry['approved_reuse_prefix']==99")
    text=replace_exact(text,'plan[:79]','plan[:99]')
    text=replace_exact(text,'plan[79]','plan[99]')
    text=replace_exact(text,'reused_jobs=79,','reused_jobs=99,reused_complete=94,reused_initialization_failed=5,')
    (BASE/'deploy_r11.py').write_text(text,encoding='utf-8')
    text=(OLD/'launch_r10.py').read_text(encoding='utf-8').replace('R10','R11').replace('r10','r11')
    before="    admission=json.loads((BASE/'reports/R11_DEPLOYMENT_ADMISSION.json').read_text(encoding='utf-8'))\n    if (admission['cpu']['status']!='PASS' or admission['gpu']['status']!='PASS'\n            or admission['real_state']['status']!='PASS'\n            or not admission['real_state']['original_30_argument_full_storages_layout_alias_scalar_unchanged']):\n        raise RuntimeError('R11 observer repair admission is incomplete')"
    after="    admission=json.loads((BASE/'reports/R11_DEPLOYMENT_ADMISSION.json').read_text(encoding='utf-8'))\n    if not (admission['status']=='PASS' and admission['cpu_tests_passed'] and admission['receiver_tests_passed'] and admission['code_scope_unchanged_math'] and admission['all99_sealed_terminals_verified']):\n        raise RuntimeError('R11 transport-only repair admission is incomplete')"
    text=replace_exact(text,before,after)
    text=replace_exact(text,'approved_new_attempts=206','approved_new_attempts=186')
    (BASE/'launch_r11.py').write_text(text,encoding='utf-8')
    for name in ('read_status.py','check_progress.py'):
        text=(OLD/name).read_text(encoding='utf-8').replace('R10','R11').replace('r10','r11')
        if name=='read_status.py':
            text=replace_exact(text,'reused_complete=79','reused_terminal=99,reused_complete=94,reused_algorithm_failures=5')
            text=replace_exact(text,'terminal_unique_jobs=79+len(terms)','terminal_unique_jobs=99+len(terms)')
        else:
            text=replace_exact(text,"successful_runs=79+raw['new_complete_count']","successful_runs=94+raw['new_complete_count'],reused_algorithm_failures=5,terminal_runs=raw['terminal_unique_jobs']")
        (BASE/name).write_text(text,encoding='utf-8')
    print('R11 one-shot deploy/launch/status tools generated')

if __name__=='__main__':main()
