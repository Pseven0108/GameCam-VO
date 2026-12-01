"""Read-only preflight for the bounded four-sequence E1 follow-up."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'REALWORLD_7SEQ_SERVER_20261201'
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
CODE=r'''
import json,pathlib,subprocess,shutil,hashlib,os
root=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
def cmd(a):
 p=subprocess.run(a,capture_output=True,text=True,timeout=30);return dict(rc=p.returncode,out=p.stdout,err=p.stderr[-1000:])
files={}
for rel in ('source/src/frontend.py','source/src/slam.py','source/src/utils/datasets.py','runtime/launch_droidw.py','runtime/run_one.py','runtime/run_remote.py'):
 p=root/rel;files[rel]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
priors=[]
for parent in (pathlib.Path('/root/rivermind-data'),pathlib.Path('/opt')):
 for b,ds,fs in os.walk(parent):
  rel=pathlib.Path(b).relative_to(parent)
  if len(rel.parts)>7:ds[:]=[];continue
  ds[:]=[d for d in ds if d not in ('envs','datasets','staging','results','runs','outputs','.git','node_modules','site-packages','publication','received','snapshots')]
  if 'UniDepth' in pathlib.Path(b).name or any('unidepth' in n.lower() and n.endswith(('.pt','.pth','.safetensors')) for n in fs):
   priors.append({'path':b,'files':[n for n in fs if n.endswith(('.pt','.pth','.safetensors','.json'))]})
print(json.dumps({'gpu':cmd(['nvidia-smi','--query-gpu=name,memory.free,memory.total,uuid','--format=csv,noheader']),
 'compute':cmd(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader']),
 'disk':dict(zip(('total','used','free'),shutil.disk_usage(root))),
 'shm':dict(zip(('total','used','free'),shutil.disk_usage('/dev/shm'))),
 'files':files,'prior_candidates':priors,'root':str(root),
 'previous_complete_runs':sum((p/'attempt.json').is_file() and json.loads((p/'attempt.json').read_text()).get('status')=='COMPLETE' for p in (root/'runs').iterdir())}))
'''
if __name__=='__main__':
 r=json.loads(remote(CODE,timeout=120));atomic(HERE/'SERVER_READONLY_PREFLIGHT.json',r);print(json.dumps(r,indent=2))
