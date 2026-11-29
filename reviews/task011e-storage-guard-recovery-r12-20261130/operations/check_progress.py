"""Compact read-only progress with a complete evidence snapshot kept on D:."""
from pathlib import Path
import contextlib
import datetime
import io
import json
import re
import shutil
import time
import read_status

BASE=Path(__file__).resolve().parent

def main():
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream):read_status.main()
    raw=json.loads(stream.getvalue())
    result=dict(as_of=datetime.datetime.fromtimestamp(raw['when_unix'],datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        status='STOPPED' if raw['BATCH_STOPPED.json'] else ('ALL_TERMINAL' if raw['BATCH_TERMINAL.json'] else 'RUNNING'),
        successful_runs=134+raw['new_complete_count'],reused_algorithm_failures=5,terminal_runs=raw['terminal_unique_jobs'],total=285,
        engineering_failures=raw['new_engineering_failures'],algorithm_failures=raw['new_algorithm_failures'],
        active=[],remote_free_GiB=round(raw['disk_free_bytes']/1024**3,3),GPU=raw['gpu'],
        gpu_processes=raw['gpu_processes'],shutdown_authorized=False)
    for job in raw['active']:
        frames=re.findall(r'(\d+)/64',job.get('stderr_tail') or '')
        lines=(job.get('graphagg_tail') or '').splitlines();last={}
        for line in lines:
            try:event=json.loads(line)
            except json.JSONDecodeError:continue
            if event.get('event')=='graphagg_exit':last=event
        result['active'].append(dict(job_key=job['job_key'],order=int(job['order']),
            frames=int(frames[-1]) if frames else None,elapsed_minutes=round((raw['when_unix']-job['started_unix'])/60,2),
            last_GraphAgg_call=last.get('call_id'),last_GraphAgg_status=last.get('status'),
            last_GraphAgg_time=last.get('timestamp_utc'),exception=job['exception'],
            cache_equivalence=json.loads(job['native_cache_equivalence'])['status'] if job['native_cache_equivalence'] else None,
            tracking_complete=bool(job['tracking_complete'])))
    receiver=json.loads(raw['ARCHIVE_RECEIVER.json']) if raw['ARCHIVE_RECEIVER.json'] else {}
    result['archive_heartbeat_age_seconds']=round(raw['when_unix']-receiver.get('when_unix',0),1)
    result['archive_progress']=receiver.get('archive_progress')
    result['local_free_GiB']=round(shutil.disk_usage(BASE).free/1024**3,2)
    (BASE/'CURRENT_REPAIR_STATUS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
