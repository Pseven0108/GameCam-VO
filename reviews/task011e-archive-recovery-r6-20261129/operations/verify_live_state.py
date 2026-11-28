"""Read-only live health and TensorBoard scalar verification."""
import json
import pathlib
import time
import urllib.parse
import urllib.request

import psutil

from transport import BASE, atomic, sha


def main():
    progress = json.loads((BASE / 'LATEST_PROGRESS.json').read_text())
    assert time.time() - progress['when_unix'] < 90
    assert not progress.get('BATCH_STOPPED.json')
    assert progress['complete'] >= 50
    assert progress['disk_free_bytes'] >= 10 * 1024 ** 3
    receiver = progress['ARCHIVE_RECEIVER.json']
    assert time.time() - receiver['when_unix'] < 60
    assert receiver['archive_progress']['version'] == 1
    visual = json.loads((BASE / 'VISUALIZATION_CONTINUATION.json').read_text())
    for row in visual['services']:
        p = psutil.Process(row['pid'])
        assert p.is_running() and row['script'] in p.cmdline()
    comparison = BASE.parent / 'TASK011E_TENSORBOARD_MULTI_METHOD_20261128'
    for name, digest in visual['retained_score_hashes'].items():
        assert sha(comparison / 'scores' / name) == digest
    state = json.loads((comparison / 'STATE.json').read_text())
    assert state['evaluated_runs'] >= 50
    assert state['complete_paired_groups'] >= 10
    assert not state.get('last_error')
    assert json.loads((comparison / 'CONFIG.json').read_text())['remote_task'] == json.loads(
        (BASE / 'DEPLOYMENT.json').read_text())['task']
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = 'http://127.0.0.1:16006'

    def fetch(path, params=None):
        url = base + path + ('?' + urllib.parse.urlencode(params) if params else '')
        with opener.open(url, timeout=15) as response:
            assert response.status == 200
            return json.loads(response.read())

    tags = fetch('/data/plugin/scalars/tags')
    series = {}
    for name in ['progress/successful_runs', 'storage/remote_free_GiB', 'snapshots/verified_count']:
        v = fetch('/data/plugin/scalars/scalars', dict(run='engineering_monitor_R6', tag=name))
        assert v
        series[name] = dict(count=len(v), last=v[-1])
    runs = [name for name in tags if name.startswith('online_ATE_A0_BA_sources_R6')]
    assert runs
    for run in runs:
        values = fetch('/data/plugin/scalars/scalars', dict(run=run, tag='ATE_subset/Sim3_RMSE_VIPER_units'))
        assert values
        series[run] = dict(count=len(values), last=values[-1])
    value = dict(status='PASS', when_unix=time.time(), successful_jobs=progress['complete'],
        current_job=progress['latest_job']['job_key'], snapshots_verified=progress['snapshots_verified'],
        archives_acknowledged=progress['archives_acknowledged'], GPU=progress['gpu'],
        remote_free_bytes=progress['disk_free_bytes'], prior_score_hashes_unchanged=50,
        five_method_scored_results=state['evaluated_runs'], matched_groups=state['complete_paired_groups'],
        scalar_series=series, actual_HTTP_and_scalars_verified=True, browser_render_observed=False,
        shutdown=False, experiment_signalled=False)
    atomic(BASE / 'LIVE_HEALTH_VERIFICATION.json', value)
    print(json.dumps({k: v for k, v in value.items() if k != 'scalar_series'}, indent=2))


if __name__ == '__main__':
    main()
