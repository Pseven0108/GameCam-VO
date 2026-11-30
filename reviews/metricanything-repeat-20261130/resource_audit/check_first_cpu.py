"""Review the already completed first trajectory without reading GT."""
import json
import pathlib
import sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read, write, sha, verify_lock
from resource_guard import snapshot


def main():
    if (ROOT / 'FIRST_RESOURCE_REVIEW_PASS.json').exists():
        raise RuntimeError('First resource review already sealed')
    checkpoint = read(ROOT / 'FIRST_CONDITION_CHECKPOINT.json')
    outcomes = read(ROOT / 'OUTCOMES.json')
    assert len(outcomes) == 1 and outcomes[0]['status'] == 'COMPLETE'
    row = outcomes[0]
    out = ROOT / 'outputs' / row['task']
    complete = read(out / 'COMPLETE.json')
    seal = read(out / 'ONLINE_SEAL.json')
    guard = read(out / 'RESOURCE_GUARD.json')
    assert complete['frames'] == 64 and not complete['GT_read'] and complete['native_extension_unchanged']
    assert guard['status'] == 'MONITORED' and not guard['other_processes_terminated']
    assert not seal['GT_read'] and not seal['future_cache_reads'] and not seal['final_BA_run'] and not seal['filler_run']
    assert sha(out / 'trajectory.npz') == complete['trajectory_sha256']
    assert sha(out / 'causal_emissions.npz') == seal['causal_emissions_sha256']
    assert sha(out / 'frontend_state.npz') == seal['frontend_state_sha256']
    with np.load(out / 'trajectory.npz', allow_pickle=False) as d:
        assert d['c2w'].shape == (64, 4, 4) and np.isfinite(d['c2w']).all()
    lock = read(ROOT / 'EXECUTION_CODE_LOCK.json')
    assert sha(ROOT / 'PROTOCOL.json') == lock['protocol_sha256']
    for source in lock['files']:
        assert sha(ROOT / source['path']) == source['sha256']
    verify_lock()
    memory = [json.loads(line) for line in (ROOT / 'logs' / (row['task'] + '_linux_memory.jsonl')).read_text().splitlines()]
    gi = 1024**3
    result = dict(status='PASS', first_condition=row, complete_trajectory_frames=64,
                  causal_emitted_keyframes=seal['online_emitted_keyframes'],
                  minimum_available_commit_GiB=guard['minimum_available_commit_bytes'] / gi,
                  minimum_available_physical_GiB=guard['minimum_available_physical_bytes'] / gi,
                  peak_sampled_native_RSS_GiB=max(s['worker_memory_bytes'].get('VmRSS', 0) for s in memory) / gi,
                  peak_sampled_native_swap_GiB=max(s['worker_memory_bytes'].get('VmSwap', 0) for s in memory) / gi,
                  minimum_linux_available_GiB=min(s['linux_memory_bytes']['MemAvailable'] for s in memory) / gi,
                  peak_GPU_allocated_GiB=complete['peak_allocated_bytes'] / gi,
                  peak_GPU_reserved_GiB=complete['peak_reserved_bytes'] / gi,
                  post_exit_host_snapshot=snapshot(), frozen_code_pass=True, frozen_inputs_pass=True,
                  GT_read=False, accuracy_established=False, continuation_conditions=23,
                  limitation='First condition validates execution feasibility only; later arms or environments may peak higher.')
    write(ROOT / 'FIRST_RESOURCE_REVIEW_PASS.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
