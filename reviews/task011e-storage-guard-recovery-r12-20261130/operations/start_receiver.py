"""Start an isolated bounded-reconnect archive service, never a model."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import psutil

BASE=Path(__file__).resolve().parent
RECEIVER=BASE/'receiver/receiver_service.py'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--drain-r11',action='store_true');args=parser.parse_args()
    if args.drain_r11:
        old=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R11_20261129'
        target=json.loads((old/'targets/R11.json').read_text(encoding='utf-8'))
        target.update(label='R11_DRAIN_R12',receiver_id='r11-drain-r12-'+uuid.uuid4().hex)
        path=BASE/'targets/R11_DRAIN.json'
    else:
        path=BASE/'targets/R12.json';target=json.loads(path.read_text(encoding='utf-8'))
        if json.loads((BASE/'DEPLOYMENT.json').read_text(encoding='utf-8'))['status']!='DEPLOYED_NO_MODEL_STARTED':raise RuntimeError('R12 not deployed')
    receipt=BASE/('R11_DRAIN_RECEIVER_START.json' if args.drain_r11 else 'R12_RECEIVER_START.json')
    if receipt.exists():raise FileExistsError('Receiver already started once')
    for proc in psutil.process_iter(['cmdline']):
        try:
            cmd=proc.info['cmdline'] or []
            if str(RECEIVER) in cmd and str(path) in cmd:raise RuntimeError('Same receiver already running')
        except psutil.Error:pass
    if not Path(target['local_archive']).is_dir():raise FileNotFoundError('Canonical archive missing')
    if args.drain_r11:
        with path.open('x',encoding='utf-8') as f:json.dump(target,f,indent=2)
    with receipt.with_suffix('.stdout.log').open('xb') as out,receipt.with_suffix('.stderr.log').open('xb') as err:
        child=subprocess.Popen([sys.executable,'-B',str(RECEIVER),'--target',str(path)],cwd=RECEIVER.parent,
                               stdout=out,stderr=err,stdin=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
    value=dict(status='STARTED',pid=child.pid,started_unix=time.time(),target=str(path),**target,GPU_jobs_started=0,shutdown=False)
    with receipt.open('x',encoding='utf-8') as f:json.dump(value,f,indent=2)
    print(json.dumps(value,indent=2))

if __name__=='__main__':main()
