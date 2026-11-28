"""Start the R6 CPU archive receiver before any new model attempt."""
import json
import pathlib
import subprocess
import sys
import time

from transport import BASE, atomic


def main():
    if (BASE / 'R6_RECEIVER_START.json').exists():
        raise FileExistsError('Receiver already started')
    target = BASE / 'targets/R6.json'
    with (BASE / 'R6_RECEIVER.stdout.log').open('xb') as o, (BASE / 'R6_RECEIVER.stderr.log').open('xb') as e:
        p = subprocess.Popen([sys.executable, '-B', str(BASE / 'receiver_service.py'), '--target', str(target)],
            cwd=BASE, stdout=o, stderr=e, stdin=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    value = dict(pid=p.pid, started_unix=time.time(), target=str(target), GPU_jobs_started=0, shutdown=False)
    atomic(BASE / 'R6_RECEIVER_START.json', value)
    print(json.dumps(value))


if __name__ == '__main__':
    main()
