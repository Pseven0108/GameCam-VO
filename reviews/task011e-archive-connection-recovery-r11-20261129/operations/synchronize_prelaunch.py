"""Update only prelaunch test metadata and its hash closure, retaining first revision."""
import base64
import hashlib
import json
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
TASK=BASE/'repo/experiments/TASK011E'
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic,sha

def main():
    if (BASE/'PRELAUNCH_UPDATE.json').exists():raise FileExistsError('One prelaunch update only')
    prep=json.loads((BASE/'R11_PREPARATION.json').read_text(encoding='utf-8'))
    old=json.loads((BASE/'DEPLOYMENT_FILES.json').read_text(encoding='utf-8'));new=json.loads(json.dumps(old));changed=[]
    allowed={'test_recovery_prefix.py','configs/IMPLEMENTATION_LOCK.json','configs/FROZEN_EXPERIMENT_PROTOCOL.json','RUNTIME_AUTHORIZATION.json'}
    for row in new['files']:
        p=TASK/row['path'];current=sha(p)
        if current!=row['sha256']:
            if row['path'] not in allowed:raise ValueError('Unexpected prelaunch mutation '+row['path'])
            changed.append(dict(path=row['path'],before_sha256=row['sha256'],sha256=current,bytes=p.stat().st_size,data_b64=base64.b64encode(p.read_bytes()).decode()))
            row.update(sha256=current,bytes=p.stat().st_size)
    code=r'''
import base64,hashlib,json,pathlib,shutil,time,sys
root=pathlib.Path(__ROOT__);task=root/'repo/experiments/TASK011E'
assert not (root/'SERVICE_START.json').exists(),'Never mutate a started attempt'
backup=root/'prelaunch_initial_revision';backup.mkdir(exist_ok=False)
rows=json.load(sys.stdin)
for row in rows:
 p=task/row['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==row['before_sha256']
 b=backup/row['path'];b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,b)
 raw=base64.b64decode(row['data_b64']);assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
 p.write_bytes(raw)
print(json.dumps(dict(status='PRELAUNCH_METADATA_UPDATED',files=[{k:v for k,v in r.items() if k!='data_b64'} for r in rows],model_started=False,when_unix=time.time())))
'''.replace('__ROOT__',repr(prep['remote_root']))
    value=json.loads(remote(code,json.dumps(changed).encode(),timeout=90));atomic(BASE/'DEPLOYMENT_FILES_INITIAL.json',old)
    new.update(prelaunch_metadata_revision=1,initial_package_sha256=old['sha256'])
    atomic(BASE/'DEPLOYMENT_FILES.json',new);atomic(BASE/'PRELAUNCH_UPDATE.json',value)
    print(json.dumps(value,indent=2))

if __name__=='__main__':main()
