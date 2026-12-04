"""Verify deployed assets, run local+remote CPU checks, freeze code for probes."""
import json,os,shutil,subprocess,sys,tarfile,time
from pathlib import Path
from control import HERE,remote,transfer,write,PYTHON
from workflow_protocol import *
from io_utils import sha
RUNTIME=['launch.py','run_one_remote.py','observer.py','final_telemetry.py','prior_adapter.py','ba_adapter.py','check_ba_cpu.py',
 'b1_depth_adapter.py','online_prior.py','probe_contract.py','reliability.py','task011b_controller.py',
 'frozen_launcher.py','gt_guard.py','check_b1_cpu.py','depth_video_native.py','VENDORED_SOURCE_SHA256.json',
 'protocol.py','validate_run.py','control.py','io_utils.py','INPUTS_FROZEN.json',
 'WORKFLOW_EXECUTION.json','B2V5_PROTOCOL.json','workflow_protocol.py','stage2c_protocol.py','ALGORITHM_SNAPSHOT.json',
 'GEOMETRY_SUPPORT.json','PREREGISTRATION.json','POWER_POLICY_OVERRIDE.json']

def main():
 assert shutil.disk_usage(HERE).free>=LOCAL_MIN_FREE
 assert not (HERE/'PRE_GPU_CODE_SEAL.json').exists()
 for n in RUNTIME:
  p=HERE/n;assert p.exists(),p
  if p.suffix=='.py':compile(p.read_bytes(),str(p),'exec')
 package_names=set(SEQUENCES)
 if NEW_GPU_PROBE:package_names.add(PROBE_SEQUENCE)
 packages=[r for r in json.loads((HERE/'INPUT_PACKAGES.json').read_text())['packages'] if r['sequence'] in package_names]
 assert {r['sequence'] for r in packages}==package_names
 expected=json.loads((HERE/'SOURCE_ADMISSION_AUDIT.json').read_text())['extensions']
 code=f'''import pathlib,json,hashlib,subprocess,shutil,socket,time
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
locked=json.loads((hist/'RUNTIME_SHA256.json').read_text())
bad=[n for n,h in locked.items() if hashlib.sha256((hist/n).read_bytes()).hexdigest()!=h];assert not bad,bad
for p,h in {expected!r}:assert hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()==h
assert hashlib.sha256(pathlib.Path({CADP_PATH!r}).read_bytes()).hexdigest()=={CADP_SHA256!r}
assert not pathlib.Path('/run/systemd/shutdown/scheduled').exists()
assert shutil.disk_usage('/root').free>={ROOT_MIN_FREE!r}
assert shutil.disk_usage('/root/rivermind-data').free>={DATA_MIN_FREE!r}
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip();assert not compute
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=uuid,memory.used','--format=csv,noheader'],text=True).strip()
assert gpu=={(PLAN['remote_gpu_uuid']+', 0 MiB')!r},gpu
owner=dict(task={TASK!r},policy='KEEP_REMOTE_ONLINE')
for path in [{SCRATCH!r},{DATA!r}]:
 p=pathlib.Path(path)
 if p.exists():assert json.loads((p/'OWNER.json').read_text())==owner
 else:p.mkdir();(p/'OWNER.json').write_text(json.dumps(owner))
for p in ['runtime','inputs','tmp','runs','upload','probes']:(pathlib.Path({SCRATCH!r})/p).mkdir(exist_ok=True)
(pathlib.Path({DATA!r})/'deliveries').mkdir(exist_ok=True)
print(json.dumps(dict(status='PASS',host=socket.gethostname(),frozen_source_files=len(locked),mismatches=bad,
 extensions={expected!r},candidate_sha256={CADP_SHA256!r},root_free=shutil.disk_usage('/root').free,
 data_free=shutil.disk_usage('/root/rivermind-data').free,compute=compute,shutdown_scheduled=False,
 gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,uuid,memory.total,memory.free','--format=csv,noheader'],text=True),time=time.time())))
'''
 admission=json.loads(remote(code));write(HERE/'SOURCE_ADMISSION_AUDIT.json',admission)
 files={n:dict(bytes=(HERE/n).stat().st_size,sha256=sha(HERE/n)) for n in RUNTIME}
 tarpath=HERE/'runtime_package.tar'
 with tarfile.open(tarpath,'w') as archive:
  for n in RUNTIME:archive.add(HERE/n,arcname=n,recursive=False)
 transfer(tarpath,SCRATCH+'/upload/runtime_package.tar')
 code=f'''import pathlib,json,hashlib,tarfile
scratch=pathlib.Path({SCRATCH!r});p=scratch/'upload/runtime_package.tar'
assert hashlib.sha256(p.read_bytes()).hexdigest()=={sha(tarpath)!r}
with tarfile.open(p) as archive:
 assert all(m.isfile() and m.name in {RUNTIME!r} for m in archive.getmembers())
 archive.extractall(scratch/'runtime')
for n,row in {files!r}.items():
 p2=scratch/'runtime'/n;assert p2.stat().st_size==row['bytes'] and hashlib.sha256(p2.read_bytes()).hexdigest()==row['sha256']
p.unlink();print('RUNTIME_VERIFIED')
'''
 print(remote(code).strip(),flush=True)
 code=f'''import pathlib,json,hashlib,tarfile,time
runtime=pathlib.Path({SCRATCH!r})/'runtime'
metadata=json.loads((runtime/'INPUTS_FROZEN.json').read_text())['sequences'];results=[]
for row in {packages!r}:
 p=pathlib.Path({INPUT_DATA!r})/'input_packages'/('inputs_'+row['sequence']+'.tar')
 assert row.get('remote_path',str(p))==str(p)
 assert p.stat().st_size==row['bytes']
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 assert h.hexdigest()==row['sha256'],str(p)
 meta=next(s for s in metadata if s['sequence']==row['sequence'])
 expected={{'inputs/'+meta['sequence']+'/'+r['file']:r for r in meta['images']}}
 with tarfile.open(p) as archive:
  members=archive.getmembers();assert len(members)==len(expected)
  for m in members:
   assert m.isfile() and m.name in expected
   r=expected[m.name];assert m.size==r['bytes']
   assert hashlib.sha256(archive.extractfile(m).read()).hexdigest()==r['png_sha256']
 results.append(dict(sequence=meta['sequence'],frames=meta['frames'],sha256=row['sha256'],bytes=row['bytes']))
print(json.dumps(dict(status='PASS',packages=results,GT_read=False,time=time.time())))
'''
 write(HERE/'REMOTE_INPUT_PACKAGES_VERIFIED.json',json.loads(remote(code,timeout=600)))
 env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
 for name in ('check_b1_cpu.py','check_ba_cpu.py'):
  subprocess.run([sys.executable,str(HERE/name)],env=env,cwd=HERE,check=True)
 code=f'''import pathlib,subprocess,json,os
runtime=pathlib.Path({SCRATCH!r})/'runtime';env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
checks={{}}
for name,receipt in [('check_b1_cpu.py','CPU_B1_CHECKS.json'),('check_ba_cpu.py','CPU_BA_CHECKS.json')]:
 p=subprocess.run([{PYTHON!r},str(runtime/name)],env=env,cwd=runtime,capture_output=True,text=True)
 assert p.returncode==0,p.stdout+p.stderr
 checks[receipt]=json.loads((runtime/receipt).read_text())
print(json.dumps(checks))
'''
 checks=json.loads(remote(code,timeout=180))
 for name,check in checks.items():
  assert check['status']=='PASS' and not check['CUDA_initialized']
  write(HERE/name.replace('.json','_REMOTE.json'),check)
 write(HERE/'RUNTIME_DEPLOYMENT.json',dict(status='RUNTIME_VERIFIED',files=files,time=time.time()))
 names=RUNTIME+['manage.py','run_matrix.py','prepare_b1.py','preregister.py','run_probe.py','verify_b1_seal.py','HISTORICAL_REFERENCES.json',
  'TASK_SPEC.md','FROZEN_SCORE_REFERENCES.json','FROZEN_SCORER_SHA256.json','CPU_BA_CHECKS.json','CPU_BA_CHECKS_REMOTE.json',
  'ADDITIONAL_FROZEN_SCORER_HASHES.json','CPU_B1_CHECKS.json','CPU_B1_CHECKS_REMOTE.json',
  'INPUT_PACKAGES.json','REMOTE_INPUT_PACKAGES_VERIFIED.json','SOURCE_ADMISSION_AUDIT.json','RUNTIME_DEPLOYMENT.json','PHASE1_REUSE_ADMISSION.json']
 write(HERE/'PRE_GPU_CODE_SEAL.json',dict(status='LOCAL_REMOTE_CPU_PASS_INPUTS_FROZEN',
  files={n:dict(bytes=(HERE/n).stat().st_size,sha256=sha(HERE/n)) for n in dict.fromkeys(names)},
  GT_read=False,GPU_started=False,phase=PHASE,time=time.time()))
 print('B1_READY_GPU_CONTRACT_PROBE',flush=True)

if __name__=='__main__':main()
