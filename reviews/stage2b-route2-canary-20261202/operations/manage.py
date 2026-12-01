"""Local control/verified delivery for the explicitly approved 16-run Stage2A."""
import argparse
import hashlib
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from control import HERE,REMOTE,PYTHON,remote,transfer,write

SCRATCH='/root/STAGE2B_ROUTE2_CANARY_20261202_scratch'


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def status(name=None):
    code=f'''import pathlib,json,subprocess,os,shutil
root=pathlib.Path({REMOTE!r});scratch=pathlib.Path({SCRATCH!r})
active=json.loads((root/'ACTIVE_JOB.json').read_text()) if (root/'ACTIVE_JOB.json').exists() else None
name={name!r}
if name is None and active:name=active['sequence']+'__'+active['arm']+'__s43_'+active['attempt']
run=scratch/'runs'/name if name else None
attempt=json.loads((run/'attempt.json').read_text()) if run and (run/'attempt.json').exists() else None
active_matches=bool(active and name==active['sequence']+'__'+active['arm']+'__s43_'+active['attempt'])
pid=active['pid'] if active_matches else None
try:os.kill(pid,0);alive=True
except (ProcessLookupError,TypeError):alive=False
controller_log=(root/(name.replace('__s43_','__')+'.controller.log')) if name else None
log_exists=bool(controller_log and controller_log.exists())
log=(run/'stdout.log').read_text(errors='replace')[-3500:] if run and (run/'stdout.log').exists() else ''
controller=pathlib.Path(active['log']).read_text(errors='replace')[-1000:] if active_matches and pathlib.Path(active['log']).exists() else ''
print(json.dumps(dict(active=active,active_matches=active_matches,alive=alive,run_exists=bool(run and run.exists()),controller_log_exists=log_exists,attempt=attempt,tail=log,controller_tail=controller,root_free=shutil.disk_usage(scratch).free,data_free=shutil.disk_usage(root).free,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free,utilization.gpu','--format=csv,noheader'],text=True))))
'''
    return json.loads(remote(code))


def start(sequence,arm,attempt='a01'):
    assert arm in ('R2_M3D_PixelFinal','R2_DA3_PixelFinal','R2_DA3_ScaleTether')
    code=f'''import pathlib,subprocess,json,time
root=pathlib.Path({REMOTE!r});runtime=pathlib.Path({SCRATCH!r})/'runtime'
log=root/{(sequence+'__'+arm+'__'+attempt+'.controller.log')!r}
with log.open('x') as f:p=subprocess.Popen([{PYTHON!r},str(runtime/'run_one_remote.py'),'--sequence',{sequence!r},'--arm',{arm!r},'--attempt',{attempt!r}],stdout=f,stderr=subprocess.STDOUT,start_new_session=True,cwd=runtime)
record=dict(pid=p.pid,sequence={sequence!r},arm={arm!r},attempt={attempt!r},log=str(log),started=time.time())
(root/'ACTIVE_JOB.json').write_text(json.dumps(record,indent=2));print(json.dumps(record))
'''
    r=json.loads(remote(code));print('STARTED',sequence,arm,attempt,r['pid'],flush=True)
    return sequence+'__'+arm+'__s43_'+attempt


def upload_input(seq):
    meta=next(s for s in json.loads((HERE/'INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']==seq)
    exists=json.loads(remote(f"import pathlib,json;print(json.dumps((pathlib.Path({SCRATCH!r})/'inputs'/{seq!r}/'rgb').exists()))"))
    if exists:
        print('INPUT_EXISTS',seq,flush=True);return
    tarpath=HERE.parent/'STAGE2A_BA_PRIOR_CANARY_20261202'/'packages'/f'inputs_{seq}.tar';h=sha(tarpath)
    transfer(tarpath,SCRATCH+'/upload/'+tarpath.name)
    code=f'''import pathlib,hashlib,tarfile,json,shutil
scratch=pathlib.Path({SCRATCH!r});path=scratch/'upload'/{tarpath.name!r}
assert hashlib.sha256(path.read_bytes()).hexdigest()=={h!r}
assert shutil.disk_usage(scratch).free>2.7*1024**3
with tarfile.open(path) as t:
 for m in t.getmembers():
  p=pathlib.PurePosixPath(m.name);assert not p.is_absolute() and '..' not in p.parts
 t.extractall(scratch)
meta=next(s for s in json.loads((scratch/'runtime/INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']=={seq!r})
for row in meta['images']:
 p=scratch/'inputs'/{seq!r}/row['file'];assert hashlib.sha256(p.read_bytes()).hexdigest()==row['png_sha256']
path.unlink();print(json.dumps(dict(sequence={seq!r},frames_verified=meta['frames'],tar_sha256={h!r},root_free=shutil.disk_usage(scratch).free)))
'''
    r=json.loads(remote(code,timeout=300));write(HERE/'transfer_receipts'/f'input_{seq}.json',r);print('INPUT_VERIFIED',seq,r['frames_verified'],flush=True)


def deliver(name):
    local=HERE/'received'/name
    if (local/'DELIVERY_VERIFIED.json').exists():return json.loads((local/'DELIVERY_VERIFIED.json').read_text())
    code=f'''import pathlib,hashlib,tarfile,json
root=pathlib.Path({REMOTE!r});run=pathlib.Path({SCRATCH!r})/'runs'/{name!r}
seal=json.loads((run/'SEALED_SHA256.json').read_text())
for rel,row in seal.items():
 p=run/rel;assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],rel
folder=root/'deliveries';folder.mkdir(exist_ok=True);target=folder/{(name+'.tar')!r}
if not target.exists():
 with tarfile.open(target,'w') as archive:
  for p in run.rglob('*'):
   if p.is_file():archive.add(p,arcname=p.relative_to(run).as_posix(),recursive=False)
h=hashlib.sha256(target.read_bytes()).hexdigest();print(json.dumps(dict(tar=str(target),bytes=target.stat().st_size,sha256=h,files=len(seal))))
'''
    r=json.loads(remote(code,timeout=600));tarpath=HERE/'deliveries'/f'{name}.tar';tarpath.parent.mkdir(exist_ok=True)
    transfer(r['tar'],tarpath,download=True);assert tarpath.stat().st_size==r['bytes'] and sha(tarpath)==r['sha256']
    local.mkdir(parents=True,exist_ok=True)
    with tarfile.open(tarpath) as archive:
        for m in archive.getmembers():
            p=Path(m.name);assert not p.is_absolute() and '..' not in p.parts
        archive.extractall(local)
    seal=json.loads((local/'SEALED_SHA256.json').read_text())
    for rel,row in seal.items():
        path=local/rel;assert path.stat().st_size==row['bytes'] and sha(path)==row['sha256'],rel
    r.update(name=name,local_directory=str(local),local_files_verified=len(seal),time=time.time())
    write(local/'DELIVERY_VERIFIED.json',r)
    # Only now remove verified task-owned remote NPZ duplicates, not evidence
    # from any historical directory. Absolute containment and hashes checked.
    code=f'''import pathlib,hashlib,json,time
root=pathlib.Path({REMOTE!r});base=pathlib.Path({SCRATCH!r}).resolve();run=(base/'runs'/{name!r}).resolve()
assert run.is_relative_to(base/'runs')
seal=json.loads((run/'SEALED_SHA256.json').read_text());removed=[]
for rel,row in seal.items():
 p=(run/rel).resolve();assert p.is_relative_to(run)
 if p.suffix=='.npz':
  assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
  removed.append(dict(path=str(p),**row));p.unlink()
tar=(root/'deliveries'/{(name+'.tar')!r}).resolve();assert tar.is_relative_to(root/'deliveries')
assert hashlib.sha256(tar.read_bytes()).hexdigest()=={r['sha256']!r};tar.unlink()
receipt=dict(name={name!r},local_delivery_tar_sha256={r['sha256']!r},files_verified_before_delete={len(seal)!r},removed_task_npz_duplicates=removed,time=time.time())
(run/'REMOTE_DUPLICATE_CLEANUP.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
'''
    cleaned=json.loads(remote(code,timeout=600));write(local/'REMOTE_DUPLICATE_CLEANUP.json',cleaned)
    print('DELIVERED',name,r['bytes'],r['local_files_verified'],flush=True);return r


def cleanup_input(seq):
    completed=[]
    for arm in ['R2_M3D_PixelFinal','R2_DA3_PixelFinal','R2_DA3_ScaleTether']:
        dirs=[]
        for folder in (HERE/'received').glob(seq+'__'+arm+'__*'):
            if (folder/'DELIVERY_VERIFIED.json').is_file():
                a=json.loads((folder/'attempt.json').read_text())
                if a['status']=='COMPLETE':dirs.append(folder)
        assert len(dirs)==1,(seq,arm,dirs);completed.append(dirs[0].name)
    code=f'''import pathlib,json,hashlib,time
scratch=pathlib.Path({SCRATCH!r}).resolve();folder=(scratch/'inputs'/{seq!r}).resolve();assert folder.is_relative_to(scratch/'inputs')
meta=next(s for s in json.loads((scratch/'runtime/INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']=={seq!r})
removed=0
if folder.exists():
 for r in meta['images']:
  p=(folder/r['file']).resolve();assert p.is_relative_to(folder)
  assert p.stat().st_size==r['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==r['png_sha256']
  removed+=p.stat().st_size;p.unlink()
 (folder/'rgb').rmdir();folder.rmdir()
print(json.dumps(dict(sequence={seq!r},verified_delivered_runs={completed!r},removed_task_input_duplicate_bytes=removed,time=time.time())))
'''
    r=json.loads(remote(code,timeout=300));write(HERE/'transfer_receipts'/f'input_cleanup_{seq}.json',r);print('INPUT_CLEANED',seq,r['removed_task_input_duplicate_bytes'],flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['status','start','upload','deliver']);p.add_argument('--sequence');p.add_argument('--arm');p.add_argument('--attempt',default='a01');p.add_argument('--name');a=p.parse_args()
    if a.action=='status':
        s=status(a.name);write(HERE/'LIVE_STATUS.json',s);print(json.dumps(s,indent=2))
    elif a.action=='start':start(a.sequence,a.arm,a.attempt)
    elif a.action=='upload':upload_input(a.sequence)
    else:deliver(a.name)


if __name__=='__main__':main()
