"""Test that memory protection cannot select unrelated or reused PID identities."""
import pathlib
import sys
import tempfile
from unittest.mock import patch, Mock
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import write
from stop_owned_worker import matches_worker
from worker_memory_monitor import read_kib_fields
import resource_guard


def main():
    expected = '/mnt/d/aaa/' + ROOT.name + '/run_native.py'
    interpreter = '/home/lsuser/.local/share/gamecam-vo/envs/droid-w/bin/python3.10'
    assert matches_worker((interpreter + '\0-B\0' + expected + '\0--seed\044\0').encode(), expected)
    assert not matches_worker(('ps\0-p\011\0').encode(), expected)
    assert not matches_worker((interpreter + '\0' + expected.replace('-R3/', '-R2/') + '\0').encode(), expected)
    assert not matches_worker((interpreter + '\0' + expected + '.other\0').encode(), expected)
    assert not matches_worker(('bash\0-c\0' + expected + '\0').encode(), expected)
    test = ROOT / 'toolchain/tmp/memory_sample.txt'
    test.write_text('Name:\tpython3.10\nVmRSS:\t1234 kB\nVmSwap:\t42 kB\nThreads:\t4\n', encoding='utf-8')
    assert read_kib_fields(test) == {'VmRSS': 1234 * 1024, 'VmSwap': 42 * 1024}
    low = dict(committed_bytes=1, commit_limit_bytes=2, available_commit_bytes=1, available_physical_bytes=1)
    safe = dict(committed_bytes=20 * 1024**3, commit_limit_bytes=42 * 1024**3,
                available_commit_bytes=22 * 1024**3, available_physical_bytes=7 * 1024**3)
    with tempfile.TemporaryDirectory(dir=ROOT / 'toolchain/tmp') as temporary:
        out = pathlib.Path(temporary)
        fake = Mock()
        fake.poll.return_value = 0
        fake.returncode = 0
        with patch.object(resource_guard, 'snapshot', side_effect=[low, safe]), \
             patch.object(resource_guard.time, 'sleep'), patch.object(resource_guard.subprocess, 'Popen', return_value=fake) as launched:
            assert resource_guard.guarded_call(['SYNTHETIC_NOT_EXECUTED'], None, out) == 0
            launched.assert_called_once()
    with tempfile.TemporaryDirectory(dir=ROOT / 'toolchain/tmp') as temporary:
        with patch.object(resource_guard, 'snapshot', return_value=low), \
             patch.object(resource_guard.time, 'monotonic', side_effect=range(0, 10000, 61)), \
             patch.object(resource_guard.subprocess, 'Popen') as launched:
            assert resource_guard.guarded_call(['SYNTHETIC_NOT_EXECUTED'], None, pathlib.Path(temporary)) == 96
            launched.assert_not_called()
    write(ROOT / 'results/RESOURCE_GUARD_TEST.json', dict(status='PASS',
          checks=['Exact script and interpreter identity required; reused/unrelated/lookalike PIDs excluded',
                  'External sampler parses only numeric memory fields; no Torch/CUDA dependency',
                  'Resource recovery waits launch exactly once; timeout launches no worker (mocked, no processes started)'],
          GPU_used=False, GT_read=False, processes_signaled=0))
    print('RESOURCE_GUARD_TEST_PASS', flush=True)


if __name__ == '__main__':
    main()
