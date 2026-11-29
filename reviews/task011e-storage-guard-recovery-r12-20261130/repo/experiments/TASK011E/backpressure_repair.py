"""R6 I/O-only wait policy. No model, Torch, CUDA, or optimizer imports."""
import json
import shutil
import time
from pathlib import Path


def _progress_key(value):
    p = value.get('archive_progress')
    if not isinstance(p, dict) or p.get('version') != 1:
        raise RuntimeError('Archive receiver missing verifiable progress; preserve partial')
    return tuple(p.get(k) for k in (
        'completed_files', 'active_path', 'active_attempt', 'worker_pid',
        'downloaded_bytes', 'worker_cpu_seconds'))


def wait_for_archive_space(task, required, maximum_seconds=1800, stall_seconds=900):
    """Wait while durable acknowledgements/transfer/verification make progress.

    A fresh heartbeat alone cannot extend a stalled transfer indefinitely.
    Every actual compressed write retains the unchanged 10 GiB disk guard.
    The per-file SSH transport itself has a 900-second deadline.
    """
    from archive_contract import identity
    task = Path(task)
    if required < 10 * 1024 ** 3:
        raise ValueError('Archive wait cannot lower the 10 GiB safety floor')
    if maximum_seconds <= 0 or stall_seconds <= 0:
        raise ValueError('Archive wait deadlines must be positive')
    start = time.monotonic()
    if shutil.disk_usage(task).free >= required:
        return 0.0
    attempt = identity(task)['attempt_id']
    heartbeat = task / 'ARCHIVE_RECEIVER.json'
    last_change = start
    previous = None
    last_logged = -30.0

    def log(status, value=None, error=None):
        row = dict(status=status, attempt_id=attempt, when_unix=time.time(),
                   elapsed_seconds=time.monotonic() - start,
                   required_free_bytes=required,
                   actual_free_bytes=shutil.disk_usage(task).free,
                   archive_progress=(value or {}).get('archive_progress'),
                   error=error, safety_floor_bytes=10 * 1024 ** 3)
        with (task / 'ARCHIVE_BACKPRESSURE.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(row, allow_nan=False) + '\n')
            f.flush()

    value = None
    try:
        while shutil.disk_usage(task).free < required:
            if not heartbeat.is_file():
                raise RuntimeError('Archive receiver unavailable; no unsafe write')
            value = json.loads(heartbeat.read_text())
            age = time.time() - value['when_unix']
            if value['attempt_id'] != attempt or not -5 <= age <= 90:
                raise RuntimeError('Archive receiver stale/foreign; no unsafe write')
            key = _progress_key(value)
            now = time.monotonic()
            if key != previous:
                previous = key
                last_change = now
            if now - start >= maximum_seconds:
                raise RuntimeError('Archive absolute backpressure timeout; preserve partial')
            if now - last_change >= stall_seconds:
                raise RuntimeError('Archive progress stalled; preserve partial')
            if now - start - last_logged >= 30:
                log('WAITING_WITH_PROGRESS', value)
                last_logged = now - start
            time.sleep(1)
        log('SPACE_AVAILABLE', value)
        return time.monotonic() - start
    except BaseException as error:
        log('STOPPED_PRESERVE_PARTIAL', value, str(error))
        raise
