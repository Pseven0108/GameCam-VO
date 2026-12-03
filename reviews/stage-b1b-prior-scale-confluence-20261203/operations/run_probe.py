"""Run one isolated first-Local-BA contract probe, then admit the full matrix."""
import json,tarfile,time
from pathlib import Path
from control import HERE,remote,transfer,write,PYTHON
from protocol import *
from io_utils import sha
from manage import upload_input,cleanup_input

def main():
 assert (HERE/'PRE_GPU_CODE_SEAL.json').exists()
 assert not (HERE/'GPU_CONTRACT_PROBES_PASS.json').exists()
 for n,r in json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text())['files'].items():assert sha(HERE/n)==r['sha256']
 upload_input('train_004_01658-01721')
 code=f'''import pathlib,json,os,subprocess,sys,tarfile,hashlib,time
scratch=pathlib.Path({SCRATCH!r});runtime=scratch/'runtime';sys.path.insert(0,str(runtime))
from protocol import configure
from io_utils import sha
from validate_run import validate
run=scratch/'probes'/'contract001';run.mkdir(exist_ok=False);(run/'telemetry').mkdir();(run/'outputs').mkdir()
meta=next(s for s in json.loads((runtime/'INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']=='train_004_01658-01721')
import yaml
cfg=configure(meta,43,run,pathlib.Path('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/data'))
config=run/'config.yaml';config.write_text(yaml.safe_dump(cfg,sort_keys=False))
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='0',TORCH_HOME=str(hist/'torch_cache'),GAMECAM_METRIC3D_REPO=str(hist/'baselines/droid_w/prior_sources/Metric3D'),GAMECAM_FIT3D_REPO=str(hist/'baselines/droid_w/prior_sources/FiT3D'),GAMECAM_SINGLE_PROCESS_TRACKING='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONHASHSEED='43',PYTHONUNBUFFERED='1',OMP_NUM_THREADS='4',MPLBACKEND='Agg',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(scratch/'tmp'),B1B_CONTRACT_PROBE='1')
env['PYTHONPATH']='/root/STAGE2A_BA_PRIOR_CANARY_20261202_scratch/assets/deps'+':'+str(runtime)
command=[{PYTHON!r},str(runtime/'launch.py'),'--sequence','train_004_01658-01721','--arm',{CONFLUENCE!r},'--config',str(config),'--telemetry',str(run/'telemetry')]
with (run/'stdout.log').open('w') as f:p=subprocess.run(command,env=env,cwd=runtime,stdout=f,stderr=subprocess.STDOUT,timeout=600)
assert p.returncode==0,(p.returncode,(run/'stdout.log').read_text()[-5000:])
ba=json.loads((run/'telemetry/BA_PARITY_CONTRACT.json').read_text());assert ba['status']=='PASS'
budget=json.loads((run/'telemetry/BA_BUDGET_CONTRACT.json').read_text());assert budget['status']=='PASS'
validation=validate(run,dict(meta,arm={CONFLUENCE!r},seed=43))
assert validation['BA_calls']==19
depth=[json.loads(x) for x in (run/'telemetry/METRIC3D_FLIP_CONTRACT.jsonl').read_text().splitlines()]
assert depth and all(x['status']=='PASS' and x['all_rng_restored'] and x['mono_disps_low_max_abs']<=1e-5 for x in depth)
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip();assert not compute
files={{str(p.relative_to(run)):dict(bytes=p.stat().st_size,sha256=sha(p)) for p in run.rglob('*') if p.is_file()}}
target=pathlib.Path({DATA!r})/'deliveries/contract001.tar'
with tarfile.open(target,'w') as archive:
 for p in sorted(run.rglob('*')):
  if p.is_file():archive.add(p,arcname=p.relative_to(run).as_posix(),recursive=False)
print(json.dumps(dict(status='PASS',tar=str(target),sha256=sha(target),bytes=target.stat().st_size,files=files,BA=ba,budget=budget,validation=validation,depth=depth,GT_read=False,time=time.time())))
'''
 result=json.loads(remote(code,timeout=720))
 dest=HERE/'probe_receipts/contract001.tar';dest.parent.mkdir(exist_ok=True)
 transfer(result['tar'],dest,download=True);assert sha(dest)==result['sha256']
 folder=HERE/'probe_receipts/contract001';folder.mkdir(exist_ok=False)
 with tarfile.open(dest) as archive:
  assert all(m.isfile() and (folder/m.name).resolve().is_relative_to(folder.resolve()) for m in archive.getmembers())
  archive.extractall(folder)
 for n,r in result['files'].items():assert sha(folder/n)==r['sha256'] and (folder/n).stat().st_size==r['bytes']
 write(HERE/'GPU_CONTRACT_PROBES_PASS.json',result)
 cleanup_input('train_004_01658-01721')
 print('ACTUAL_LOCAL_BA_AND_M3D_FLIP_CONTRACT_PASS',flush=True)

if __name__=='__main__':main()
