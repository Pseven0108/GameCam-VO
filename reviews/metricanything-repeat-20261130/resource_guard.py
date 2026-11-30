"""Sample Windows resources and stop only an identity-verified study worker."""
import ctypes
import ctypes.wintypes
import json
import subprocess
import time
from common import ROOT, read, write
from run_wsl import command


class PerformanceInformation(ctypes.Structure):
    _fields_ = [('cb', ctypes.wintypes.DWORD)] + [(key, ctypes.c_size_t) for key in
        ['CommitTotal', 'CommitLimit', 'CommitPeak', 'PhysicalTotal', 'PhysicalAvailable', 'SystemCache',
         'KernelTotal', 'KernelPaged', 'KernelNonpaged', 'PageSize']] + [(key, ctypes.wintypes.DWORD) for key in
        ['HandleCount', 'ProcessCount', 'ThreadCount']]


def snapshot():
    value = PerformanceInformation()
    value.cb = ctypes.sizeof(value)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(value), value.cb):
        raise ctypes.WinError()
    return dict(committed_bytes=value.CommitTotal * value.PageSize, commit_limit_bytes=value.CommitLimit * value.PageSize,
                available_commit_bytes=(value.CommitLimit - value.CommitTotal) * value.PageSize,
                available_physical_bytes=value.PhysicalAvailable * value.PageSize)


def guarded_call(arguments, handle, out):
    initial = snapshot()
    gi = 1024**3
    # WSL/driver memory can take several seconds to be returned after a worker
    # exits. Wait before launch; this is not a retry of a scientific condition.
    waiting_since = time.monotonic()
    readiness_samples = []
    while initial['available_commit_bytes'] < 16 * gi or initial['available_physical_bytes'] < 6 * gi:
        readiness_samples.append(dict(elapsed_seconds=time.monotonic() - waiting_since, **initial))
        if time.monotonic() - waiting_since >= 60:
            break
        time.sleep(1)
        initial = snapshot()
    if readiness_samples:
        write(ROOT / 'logs' / (out.name + '_prelaunch_wait.json'),
              dict(status='RESOURCE_RECOVERY_WAIT_BEFORE_ANY_LAUNCH', samples=readiness_samples,
                   seconds=time.monotonic() - waiting_since, final_snapshot=initial))
    if initial['available_commit_bytes'] < 16 * gi or initial['available_physical_bytes'] < 6 * gi:
        write(out / 'RESOURCE_GUARD.json', dict(status='INSUFFICIENT_IMPROVED_HOST_RESOURCES_BEFORE_LAUNCH', **initial))
        return 96
    started = time.monotonic()
    process = subprocess.Popen(arguments, stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)
    samples = []
    reason = None
    stop_receipt = None
    live = ROOT / 'logs' / (out.name + '_windows_memory.jsonl')
    with live.open('x', encoding='utf-8') as stream:
        while process.poll() is None:
            state = dict(elapsed_seconds=time.monotonic() - started, **snapshot())
            samples.append(state)
            stream.write(json.dumps(state) + '\n')
            stream.flush()
            if state['available_commit_bytes'] < 2 * gi or state['available_physical_bytes'] < .75 * gi:
                reason = 'STOPPED_THIS_STUDY_WORKER_RESOURCE_FLOOR'
                attempt = out / 'ATTEMPT.json'
                if attempt.exists():
                    pid = read(attempt).get('linux_worker_pid')
                    if isinstance(pid, int) and pid > 1:
                        stopped = subprocess.run(command('stop_owned_worker.py', [str(pid)]),
                                                 timeout=15, capture_output=True, text=True)
                        stop_receipt = dict(pid=pid, exit_code=stopped.returncode,
                                            stdout=stopped.stdout[-2000:], stderr=stopped.stderr[-1000:])
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.terminate()
                break
            time.sleep(.25)
    write(out / 'RESOURCE_GUARD.json', dict(status=reason or 'MONITORED', samples=samples,
          minimum_available_commit_bytes=min(s['available_commit_bytes'] for s in samples) if samples else initial['available_commit_bytes'],
          minimum_available_physical_bytes=min(s['available_physical_bytes'] for s in samples) if samples else initial['available_physical_bytes'],
          runtime_seconds=time.monotonic() - started, identified_worker_stop=stop_receipt,
          system_settings_changed=False, other_processes_terminated=False,
          host_commit_measurement='System-wide committed memory, not exclusive worker attribution'))
    return 96 if reason else process.returncode
