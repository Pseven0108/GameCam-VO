"""Local TensorBoard sidecar. It never writes to, signals, or imports the experiment.

Engineering scalars come from the existing local monitor. Native event files and
completed timing receipts are mirrored through read-only SSH at most every 120s.
No trajectory scoring, Tensor snapshots, model imports, or GPU calls are used.
"""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import json
import math
import os
import re
import sys
import time

from tensorboard.compat.proto.event_pb2 import Event
from tensorboard.compat.proto.summary_pb2 import Summary, SummaryMetadata
from tensorboard.summary.writer.event_file_writer import EventFileWriter

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R6_20261129'
LOGDIR = BASE.parent / 'TASK011E_TENSORBOARD_READONLY_20261128' / 'events'
STATE = BASE / 'BRIDGE_STATE.json'
POLL_SECONDS = 5
MIRROR_SECONDS = 120
STOP = BASE / 'STOP_LOCAL_VISUALIZATION'


def read_json(path):
    # The existing monitor writes small JSON files in place. A concurrent write
    # is skipped and read again on the next poll; the source is never edited.
    return json.loads(path.read_bytes())


def save_json(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    os.replace(temp, path)


def scalar(writer, tag, value, step, when):
    if value is not None and math.isfinite(float(value)):
        writer.add_event(Event(wall_time=when, step=int(step),
            summary=Summary(value=[Summary.Value(tag=tag, simple_value=float(value))])))


def text(writer, tag, value, step=0):
    from tensorboard.util.tensor_util import make_tensor_proto
    metadata = SummaryMetadata(plugin_data=SummaryMetadata.PluginData(plugin_name='text'))
    writer.add_event(Event(wall_time=time.time(), step=step, summary=Summary(value=[
        Summary.Value(tag=tag, tensor=make_tensor_proto([value], dtype=7), metadata=metadata)])))


def progress_scalars(data, writer):
    when = float(data['when_unix'])
    step = int(when)
    gib = 1024 ** 3
    values = {
        'progress/completed_runs': data.get('terminal'),
        'progress/completion_percent': 100 * data['terminal'] / 285,
        'progress/entered_runs': data.get('unique_jobs_entered'),
        'progress/successful_runs': data.get('complete'),
        'progress/initialization_failures': data.get('initialization_failed'),
        'progress/engineering_failures': data.get('engineering_failed'),
        'storage/remote_free_GiB': data['disk_free_bytes'] / gib,
        'storage/required_floor_GiB': 10,
        'snapshots/verified_count': data.get('snapshots_verified'),
        'snapshots/archived_files_acknowledged': data.get('archives_acknowledged'),
        'snapshots/compressed_logical_GiB': data.get('snapshot_compressed_bytes', 0) / gib,
        'current_run/BA_calls': data.get('native_ba_calls'),
    }
    gpu = re.findall(r'[\d.]+', data.get('gpu', ''))
    if len(gpu) == 3:
        values.update(zip(('gpu/utilization_percent', 'gpu/used_MiB', 'gpu/free_MiB'), map(float, gpu)))
    frame = re.findall(r'(\d+)/64', data.get('stderr_tail') or '')
    if frame:
        values['current_run/input_frame'] = int(frame[-1])
    job = data.get('latest_job') or {}
    if job.get('started_unix'):
        values['current_run/elapsed_minutes'] = max(0, when - job['started_unix']) / 60
    snap = data.get('last_snapshot') or {}
    for field, tag in (
        ('observer_wall_seconds', 'snapshots/latest_capture_and_verify_seconds'),
        ('complete_restore_validation_seconds', 'snapshots/latest_restore_seconds'),
        ('archive_backpressure_seconds', 'snapshots/latest_archive_wait_seconds'),
    ):
        if snap.get(field) is not None:
            values[tag] = snap[field]
    canary = data.get('CANARY_ENGINEERING_HEALTH.json')
    if canary:
        values['engineering/canary_pass'] = int(canary.get('status') == 'PASS')
    for tag, value in values.items():
        scalar(writer, tag, value, step, when)


REMOTE_READ_CODE = r'''
from pathlib import Path
import base64,hashlib,json,time
root=Path(__TASK__)
known=__KNOWN__
done=set(__DONE__)
files=[];jobs=[];transfer_bytes=0
for seed in ('43','44','45'):
 base=root/'runs'/seed
 if not base.exists():continue
 for window in sorted(base.iterdir()):
  if not window.is_dir():continue
  for arm in ('A0','A1','A4','A5','A7'):
   native=window/arm/'native'
   for f in sorted(native.glob('events.out.tfevents.*')):
    st=f.stat();rel=f.relative_to(root).as_posix()
    if known.get(rel)==[st.st_size,st.st_mtime_ns]:continue
    if st.st_size>16*1024**2 or transfer_bytes+st.st_size>4*1024**2:continue
    with f.open('rb') as stream:raw=stream.read(st.st_size)
    transfer_bytes+=len(raw)
    files.append(dict(relative_path=rel,bytes=len(raw),mtime_ns=st.st_mtime_ns,
     sha256=hashlib.sha256(raw).hexdigest(),data_b64=base64.b64encode(raw).decode('ascii')))
for folder in sorted((root/'execution_ledger').iterdir()):
 if not folder.is_dir() or folder.name in done:continue
 a=folder/'ATTEMPT.json';t=folder/'TERMINAL.json'
 if not a.is_file() or not t.is_file():continue
 attempt=json.loads(a.read_text());terminal=json.loads(t.read_text())
 row={k:attempt.get(k) for k in ('job_key','order','seed','arm','window','environment','started_unix')}
 row.update(status=terminal['status'],finished_unix=terminal.get('finished_unix'),
  reused_R3=folder.is_symlink())
 jobs.append(row)
print(json.dumps(dict(when_unix=time.time(),files=files,jobs=jobs,transferred_event_bytes=transfer_bytes)))
'''


def mirror(state):
    # Only this optional mirror uses SSH; the 5s scalar loop is entirely local.
    sys.path.insert(0, str(SOURCE))
    from remote_control import REMOTE_TASK, remote
    code = REMOTE_READ_CODE.replace('__TASK__', repr(REMOTE_TASK)).replace(
        '__KNOWN__', repr(state['event_files'])).replace('__DONE__', repr(list(state['jobs'])))
    payload = json.loads(remote(code, timeout=25))
    for row in payload['files']:
        rel = PurePosixPath(row['relative_path'])
        if rel.is_absolute() or '..' in rel.parts or rel.parts[0] != 'runs' or not rel.name.startswith('events.out.tfevents.'):
            raise ValueError('Unexpected event-file path')
        raw = base64.b64decode(row['data_b64'], validate=True)
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('Mirrored event hash mismatch')
        target = LOGDIR / 'native_R6' / Path(*rel.parts[1:])
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            old = target.read_bytes()
            if raw.startswith(old):
                with target.open('ab') as out:
                    out.write(raw[len(old):])
            else:
                temp = target.with_suffix(target.suffix + '.mirror_tmp')
                temp.write_bytes(raw)
                os.replace(temp, target)
        else:
            target.write_bytes(raw)
        state['event_files'][row['relative_path']] = [row['bytes'], row['mtime_ns']]
    for row in payload['jobs']:
        state['jobs'][row['job_key']] = row
    state['last_mirror_unix'] = payload['when_unix']
    state['mirror_error'] = None
    save_json(BASE / 'MIRROR_RECEIPT.json', dict(
        when_unix=payload['when_unix'], native_event_files=len(state['event_files']),
        completed_timing_receipts=len(state['jobs']), transferred_event_bytes=payload['transferred_event_bytes'],
        remote_writes=0, model_imports=0, GT_scoring=0))


def main():
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    state = read_json(STATE) if STATE.exists() else dict(
        last_progress_unix=0, event_files={}, jobs={}, durations_written=[], last_mirror_unix=0)
    writer = EventFileWriter(str(LOGDIR / 'engineering_monitor_R6'), flush_secs=5, filename_suffix='.local_readonly')
    text(writer, 'readme', 'Local read-only engineering monitor, derived from existing TASK011E R6 logs. '
         'Native event files are mirrored separately without changing their content. '
         'No ATE/RPE, ranking, residual, or GT score is inferred from progress. '
         'Runtime includes snapshot collection and verification overhead. '
         'The experiment, RNG, execution order, model environments and server are unchanged.')
    duration_writers = {}
    last_mirror_attempt = 0
    last_receiver = 0
    try:
        while not STOP.exists():
            for path in sorted((SOURCE / 'progress').glob('*.json')):
                try:
                    data = read_json(path)
                    if data['when_unix'] <= state['last_progress_unix']:
                        continue
                    progress_scalars(data, writer)
                    state['last_progress_unix'] = data['when_unix']
                except (OSError, ValueError, KeyError):
                    continue
            try:
                receiver = read_json(SOURCE / 'RECEIVER_R6_PROGRESS.json')
                if receiver['when_unix'] > last_receiver:
                    for key, tag, scale in (
                        ('completed', 'archive/receiver_completed_files', 1),
                        ('local_free_bytes', 'archive/local_free_GiB', 1024 ** 3),
                    ):
                        scalar(writer, tag, receiver.get(key, 0) / scale,
                               int(receiver['when_unix']), receiver['when_unix'])
                    last_receiver = receiver['when_unix']
            except (OSError, ValueError, KeyError):
                pass
            now = time.time()
            scalar(writer, 'health/source_log_age_seconds', max(0, now - state['last_progress_unix']), int(now), now)
            if now - last_mirror_attempt >= MIRROR_SECONDS:
                last_mirror_attempt = now
                try:
                    mirror(state)
                except Exception as exc:
                    state['mirror_error'] = f'{type(exc).__name__}: {str(exc)[:160]}'
                    print(json.dumps({'mirror_warning': state['mirror_error']}), flush=True)
            written = set(state['durations_written'])
            for key, row in state['jobs'].items():
                if key in written or row['status'] not in ('COMPLETE', 'INITIALIZATION_FAILED'):
                    continue
                if row.get('finished_unix') is None or row.get('started_unix') is None:
                    continue
                arm = row['arm']
                if arm not in duration_writers:
                    duration_writers[arm] = EventFileWriter(str(LOGDIR / 'durations_R6' / arm), flush_secs=5)
                scalar(duration_writers[arm], 'runtime/end_to_end_seconds',
                       row['finished_unix'] - row['started_unix'], int(row['order']), row['finished_unix'])
                written.add(key)
            state['durations_written'] = sorted(written)
            state.update(updated_unix=time.time(), pid=os.getpid(), read_only_remote=True,
                         current_stage_modified=False, GPU_calls=0)
            save_json(STATE, state)
            writer.flush()
            for item in duration_writers.values():
                item.flush()
            time.sleep(POLL_SECONDS)
    finally:
        writer.close()
        for item in duration_writers.values():
            item.close()


if __name__ == '__main__':
    main()
