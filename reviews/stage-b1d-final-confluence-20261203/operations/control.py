"""Task-specific SSH transport. Imports have no connection or mutation effects."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REMOTE = '/root/rivermind-data/STAGE_B1D_FINAL_CONFLUENCE_20261203'
HIST = '/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912'
PYTHON = '/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python'
SSH = r'C:\Windows\System32\OpenSSH\ssh.exe'
SCP = r'C:\Windows\System32\OpenSSH\scp.exe'
KEY = '<local-SSH-key-path>'
HOST = '<redacted-remote-host>'


def remote(code, python='python3', timeout=180):
    args = [SSH, '-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-o', 'ConnectTimeout=15', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=4', '-p', '30819', HOST, python, '-']
    p = subprocess.run(args, input=code, text=True, encoding='utf-8',
                       capture_output=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f'SSH exit {p.returncode}: {p.stderr[-5000:]}\n{p.stdout[-5000:]}')
    return p.stdout


def transfer(source, dest, download=False):
    args = [SCP, '-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
            '-P', '30819']
    args += [HOST + ':' + source, str(dest)] if download else [str(source), HOST + ':' + dest]
    subprocess.run(args, check=True, timeout=1800)


def write(path, obj):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')


def fetch():
    code = '''
import pathlib,json,hashlib,os,shutil,subprocess
hist=pathlib.Path(HIST)
source=hist/'source'
files={}
for p in source.rglob('*'):
 if p.is_file() and p.suffix in ('.py','.yaml','.yml') and not any(x in p.parts for x in ('.git','__pycache__')):
  rel=p.relative_to(source).as_posix(); b=p.read_bytes();files[rel]={'text':b.decode('utf-8'),'sha256':hashlib.sha256(b).hexdigest()}
extras={}
for p in list((hist/'runtime').glob('*.py'))+[hist/'RUNTIME_SHA256.json']:
 if p.is_file():extras[p.name]=p.read_text()
so=[]
for p in source.rglob('*.so'):
 so.append({'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
print(json.dumps({'files':files,'extras':extras,'so':so,'source':str(source),'source_resolved':str(source.resolve()),'baselines':[str(p) for p in (hist/'baselines').glob('*')],'disk_free':shutil.disk_usage(hist).free}))
'''.replace('HIST', repr(HIST))
    data = json.loads(remote(code))
    for name, value in data.pop('files').items():
        p = HERE/'source_reference'/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value['text'], encoding='utf-8')
    for name, value in data.pop('extras').items():
        p=HERE/'historical_runtime'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(value,encoding='utf-8')
    write(HERE/'SOURCE_PREFLIGHT.json',data)
    print(json.dumps(data,indent=2))


def environment():
    code='''
import sys,os,json,pathlib,subprocess,hashlib,importlib.metadata as md
import torch
packages={d.metadata.get('Name','unknown'):d.version for d in md.distributions()}
print(json.dumps({'python':sys.executable,'version':sys.version,'torch':torch.__version__,'cuda':torch.version.cuda,'device':torch.cuda.get_device_name(0),'capability':torch.cuda.get_device_capability(0),'bf16':torch.cuda.is_bf16_supported(),'packages':packages,'gpu':subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,memory.total,memory.used,memory.free,driver_version','--format=csv'],text=True),'memory':pathlib.Path('/proc/meminfo').read_text(),'cgroup_memory_max':pathlib.Path('/sys/fs/cgroup/memory.max').read_text() if pathlib.Path('/sys/fs/cgroup/memory.max').exists() else None},indent=2))
'''
    data=json.loads(remote(code,python=PYTHON))
    write(HERE/'ENVIRONMENT_PREFLIGHT.json',data)
    print(json.dumps({k:v for k,v in data.items() if k not in ('packages','memory')},indent=2))
    print('packages',len(data['packages']))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['fetch','environment']);args=ap.parse_args()
    fetch() if args.action=='fetch' else environment()
