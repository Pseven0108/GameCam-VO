"""Observe host commit; stop only this study's identified worker on exhaustion."""
import ctypes
import ctypes.wintypes
import json
import subprocess
import time
from common import ROOT, read, write


class PerformanceInformation(ctypes.Structure):
    _fields_=[('cb',ctypes.wintypes.DWORD)]+[(key,ctypes.c_size_t) for key in
        ['CommitTotal','CommitLimit','CommitPeak','PhysicalTotal','PhysicalAvailable','SystemCache','KernelTotal','KernelPaged','KernelNonpaged','PageSize']]+[(key,ctypes.wintypes.DWORD) for key in ['HandleCount','ProcessCount','ThreadCount']]


def snapshot():
    value=PerformanceInformation();value.cb=ctypes.sizeof(value)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(value),value.cb):
        raise ctypes.WinError()
    return dict(committed_bytes=value.CommitTotal*value.PageSize,commit_limit_bytes=value.CommitLimit*value.PageSize,
        available_commit_bytes=(value.CommitLimit-value.CommitTotal)*value.PageSize,
        available_physical_bytes=value.PhysicalAvailable*value.PageSize)


def guarded_call(arguments,handle,out):
    initial=snapshot()
    if initial['available_commit_bytes']<8*1024**3:
        write(out/'RESOURCE_GUARD.json',dict(status='INSUFFICIENT_HOST_COMMIT_BEFORE_LAUNCH',**initial))
        return 96
    process=subprocess.Popen(arguments,stdout=handle,stderr=subprocess.STDOUT,cwd=ROOT)
    samples=[]
    while process.poll() is None:
        state=snapshot();samples.append(dict(elapsed_seconds=len(samples),**state))
        if state['available_commit_bytes']<2*1024**3:
            attempt=out/'ATTEMPT.json'
            if attempt.exists():
                pid=read(attempt).get('linux_worker_pid')
                if isinstance(pid,int) and pid>1:
                    subprocess.run(['wsl.exe','-d','Ubuntu','-u','lsuser','--','kill','-TERM',str(pid)],timeout=15,check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:process.wait(timeout=15)
            except subprocess.TimeoutExpired:process.terminate()
            write(out/'RESOURCE_GUARD.json',dict(status='STOPPED_THIS_STUDY_WORKER_BELOW_2GIB_HOST_COMMIT',samples=samples,
                system_settings_changed=False,other_processes_terminated=False))
            return 96
        time.sleep(1)
    write(out/'RESOURCE_GUARD.json',dict(status='MONITORED',samples=samples,
        minimum_available_commit_bytes=min(r['available_commit_bytes'] for r in samples) if samples else initial['available_commit_bytes']))
    return process.returncode
