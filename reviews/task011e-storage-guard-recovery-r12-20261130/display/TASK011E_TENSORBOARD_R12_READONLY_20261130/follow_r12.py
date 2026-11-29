"""Read existing R12 status into local TensorBoard; never signal the experiment."""
import argparse
import contextlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import time

os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
from tensorboard.compat.proto.event_pb2 import Event
from tensorboard.compat.proto.summary_pb2 import Summary
from tensorboard.summary.writer.event_file_writer import EventFileWriter

BASE = Path(__file__).resolve().parent
RECOVERY = BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R12_20261130'
sys.path.insert(0, str(RECOVERY))
import read_status
LOGDIR = BASE.parent / 'TASK011E_TENSORBOARD_READONLY_20261128' / 'events'
RECEIVER = BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R12_20261130' / 'receiver' / 'RECEIVER_R12_PROGRESS.json'


def atomic(path, value):
    temp = path.with_name(path.name + '.' + str(os.getpid()) + '.tmp')
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    os.replace(temp, path)


def values(data, receiver):
    out = {
        'progress/successful_runs': 134 + data['new_complete_count'],
        'progress/terminal_unique_runs': data['terminal_unique_jobs'],
        'progress/success_percent': 100 * (134 + data['new_complete_count']) / 285,
        'progress/total_planned': 285,
        'progress/reused_successful_runs': 134,
        'progress/R12_engineering_failures': len(data['new_engineering_failures']),
        'progress/R12_algorithm_failures': 5 + len(data['new_algorithm_failures']),
        'storage/remote_free_GiB': data['disk_free_bytes'] / 1024**3,
        'storage/safety_floor_GiB': 10,
        'archive/R12_completed_files': receiver.get('completed'),
        'archive/local_free_GiB': receiver.get('local_free_bytes', 0) / 1024**3,
        'archive/heartbeat_age_seconds': max(0, data['when_unix'] - receiver.get('when_unix', 0)),
        'health/batch_stopped': int(data.get('BATCH_STOPPED.json') is not None),
        'health/batch_terminal': int(data.get('BATCH_TERMINAL.json') is not None),
    }
    parts = [float(v) for v in re.findall(r'[\d.]+', data.get('gpu', ''))]
    if len(parts) == 3:
        out.update(zip(('gpu/used_MiB', 'gpu/free_MiB', 'gpu/utilization_percent'), parts))
    active = data.get('active', [])
    if active:
        job = active[0]
        out['current_run/order'] = int(job['order'])
        out['current_run/elapsed_minutes'] = max(0, data['when_unix'] - job['started_unix']) / 60
        frames = re.findall(r'(\d+)/64', job.get('stderr_tail') or '')
        if frames:
            out['current_run/input_frame'] = int(frames[-1])
    return out


def main(once=False):
    writer = EventFileWriter(str(LOGDIR / 'engineering_monitor_R12'), flush_secs=5,
                             filename_suffix='.local_readonly_R12')
    state = {'pid': os.getpid(), 'poll_seconds': 120, 'remote_writes': 0,
             'GPU_workloads_started': 0, 'experiment_signalled': False, 'errors': []}
    try:
        while not (BASE / 'STOP_LOCAL_MONITOR').exists():
            try:
                captured = io.StringIO()
                with contextlib.redirect_stdout(captured):
                    read_status.main()
                data = json.loads(captured.getvalue())
                try:
                    receiver = json.loads(RECEIVER.read_bytes())
                except (OSError, ValueError):
                    receiver = {}
                sample = values(data, receiver)
                for tag, value in sample.items():
                    if value is not None and math.isfinite(float(value)):
                        writer.add_event(Event(wall_time=data['when_unix'], step=int(data['when_unix']),
                            summary=Summary(value=[Summary.Value(tag=tag, simple_value=float(value))])))
                writer.flush()
                state.update(updated_unix=time.time(), source_unix=data['when_unix'],
                    Torch_imported='torch' in sys.modules, metrics=sample,
                    active_jobs=[x['job_key'] for x in data.get('active', [])],
                    last_error=None)
                atomic(BASE / 'STATE.json', state)
                print(json.dumps({'status': 'UPDATED', 'completed': sample['progress/successful_runs'],
                                  'active': state['active_jobs']}), flush=True)
            except Exception as error:
                state['last_error'] = {'when_unix': time.time(), 'type': type(error).__name__,
                                       'message': str(error)[:500]}
                state['errors'].append(state['last_error'])
                state['errors'] = state['errors'][-20:]
                atomic(BASE / 'STATE.json', state)
                if once:
                    raise
            if once:
                break
            # Short sleeps allow local visualization shutdown without signalling the model.
            for _ in range(120):
                if (BASE / 'STOP_LOCAL_MONITOR').exists():
                    break
                time.sleep(1)
    finally:
        writer.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    main(parser.parse_args().once)
