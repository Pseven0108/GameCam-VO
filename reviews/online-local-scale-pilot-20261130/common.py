"""Experiment bookkeeping; training data/GT are never imported by the tracker."""
import hashlib
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent


def localpath(path):
    value = str(path)
    if sys.platform != 'win32':
        value = value.replace('D:\\', '/mnt/d/').replace('D:/', '/mnt/d/').replace('\\', '/')
    return pathlib.Path(value)


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for data in iter(lambda: handle.read(2**20), b''):
            digest.update(data)
    return digest.hexdigest()


def write(path, value):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plan():
    return read(ROOT / 'PROTOCOL.json')


def verify_lock():
    for row in read(ROOT / 'INPUT_LOCK.json')['files']:
        if sha(localpath(row['path'])) != row['sha256']:
            raise RuntimeError('Frozen source/input changed: ' + row['path'])


def window_info(window):
    return next(row for row in plan()['windows'] if row['window'] == window)


def geometry_module():
    return load_module('reused_scale_math', localpath(plan()['reuse']['scale_math']))

