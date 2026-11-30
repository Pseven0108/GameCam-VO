"""Prepare one resource-conditioned continuation, preserving both stopped attempts."""
import datetime
import json
import pathlib
import shutil
import sys

PARENT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PARENT))
from common import read, write, sha
from resource_guard import snapshot

NEW = PARENT.with_name('GameCam-VO-METRICANYTHING-REPEAT-20261130-R3')


def main():
    if NEW.exists():
        raise RuntimeError('Recovery R3 exists; do not overwrite')
    state = snapshot()
    if state['available_commit_bytes'] < 16 * 1024**3 or state['available_physical_bytes'] < 6 * 1024**3:
        raise RuntimeError('Improved resource gate not met')
    for folder in ['outputs', 'results', 'logs', 'toolchain/tmp', 'toolchain/cache', 'trajectory_exports', 'resource_audit']:
        (NEW / folder).mkdir(parents=True, exist_ok=False)
    names = ['common.py', 'run_wsl.py', 'run_native.py', 'prior_contract.py', 'audit_priors_cpu.py',
             'test_repeat_cpu.py', 'score_repeat_cpu.py', 'diagnose_cpu.py', 'ba_observer.py',
             'input_features_cpu.py', 'SOURCE_REUSE.json', 'CACHE_REGISTRY.json']
    for name in names:
        shutil.copy2(PARENT / name, NEW / name)
    for folder in ['reference_sources', 'cache']:
        shutil.copytree(PARENT / folder, NEW / folder)
    copied_results = ['PRIOR_AUDIT_COMPLETE.json', 'PRIOR_SUPPORT_AUDIT.csv', 'CPU_GEOMETRY_TEST.json',
                      'INPUT_FEATURES_COMPLETE.json', 'INPUT_FEATURES_NO_GT.csv', 'INPUT_FEATURE_SUMMARY.csv']
    for name in copied_results:
        shutil.copy2(PARENT / 'results' / name, NEW / 'results' / name)
    p = read(PARENT / 'PROTOCOL.json')
    parent_recovery = p.pop('resource_recovery')
    revision = dict(parent=str(PARENT), previous_recovery=parent_recovery,
                    authorization='User requests continuation after freeing resources; R2 remains sealed. One new resource-conditioned continuation, no automatic retry on failure.',
                    measured_host_before_preparation=state, prior_R2_complete_trajectories=0,
                    first_condition_only_until_resource_review=True,
                    launch_commit_GiB=16, launch_physical_GiB=6,
                    stop_commit_GiB=2, stop_physical_GiB=.75,
                    launch_note='8 GiB available physical was a conservative recommendation, not a measured full-run minimum. Permit one monitored first condition at >=6 GiB physical and >=16 GiB commit after material improvement.',
                    process_memory_monitor='External Linux /proc sampler; no Torch or CUDA calls and no worker-state mutation.',
                    scientific_configuration_unchanged=True, maximum_further_resource_retries=0,
                    previous_interruption_evidence_retained=True,
                    system_settings_changed=False, unrelated_processes_terminated=False,
                    created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    p['resource_recovery'] = revision
    write(NEW / 'PROTOCOL.json', p)
    write(NEW / 'ENGINEERING_REVISION.json', revision)
    lock = read(PARENT / 'INPUT_LOCK.json')
    lock['protocol_sha256'] = sha(NEW / 'PROTOCOL.json')
    lock['resource_continuation_parent_protocol_sha256'] = sha(PARENT / 'PROTOCOL.json')
    write(NEW / 'INPUT_LOCK.json', lock)
    write(NEW / 'SOURCE_REUSE_R3.json', dict(parent=str(PARENT),
          files=[dict(path=name, parent_sha256=sha(PARENT / name), copied_sha256=sha(NEW / name)) for name in names],
          result_reuse=[dict(path='results/' + name, sha256=sha(NEW / 'results' / name)) for name in copied_results],
          rationale='Same frozen source, predictions, numerical support and non-GT input features. CPU design/observer/source tests rerun in R3.',
          new_depth_network_inferences=0, GT_read=False))
    (NEW / 'EXECUTION_STATUS.md').write_text('# MetricAnything资源改善后恢复版\n\n资源改善后准备R3；先运行一个既定64帧条件，完整封存和资源核验通过后继续其余23组。原R2封存保留。尚无新结果。\n', encoding='utf-8')
    print(json.dumps(dict(status='R3_PREPARED', root=str(NEW), host_snapshot=state), indent=2))


if __name__ == '__main__':
    main()
