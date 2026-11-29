"""Read the local receiver's actual transfer/CPU progress for its heartbeat."""
import json
from pathlib import Path

import psutil


def progress(folder, target):
    p = Path(folder) / 'ACTIVE_TRANSFER.json'
    active = json.loads(p.read_text()) if p.is_file() else {}
    result = dict(version=1, completed_files=active.get('completed_files', 0),
        active_path=active.get('active_path'), active_attempt=active.get('active_attempt'),
        worker_pid=active.get('worker_pid'), worker_alive=False, downloaded_bytes=0,
        expected_bytes=active.get('expected_bytes', 0), worker_cpu_seconds=0.0)
    if active.get('status') != 'ACTIVE':
        return result
    path = Path(active['download_path'])
    intended = (Path(target['local_archive']) / 'transfer_tmp').resolve()
    if path.is_symlink() or path.resolve().parent != intended:
        raise ValueError('Progress path is outside this receiver temporary directory')
    try:
        worker = psutil.Process(active['worker_pid'])
        if abs(worker.create_time() - active['worker_started']) > 1:
            return result
        result['worker_alive'] = worker.is_running()
        cpu = worker.cpu_times()
        result['worker_cpu_seconds'] = round(cpu.user + cpu.system, 3)
    except psutil.Error:
        return result
    if path.is_file():
        result['downloaded_bytes'] = path.stat().st_size
    return result
