"""Compact status only; never load GT or dense arrays."""
import argparse
import json
import pathlib
import sys
import time
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read
from resource_guard import snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--after', type=int, default=-1)
    parser.add_argument('--wait', type=float, default=0)
    args = parser.parse_args()
    started = time.monotonic()
    while True:
        outcomes = read(ROOT / 'OUTCOMES.json') if (ROOT / 'OUTCOMES.json').exists() else []
        if len(outcomes) > args.after or (ROOT / 'SCHEDULE_STOPPED.json').exists() or time.monotonic() - started >= min(args.wait, 45):
            break
        time.sleep(1)
    active = []
    for out in (ROOT / 'outputs').iterdir():
        if not out.is_dir() or (out / 'TERMINAL.json').exists():
            continue
        row = dict(task=out.name)
        if (out / 'PROGRESS.json').exists():
            try:
                row.update(read(out / 'PROGRESS.json'))
            except json.JSONDecodeError:
                pass
        if (out / 'ONLINE_SEAL.json').exists():
            row['stage'] = 'FINAL_BA_OR_FILLER'
        active.append(row)
    result = dict(terminal_conditions=len(outcomes), complete=sum(r['status'] == 'COMPLETE' for r in outcomes),
                  latest_terminals=outcomes[-2:], active=active,
                  schedule_stopped=(ROOT / 'SCHEDULE_STOPPED.json').exists(),
                  all_terminal=(ROOT / 'SCHEDULE_COMPLETE.json').exists(),
                  host_GiB={k: round(v / 1024**3, 3) for k, v in snapshot().items()})
    for name in ['scheduler.first.stderr.log', 'scheduler.continuation.stderr.log']:
        path = ROOT / 'logs' / name
        if path.exists() and path.stat().st_size:
            result[name] = path.read_text(errors='replace')[-1800:]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
