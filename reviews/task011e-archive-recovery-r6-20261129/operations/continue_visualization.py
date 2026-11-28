"""Switch only independent read-only viewers to the current R6 attempt."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

import psutil

from transport import BASE, atomic, sha

OPS = BASE.parent
TB = 'D:/aaa/envs/gamecam-tensorboard-readonly/Scripts/python.exe'


def launch(folder, script, receipt_name='SERVICE_R6.json', args=()):
    receipt = folder / receipt_name
    if receipt.exists():
        raise RuntimeError('Do not duplicate service: ' + str(receipt))
    with (folder / (script + '.r6.stdout.log')).open('xb') as out, \
         (folder / (script + '.r6.stderr.log')).open('xb') as err:
        child = subprocess.Popen([TB if script != 'monitor.py' else sys.executable, '-B',
                                  str(folder / script), *args], cwd=folder,
            stdout=out, stderr=err, stdin=subprocess.DEVNULL,
            env=dict(os.environ, CUDA_VISIBLE_DEVICES='-1', PYTHONUTF8='1',
                     TMP='D:/aaa/tmp/gamecam-vo', TEMP='D:/aaa/tmp/gamecam-vo'),
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP |
                          subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    value = dict(pid=child.pid, started_unix=time.time(), script=str(folder / script),
                 server_writes=0, model_imports=0, GPU_calls=0, experiment_signalled=False)
    atomic(receipt, value)
    return value


def main():
    switched = BASE / 'VISUALIZATION_CONTINUATION.json'
    if switched.exists():
        raise RuntimeError('Visualization already switched')
    prep = json.loads((BASE / 'PREPARATION.json').read_text())
    dep = json.loads((BASE / 'DEPLOYMENT.json').read_text())
    target = json.loads((BASE / 'targets/R6.json').read_text())
    requested = json.loads((BASE / 'OLD_VISUALIZERS_SWITCH_REQUEST.json').read_text())
    for old in requested['services'].values():
        for row in old['processes']:
            try:
                process = psutil.Process(row['pid'])
                if abs(process.create_time() - row['create_time']) < 0.01:
                    raise RuntimeError('Wait for old local viewer to exit safely: ' + str(row['pid']))
            except psutil.NoSuchProcess:
                pass
    services = []
    services.append(launch(BASE, 'monitor.py', 'MONITOR_SERVICE.json', ['--watch']))

    old = OPS / 'TASK011E_TENSORBOARD_R5_READONLY_20261128'
    new = OPS / 'TASK011E_TENSORBOARD_R6_READONLY_20261129'
    new.mkdir()
    code = (old / 'follow_logs.py').read_text().replace(
        'TASK011E_ARCHIVE_RECOVERY_R5_20261128', BASE.name).replace('R5', 'R6')
    code = code.replace('ARCHIVE_RECEIVER_PROGRESS.json', 'RECEIVER_R6_PROGRESS.json').replace(
        "('pending', 'archive/pending_files', 1)", "('completed', 'archive/receiver_completed_files', 1)")
    (new / 'follow_logs.py').write_text(code, encoding='utf-8')
    services.append(launch(new, 'follow_logs.py'))

    old = OPS / 'TASK011E_TENSORBOARD_KEYFRAME_ATE_READONLY_20261128'
    new = OPS / 'TASK011E_TENSORBOARD_KEYFRAME_ATE_R6_READONLY_20261129'
    new.mkdir()
    for name in ['follow_ate.py', 'pose_ate.py']:
        code = (old / name).read_text().replace('TASK011E_ARCHIVE_RECOVERY_R5_20261128', BASE.name)
        code = code.replace('online_ATE_A0_BA_sources_R5', 'online_ATE_A0_BA_sources_R6')
        (new / name).write_text(code, encoding='utf-8')
    cfg = json.loads((old / 'CONFIG.json').read_text())
    cfg.update(attempt_id=prep['attempt_id'], archive_root=target['local_archive'])
    atomic(new / 'CONFIG.json', cfg)
    services.append(launch(new, 'follow_ate.py'))

    comparison = OPS / 'TASK011E_TENSORBOARD_MULTI_METHOD_20261128'
    scores = {p.name: sha(p) for p in (comparison / 'scores').glob('*.json')}
    assert len(scores) == 50
    evidence = comparison / 'BEFORE_R6'
    evidence.mkdir()
    for name in ['CONFIG.json', 'STATE.json', 'SERVICE_START.json', 'follow_comparison.py']:
        shutil.copyfile(comparison / name, evidence / name)
    cfg = json.loads((comparison / 'CONFIG.json').read_text())
    cfg.update(attempt_id=prep['attempt_id'], archive_root=target['local_archive'],
               remote_task=dep['task'])
    atomic(comparison / 'CONFIG.json', cfg)
    code = (comparison / 'follow_comparison.py').read_text().replace(
        'TASK011E_ARCHIVE_RECOVERY_R5_20261128', BASE.name)
    # Keep the existing TensorBoard run name and all fifty immutable score receipts.
    (comparison / 'follow_comparison.py').write_text(code, encoding='utf-8')
    stop = comparison / 'STOP_LOCAL_COMPARISON'
    stop.unlink()
    assert all(sha(comparison / 'scores' / name) == digest for name, digest in scores.items())
    services.append(launch(comparison, 'follow_comparison.py'))
    value = dict(status='READ_ONLY_SERVICES_STARTED', services=services, retained_scores=50,
                 retained_score_hashes=scores, when_unix=time.time(), server_writes=0,
                 experiment_restarted=False, URL='http://127.0.0.1:16006/#custom_scalars',
                 comparison_scope='FINAL_BA_AND_FILLER_64FRAME_TRAJECTORIES',
                 online_scope='A0_PRE_BA_SOURCE_KEYFRAME_SUBSET_ONLY')
    atomic(switched, value)
    print(json.dumps(value, indent=2))


if __name__ == '__main__':
    main()
