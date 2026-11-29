"""Verify the local TensorBoard actually serves R11 scalar records."""
from pathlib import Path
import json
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen

BASE = Path(__file__).resolve().parent
HTTP = 'http://127.0.0.1:16006'


def get(path):
    with urlopen(HTTP + path, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError('Local TensorBoard HTTP failure')
        return json.load(response)


def main():
    tags = get('/data/plugin/scalars/tags')
    proof = []
    for run, available in tags.items():
        if run == 'engineering_monitor_R11':
            tag = 'progress/successful_runs'
        elif run.replace('\\', '/').startswith('online_ATE_A0_BA_sources_R11/'):
            tag = 'ATE_subset/Sim3_RMSE_VIPER_units'
        elif run.replace('\\', '/').startswith('METHOD_COLORS_R5/'):
            tag = 'method_comparison/ATE_Sim3_RMSE'
        else:
            continue
        if tag not in available:
            raise ValueError('Expected scalar missing from run: ' + run)
        points = get('/data/plugin/scalars/scalars?' + urlencode(dict(run=run, tag=tag, format='json')))
        if not points:
            raise ValueError('Empty scalar stream: ' + run)
        proof.append(dict(run=run, tag=tag, points=len(points), latest=points[-1]))
    if not any(p['run'] == 'engineering_monitor_R11' for p in proof):
        raise ValueError('R11 progress stream not loaded')
    if not any('online_ATE_A0_BA_sources_R11' in p['run'] for p in proof):
        raise ValueError('R11 keyframe subset stream not loaded')
    if sum(p['run'].replace('\\', '/').startswith('METHOD_COLORS_R5/') for p in proof) != 5:
        raise ValueError('Not all five comparison methods are served')
    result = dict(status='PASS', when_unix=time.time(), http=HTTP, scalar_streams=proof,
        browser_rendering_verified=False, API_scalar_content_verified=True,
        remote_writes=0, GPU_calls=0, Torch_imported='torch' in sys.modules)
    (BASE / 'TENSORBOARD_HTTP_VERIFICATION.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
