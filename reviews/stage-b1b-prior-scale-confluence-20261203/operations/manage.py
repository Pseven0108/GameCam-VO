"""Serialized remote runs and verified, bounded, task-owned scratch cleanup."""
import json
import shutil
import tarfile
import time
from pathlib import Path
from control import HERE,REMOTE,PYTHON,remote,transfer,write
from protocol import *
from io_utils import sha

def status(name):
    code=f'''import pathlib,json,subprocess,os,shutil
data=pathlib.Path({DATA!r});scratch=pathlib.Path({SCRATCH!r});run=scratch/'runs'/{name!r}
active=json.loads((data/'ACTIVE_JOB.json').read_text()) if (data/'ACTIVE_JOB.json').exists() else None
a=json.loads((run/'attempt.json').read_text()) if (run/'attempt.json').exists() else None
alive=False
if active and active['name']=={name!r}:
 try:os.kill(active['pid'],0);alive=True
 except ProcessLookupError:pass
log=(run/'stdout.log').read_text(errors='replace')[-1600:] if (run/'stdout.log').exists() else ''
print(json.dumps(dict(active=active,attempt=a,alive=alive,run_exists=run.exists(),sealed=(run/'SEALED_SHA256.json').exists(),tail=log,
 root_free=shutil.disk_usage(scratch).free,data_free=shutil.disk_usage(data).free,
 gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free,utilization.gpu','--format=csv,noheader'],text=True))))
'''
    return json.loads(remote(code))

def start(seq,arm,seed,attempt='a01'):
    assert (HERE/'GPU_CONTRACT_PROBES_PASS.json').is_file()
    assert (HERE/'PRE_MATRIX_SEAL.json').is_file()
    name=run_name(seq,arm,seed,attempt)
    assert (HERE/'PRE_GPU_CODE_SEAL.json').exists()
    code=f'''import pathlib,subprocess,json,time,os
data=pathlib.Path({DATA!r});scratch=pathlib.Path({SCRATCH!r});runtime=scratch/'runtime'
active=json.loads((data/'ACTIVE_JOB.json').read_text()) if (data/'ACTIVE_JOB.json').exists() else None
if active:
 try:
  os.kill(active['pid'],0)
 except ProcessLookupError:pass
 else:
  # A completed controller may briefly remain a zombie. Never launch while
  # a real prediction/controller process is still active.
  stat=pathlib.Path('/proc')/str(active['pid'])/'stat'
  assert stat.read_text().split()[2]=='Z',active
log=data/'controllers'/{(name+'.log')!r};log.parent.mkdir(exist_ok=True)
with log.open('x') as f:
 p=subprocess.Popen([{PYTHON!r},str(runtime/'run_one_remote.py'),'--sequence',{seq!r},'--arm',{arm!r},'--seed',{str(seed)!r},'--attempt',{attempt!r}],stdout=f,stderr=subprocess.STDOUT,cwd=runtime,start_new_session=True)
r=dict(name={name!r},pid=p.pid,sequence={seq!r},arm={arm!r},seed={seed},attempt={attempt!r},log=str(log),started=time.time())
(data/'ACTIVE_JOB.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
'''
    result=json.loads(remote(code));write(HERE/'start_receipts'/f'{name}.json',result)
    print('STARTED',name,'pid',result['pid'],flush=True);return name

def upload_input(seq):
    code=f'''import pathlib,json,tarfile,hashlib,shutil
ROOT_FLOOR={ROOT_MIN_FREE!r}
scratch=pathlib.Path({SCRATCH!r}).resolve();data=pathlib.Path({DATA!r})
meta=next(s for s in json.loads((scratch/'runtime/INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']=={seq!r})
folder=(scratch/'inputs'/{seq!r}).resolve();assert folder.is_relative_to(scratch/'inputs')
if not folder.exists():
 assert shutil.disk_usage(scratch).free>sum(r['bytes'] for r in meta['images'])+ROOT_FLOOR,'Root input admission'
 package=pathlib.Path({INPUT_DATA!r})/'input_packages'/('inputs_'+{seq!r}+'.tar')
 expected={{'inputs/'+{seq!r}+'/'+r['file'] for r in meta['images']}}
 with tarfile.open(package) as archive:
  members=archive.getmembers();assert len(members)==len(expected)
  assert all(m.isfile() and m.name in expected for m in members)
  for m in members:
   target=(scratch/m.name).resolve();assert target.is_relative_to(folder)
  archive.extractall(scratch)
for row in meta['images']:
 p=(folder/row['file']).resolve();assert p.is_relative_to(folder)
 assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['png_sha256']
print(json.dumps(dict(sequence={seq!r},verified_frames=meta['frames'],root_free=shutil.disk_usage(scratch).free)))
'''
    result=json.loads(remote(code,timeout=300));write(HERE/'transfer_receipts'/f'input_{seq}.json',result)
    print('INPUT_VERIFIED',seq,result['verified_frames'],flush=True)

def deliver(name):
    local=HERE/'received'/name
    if (local/'DELIVERY_VERIFIED.json').exists():
        r=json.loads((local/'DELIVERY_VERIFIED.json').read_text())
    else:
        code=f'''import pathlib,hashlib,tarfile,json
data=pathlib.Path({DATA!r});run=pathlib.Path({SCRATCH!r})/'runs'/{name!r}
a=json.loads((run/'attempt.json').read_text());assert a['status']=='COMPLETE'
seal=json.loads((run/'SEALED_SHA256.json').read_text())
for rel,row in seal.items():
 p=(run/rel).resolve();assert p.is_relative_to(run.resolve())
 assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
folder=data/'deliveries';folder.mkdir(exist_ok=True);target=folder/{(name+'.tar')!r}
if not target.exists():
 with tarfile.open(target,'w') as archive:
  for p in sorted(run.rglob('*')):
   if p.is_file():archive.add(p,arcname=p.relative_to(run).as_posix(),recursive=False)
print(json.dumps(dict(tar=str(target),bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),files=len(seal))))
'''
        r=json.loads(remote(code,timeout=600))
        assert shutil.disk_usage(HERE).free>r['bytes']*2+2*1024**3,'Local delivery safety floor'
        tarpath=HERE/'deliveries'/f'{name}.tar';tarpath.parent.mkdir(exist_ok=True)
        transfer(r['tar'],tarpath,download=True)
        assert tarpath.stat().st_size==r['bytes'] and sha(tarpath)==r['sha256']
        local.mkdir(parents=True,exist_ok=True)
        with tarfile.open(tarpath) as archive:
            for m in archive.getmembers():
                target=(local/m.name).resolve();assert m.isfile() and target.is_relative_to(local.resolve())
            archive.extractall(local)
        seal=json.loads((local/'SEALED_SHA256.json').read_text())
        for rel,row in seal.items():
            p=(local/rel).resolve();assert p.is_relative_to(local.resolve())
            assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        r.update(name=name,local_directory=str(local),local_files_verified=len(seal),time=time.time())
        write(local/'DELIVERY_VERIFIED.json',r)
    # Resume also finishes cleanup after a crash between verification and
    # deletion. Remote historical paths and other runs are never touched.
    if not (local/'REMOTE_SCRATCH_CLEANUP.json').exists():
        locked=json.loads((local/'SEALED_SHA256.json').read_text())
        code=f'''import pathlib,hashlib,json,shutil,time
base=pathlib.Path({SCRATCH!r}).resolve();data=pathlib.Path({DATA!r}).resolve()
assert json.loads((base/'OWNER.json').read_text())['task']=='STAGE_B1B_PRIOR_SCALE_CONFLUENCE_20261203'
run=(base/'runs'/{name!r}).resolve();assert run.parent==base/'runs'
if run.exists():
 locked=json.loads((run/'SEALED_SHA256.json').read_text());assert locked=={locked!r}
 for rel,row in locked.items():
  p=(run/rel).resolve();assert p.is_relative_to(run)
  assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
 shutil.rmtree(run)
tar=(data/'deliveries'/{(name+'.tar')!r}).resolve();assert tar.parent==data/'deliveries'
if tar.exists():
 assert hashlib.sha256(tar.read_bytes()).hexdigest()=={r['sha256']!r};tar.unlink()
print(json.dumps(dict(name={name!r},entire_owned_remote_run_removed=True,local_delivery_sha256={r['sha256']!r},files_verified={len(locked)},time=time.time())))
'''
        cleaned=json.loads(remote(code,timeout=600));write(local/'REMOTE_SCRATCH_CLEANUP.json',cleaned)
    tarpath=(HERE/'deliveries'/f'{name}.tar').resolve()
    assert tarpath.parent==(HERE/'deliveries').resolve()
    if tarpath.exists():
        assert sha(tarpath)==r['sha256'];tarpath.unlink()
    print('DELIVERED_AND_CLEANED',name,r['bytes'],flush=True);return r

def cleanup_input(seq):
    code=f'''import pathlib,json,hashlib,shutil,time
scratch=pathlib.Path({SCRATCH!r}).resolve();folder=(scratch/'inputs'/{seq!r}).resolve()
assert folder.parent==scratch/'inputs'
assert json.loads((scratch/'OWNER.json').read_text())['task']=='STAGE_B1B_PRIOR_SCALE_CONFLUENCE_20261203'
meta=next(s for s in json.loads((scratch/'runtime/INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']=={seq!r})
removed=0
if folder.exists():
 for r in meta['images']:
  p=(folder/r['file']).resolve();assert p.is_relative_to(folder)
  assert p.stat().st_size==r['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==r['png_sha256']
  removed+=p.stat().st_size
 shutil.rmtree(folder)
print(json.dumps(dict(sequence={seq!r},removed_task_input_bytes=removed,time=time.time())))
'''
    result=json.loads(remote(code,timeout=300));write(HERE/'transfer_receipts'/f'input_cleanup_{seq}_{time.time_ns()}.json',result)
