"""Signal a study worker only after exact script-identity verification."""
import json
import os
import pathlib
import signal
import sys


def matches_worker(raw, expected_script):
    arguments = raw.decode('utf-8', errors='replace').split('\0')
    return expected_script in arguments and any(pathlib.PurePosixPath(a).name == 'python3.10' for a in arguments[:1])


def main():
    pid = int(sys.argv[1])
    if pid <= 1 or pid == os.getpid():
        raise RuntimeError('Refusing invalid or self PID')
    expected = str(pathlib.Path(__file__).resolve().parent / 'run_native.py')
    target = pathlib.Path('/proc') / str(pid) / 'cmdline'
    if not target.exists():
        print(json.dumps(dict(status='ALREADY_EXITED', pid=pid)))
        return
    if not matches_worker(target.read_bytes(), expected):
        raise RuntimeError('Worker identity mismatch; no signal sent')
    os.kill(pid, signal.SIGTERM)
    print(json.dumps(dict(status='TERM_SENT_EXACT_STUDY_WORKER', pid=pid)))


if __name__ == '__main__':
    main()
