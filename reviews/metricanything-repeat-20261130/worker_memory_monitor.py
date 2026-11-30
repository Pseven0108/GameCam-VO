"""External /proc sampling, without Torch imports or changes to native state."""
import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent


def read_kib_fields(path):
    result = {}
    try:
        lines = path.read_text().splitlines()
    except (FileNotFoundError, ProcessLookupError):
        return result
    for line in lines:
        parts = line.split()
        if len(parts) == 3 and parts[1].isdigit() and parts[2] == 'kB':
            result[parts[0].rstrip(':')] = int(parts[1]) * 1024
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--window', required=True)
    parser.add_argument('--arm', required=True)
    parser.add_argument('--seed', required=True, type=int)
    args = parser.parse_args()
    name = args.window + '__' + args.arm + '_seed' + str(args.seed) + '_001'
    process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'run_native.py'), *sys.argv[1:]], cwd=ROOT)
    started = time.monotonic()
    with (ROOT / 'logs' / (name + '_linux_memory.jsonl')).open('x', encoding='utf-8') as handle:
        while process.poll() is None:
            own = read_kib_fields(pathlib.Path('/proc') / str(process.pid) / 'status')
            machine = read_kib_fields(pathlib.Path('/proc/meminfo'))
            row = dict(elapsed_seconds=time.monotonic() - started, worker_pid=process.pid,
                       worker_memory_bytes={k: v for k, v in own.items() if k.startswith('Vm') or k.startswith('Rss')},
                       linux_memory_bytes={k: machine[k] for k in ['MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'] if k in machine})
            handle.write(json.dumps(row) + '\n')
            handle.flush()
            time.sleep(.5)
    raise SystemExit(process.returncode if process.returncode >= 0 else 128 - process.returncode)


if __name__ == '__main__':
    main()
