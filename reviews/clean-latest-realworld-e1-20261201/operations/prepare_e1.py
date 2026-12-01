"""Build and deploy an independent four-sequence runtime, no model start."""
import base64,hashlib,io,json,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'REALWORLD_7SEQ_SERVER_20261201'
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
OLD_ROOT=json.loads((OLD/'MIGRATION_PREPARATION.json').read_text())['remote_root']
NEW_ROOT='/root/rivermind-data/CLEAN_LATEST_REALWORLD_E1_20261201'

def main():
 rt=HERE/'runtime';rt.mkdir(exist_ok=True)
 for name in ('run_one.py','launch_droidw.py','storage_io.py'):
  text=(OLD/'runtime'/name).read_text()
  if name=='launch_droidw.py':text=text.replace('storage_guard();offline_cache()','storage_guard();offline_cache()\n from e1_observer import install\n install()')
  (rt/name).write_text(text,encoding='utf-8')
 (rt/'e1_observer.py').write_bytes((HERE/'e1_observer.py').read_bytes())
 text=(OLD/'runtime/run_remote.py').read_text()
 (rt/'run_remote.py').write_text(text,encoding='utf-8')
 files={p.name:base64.b64encode(p.read_bytes()).decode() for p in rt.glob('*.py')}
 code=r'''
import sys,json,pathlib,shutil,base64,hashlib
r=json.loads(sys.stdin.buffer.read());old=pathlib.Path(r['old']);root=pathlib.Path(r['new'])
if root.exists():raise RuntimeError('Independent runtime already exists')
if shutil.disk_usage(old).free<10*1024**3+128*1024**2:raise RuntimeError('Storage admission')
root.mkdir()
for n in ('runtime','evidence','runs','staging','results'): (root/n).mkdir()
for n in ('source','torch_cache','prior_sources','manifests'):
 p=old/n
 if p.exists():(root/n).symlink_to(p,target_is_directory=True)
(root/'scripts').symlink_to(root/'runtime',target_is_directory=True)
for n,v in r['files'].items():
 if pathlib.Path(n).name!=n:raise RuntimeError('Invalid name')
 (root/'runtime'/n).write_bytes(base64.b64decode(v))
print(json.dumps({'remote_root':str(root),'original_root':str(old),'isolated_files':{n:hashlib.sha256((root/'runtime'/n).read_bytes()).hexdigest() for n in r['files']},'free':shutil.disk_usage(root).free,'GPU_started':False}))
'''
 result=json.loads(remote(code,json.dumps({'old':OLD_ROOT,'new':NEW_ROOT,'files':files}).encode(),timeout=90))
 atomic(HERE/'MIGRATION_PREPARATION.json',result)
 (HERE/'LOCAL_DATA_TRANSFER_MANIFEST.json').write_bytes((OLD/'LOCAL_DATA_TRANSFER_MANIFEST.json').read_bytes())
 # Reuse tested controller and verified staging/receiver in this new root.
 for name in ('control.py','artifacts.py','evaluate_canary.py'):(HERE/name).write_bytes((OLD/name).read_bytes())
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
