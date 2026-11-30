"""Bookkeeping for a bounded MoGe-2 common-support prior pilot."""
import csv
import hashlib
import importlib.util
import json
import pathlib
import sys

ROOT=pathlib.Path(__file__).resolve().parent


def localpath(path):
    value=str(path)
    if sys.platform!='win32':
        value=value.replace('D:\\','/mnt/d/').replace('D:/','/mnt/d/').replace('\\','/')
    return pathlib.Path(value)


def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8-sig'))


def write(path,value):
    path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def sha(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open('rb') as handle:
        for data in iter(lambda:handle.read(2**20),b''):h.update(data)
    return h.hexdigest()


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def plan():return read(ROOT/'PROTOCOL.json')


def window_info(name):return next(w for w in plan()['windows'] if w['window']==name)


def verify_lock():
    for row in read(ROOT/'INPUT_LOCK.json')['files']:
        if sha(localpath(row['path']))!=row['sha256']:raise RuntimeError('Frozen input drift: '+row['path'])


def save_table(path,rows):
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with pathlib.Path(path).open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=keys);writer.writeheader();writer.writerows(rows)

