"""Verify the Consensus arm contract on the RTX 3090 using GT-free frozen inputs."""
import json,tarfile,time
from pathlib import Path
from control import HERE,remote,transfer,write,PYTHON
from workflow_protocol import *
from io_utils import sha
from manage import upload_input,cleanup_input

PROBES=(
    (PLAN['probe']['id'],PROBE_SEQUENCE,CANDIDATE),
)

def probe(probe_id,sequence,arm):
 upload_input(sequence)
 code=f'''import pathlib,json,os,subprocess,sys,tarfile,hashlib,time
scratch=pathlib.Path({SCRATCH!r});runtime=scratch/'runtime';sys.path.insert(0,str(runtime))
from workflow_protocol import configure
from io_utils import sha
from validate_run import validate
run=scratch/'probes'/{probe_id!r};run.mkdir(exist_ok=False);(run/'telemetry').mkdir();(run/'outputs').mkdir()
meta=next(s for s in json.loads((runtime/'INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']=={sequence!r})
import yaml
cfg=configure(meta,43,run,pathlib.Path('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/data'))
assert cfg['setup_seed']==43
config=run/'config.yaml';config.write_text(yaml.safe_dump(cfg,sort_keys=False))
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='0',TORCH_HOME=str(hist/'torch_cache'),GAMECAM_METRIC3D_REPO=str(hist/'baselines/droid_w/prior_sources/Metric3D'),GAMECAM_FIT3D_REPO=str(hist/'baselines/droid_w/prior_sources/FiT3D'),GAMECAM_SINGLE_PROCESS_TRACKING='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONHASHSEED='43',PYTHONUNBUFFERED='1',OMP_NUM_THREADS='4',MPLBACKEND='Agg',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(scratch/'tmp'),B1D_CONTRACT_PROBE='1')
env['PYTHONPATH']='/root/STAGE2A_BA_PRIOR_CANARY_20261202_scratch/assets/deps'+':'+str(runtime)
command=[{PYTHON!r},str(runtime/'launch.py'),'--sequence',{sequence!r},'--arm',{RUNTIME_ARM!r},'--config',str(config),'--telemetry',str(run/'telemetry')]
with (run/'stdout.log').open('w') as f:p=subprocess.run(command,env=env,cwd=runtime,stdout=f,stderr=subprocess.STDOUT,timeout=600)
assert p.returncode==0,(p.returncode,(run/'stdout.log').read_text()[-5000:])
ba=json.loads((run/'telemetry/BA_PARITY_CONTRACT.json').read_text());assert ba['status']=='PASS'
budget=json.loads((run/'telemetry/BA_BUDGET_CONTRACT.json').read_text());assert budget['status']=='PASS'
validation=validate(run,dict(meta,arm={arm!r},seed=43))
assert validation['BA_calls']==19
soft=True
assert validation['CADP_final_calls']==(7 if soft else 0)
assert validation['native_final_calls']==(12 if soft else 19)
soft_parity=None
if soft:
 soft_parity=json.loads((run/'telemetry/soft_pass1_parity/BA_PARITY_CONTRACT.json').read_text())
 assert soft_parity['status']=='PASS' and soft_parity['actual_final_pass1_input'] and soft_parity['Tracker_RNG_restored']
depth=[json.loads(x) for x in (run/'telemetry/METRIC3D_FLIP_CONTRACT.jsonl').read_text().splitlines()]
assert depth and all(x['status']=='PASS' and x['all_rng_restored'] and x['mono_disps_low_max_abs']<=1e-5 for x in depth)
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip();assert not compute
files={{str(p.relative_to(run)):dict(bytes=p.stat().st_size,sha256=sha(p)) for p in run.rglob('*') if p.is_file()}}
target=pathlib.Path({DATA!r})/'deliveries'/({probe_id!r}+'.tar')
with tarfile.open(target,'w') as archive:
 for p in sorted(run.rglob('*')):
  if p.is_file():archive.add(p,arcname=p.relative_to(run).as_posix(),recursive=False)
print(json.dumps(dict(status='PASS',probe_id={probe_id!r},sequence={sequence!r},arm={arm!r},tar=str(target),sha256=sha(target),bytes=target.stat().st_size,files=files,BA=ba,budget=budget,soft_parity=soft_parity,validation=validation,depth=depth,GT_read=False,time=time.time())))
'''
 result=json.loads(remote(code,timeout=720))
 dest=HERE/'probe_receipts'/(probe_id+'.tar');dest.parent.mkdir(exist_ok=True)
 transfer(result['tar'],dest,download=True);assert sha(dest)==result['sha256']
 folder=HERE/'probe_receipts'/probe_id;folder.mkdir(exist_ok=False)
 with tarfile.open(dest) as archive:
  assert all(m.isfile() and (folder/m.name).resolve().is_relative_to(folder.resolve()) for m in archive.getmembers())
  archive.extractall(folder)
 for n,r in result['files'].items():assert sha(folder/n)==r['sha256'] and (folder/n).stat().st_size==r['bytes']
 write(folder/'LOCAL_PROBE_VERIFIED.json',result)
 cleanup=f'''import hashlib,json,pathlib,shutil
scratch=pathlib.Path({SCRATCH!r}).resolve();data=pathlib.Path({DATA!r}).resolve()
for root in (scratch,data):
 assert json.loads((root/'OWNER.json').read_text())==dict(task={TASK!r},policy='KEEP_REMOTE_ONLINE')
folder=(scratch/'probes'/{probe_id!r}).resolve();assert folder.parent==scratch/'probes'
archive=(data/'deliveries'/({probe_id!r}+'.tar')).resolve();assert archive.parent==data/'deliveries'
files={result['files']!r}
for name,row in files.items():
 f=(folder/name).resolve();assert f.is_relative_to(folder)
 assert f.stat().st_size==row['bytes'] and hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256']
assert hashlib.sha256(archive.read_bytes()).hexdigest()=={result['sha256']!r}
shutil.rmtree(folder);archive.unlink()
print(json.dumps(dict(status='PASS',probe_id={probe_id!r},verified_files=len(files))))
'''
 result['remote_cleanup']=json.loads(remote(cleanup))
 cleanup_input(sequence)
 print('GPU_PROBE_PASS',probe_id,sequence,arm,[r['gamma_depth_effective'] for r in result['budget']['endpoints']],flush=True)
 return result

def main():
 seal=json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text())
 assert not (HERE/'GPU_CONTRACT_PROBES_PASS.json').exists()
 for n,r in seal['files'].items():
  assert sha(HERE/n)==r['sha256']
 records=[probe(*spec) for spec in PROBES]
 budget=records[0]['budget']
 assert budget['gamma_depth_base']==.010
 assert [x['branch'] for x in budget['endpoints']]==['conflict','clean_short_a','clean_short_b','clean_long']
 assert [x['gamma_depth_effective'] for x in budget['endpoints']]==[.010,.001*(1.00/.442),.001*(1.25/.442),.015]
 assert budget['gate_device_parity']['max_abs_difference']<=1e-5
 assert budget['tracker_RNG_restored'] and budget['original_arguments_unchanged']
 assert records[0]['validation']['nonwarmup_gate_snapshots']>0
 write(HERE/'GPU_CONTRACT_PROBES_PASS.json',dict(status='PASS',probes=records,GT_read=False,time=time.time()))
 write(HERE/'PROBE_REMOTE_CLEANUP.json',dict(status='PASS',probes=[r['remote_cleanup'] for r in records]))
 print('B1E_FINAL_BA_GPU_PROBE_PASSED',flush=True)

if __name__=='__main__':main()
