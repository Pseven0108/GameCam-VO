"""Task-private paths and integrity helpers; no remote-server interface."""
import hashlib
import json
import os
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE_WIN = 'D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W'
EXT_SHA = 'de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc'



def path(value):
    value = str(value).replace('\\', '/')
    if os.name != 'nt' and value[:3].lower() == 'd:/':
        return pathlib.Path('/mnt/d/' + value[3:])
    return pathlib.Path(value)


def sha(filename):
    h = hashlib.sha256()
    with pathlib.Path(filename).open('rb') as handle:
        for block in iter(lambda: handle.read(4 * 1024 ** 2), b''):
            h.update(block)
    return h.hexdigest()


def read(filename):
    return json.loads(pathlib.Path(filename).read_text(encoding='utf-8'))


def write(filename, value):
    filename = pathlib.Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)
    temporary = filename.with_name(filename.name + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(filename)


def plan():
    return read(ROOT / 'PROTOCOL.json')


def window(name):
    return next(w for w in plan()['windows'] if w['window'] == name)


def manifest(name):
    return read(path(window(name)['data']) / 'INPUT_MANIFEST.json')


def verify_lock(execution=False):
    lock = read(ROOT / 'INPUT_LOCK.json')
    for row in lock['files']:
        p = path(row['path'])
        if not p.is_file() or p.stat().st_size != row['bytes'] or sha(p) != row['sha256']:
            raise RuntimeError('Input identity drift: ' + str(p))
    if execution:
        lock = read(ROOT / 'EXECUTION_CODE_LOCK.json')
        assert lock['protocol_sha256'] == sha(ROOT / 'PROTOCOL.json')
        for row in lock['files']:
            assert sha(ROOT / row['path'].replace('\\','/')) == row['sha256'], row['path']
    if shutil.disk_usage(ROOT).free < 10 * 1024 ** 3:
        raise RuntimeError('D: disk free space below 10 GiB')


def run_id(name, seed, arm):
    return f'{name}__seed{seed}__{arm}'
