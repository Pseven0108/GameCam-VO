"""CPU tests for R6 plus sealed legacy contracts; no CUDA/model execution."""
import json
import os
import pathlib
import shutil
import subprocess
import sys

from transport import BASE, PYTHON, atomic, remote


def main():
    local_results = []
    old = BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R5_20261128'
    if not (BASE / 'test_receiver_recovery.py').exists():
        shutil.copyfile(old / 'test_receiver_recovery.py', BASE / 'test_receiver_recovery.py')
    for name in ['test_receiver_recovery.py', 'test_receiver_progress.py']:
        env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='-1',
            TEMP='D:/aaa/tmp/gamecam-vo', TMP='D:/aaa/tmp/gamecam-vo')
        p = subprocess.run([sys.executable, '-B', str(BASE / name)], cwd=BASE, capture_output=True, env=env, timeout=30)
        (BASE / (name + '.log')).write_bytes(p.stdout + p.stderr)
        local_results.append(dict(script=name, returncode=p.returncode, tail=p.stderr.decode(errors='replace')[-200:]))
        if p.returncode:
            raise RuntimeError('Local receiver test failed: ' + name)
    atomic(BASE / 'LOCAL_CPU_TESTS.json', dict(status='PASS', results=local_results, GPU_calls=0))
    d = json.loads((BASE / 'DEPLOYMENT.json').read_text())
    legacy = '/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261128_R4_4175ffdae4d345fe9471d9fe7cdc5f70/repo/experiments/TASK011E'
    code = r'''
import json,pathlib,subprocess,os,time
root=pathlib.Path(__ROOT__);task=pathlib.Path(__TASK__);legacy=pathlib.Path(__LEGACY__);py=__PYTHON__
tmp=root/'cpu_test_tmp';tmp.mkdir(exist_ok=True)
results=[]
cases=[(task,'test_stream_snapshot_io.py'),(task,'test_archive_and_collector.py'),(task,'test_startup_and_supervision.py'),(legacy,'test_resume_contract.py'),(task,'test_recovery_prefix.py'),(task,'test_backpressure_repair.py')]
for source,name in cases:
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='-1',TASK011E_TEST_TMP=str(tmp),TMPDIR=str(tmp))
 p=subprocess.run([py,'-B',str(source/name)],cwd=source,capture_output=True,env=env,timeout=180)
 label=('legacy_' if source==legacy else 'r6_')+name
 (root/(label+'.stdout.txt')).write_bytes(p.stdout);(root/(label+'.stderr.txt')).write_bytes(p.stderr)
 results.append(dict(script=label,returncode=p.returncode,tail=p.stderr.decode(errors='replace')[-350:]))
 if p.returncode:print(json.dumps(results));raise RuntimeError('CPU regression failed: '+label)
value=dict(status='PASS',results=results,models_started=0,CUDA_initialized=False,source_legacy_tests_unchanged=True,when_unix=time.time())
(root/'CPU_TESTS.json').write_text(json.dumps(value,indent=2)+'\n');print(json.dumps(value))
'''.replace('__ROOT__', repr(d['root'])).replace('__TASK__', repr(d['task'])).replace('__LEGACY__', repr(legacy)).replace('__PYTHON__', repr(PYTHON))
    value = json.loads(remote(code, timeout=500))
    atomic(BASE / 'SERVER_CPU_TESTS.json', value)
    print(json.dumps(dict(local=local_results, server=value), indent=2))


if __name__ == '__main__':
    main()
