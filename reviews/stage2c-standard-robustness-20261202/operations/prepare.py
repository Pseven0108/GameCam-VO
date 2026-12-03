"""All-input admission, local/remote CPU checks, and code seal before any GPU."""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from control import HERE,REMOTE,PYTHON,remote,transfer,write
from protocol import *
from prepare_inputs import sha

RUNTIME=['launch.py','run_one_remote.py','observer.py','ba_adapter.py','final_telemetry.py',
    'prior_adapter.py','frozen_launcher.py','gt_guard.py','check_ba_cpu.py','check_stage2c_cpu.py',
    'parent_final_audit.py','protocol.py','validate_run.py','control.py','INPUTS_FROZEN.json',
    'NEW_SEQUENCE_METADATA.json','CANARY_METADATA.json','FROZEN_V4_CORE.json',
    'K_CORRECTION_PRE_GPU.json','GEOMETRY_SUPPORT.json','PREREGISTRATION.json','POWER_POLICY_OVERRIDE.json']

def main():
    assert shutil.disk_usage(HERE).free>=LOCAL_MIN_FREE,'Local 40 GiB gate'
    assert not (HERE/'PRE_GPU_CODE_SEAL.json').exists()
    for p in HERE.glob('*.py'):compile(p.read_text(encoding='utf-8'),str(p),'exec')
    assert (HERE/'INPUTS_FROZEN.json').exists()
    frozen=json.loads((HERE/'FROZEN_V4_CORE.json').read_text())['files']
    assert all(sha(HERE/n)==h for n,h in frozen.items())
    packages=json.loads((HERE/'INPUT_PACKAGES.json').read_text())['packages'];assert len(packages)==16
    total=sum(x['bytes'] for x in packages)
    code=f'''import pathlib,json,shutil,subprocess,time,hashlib
scratch=pathlib.Path({SCRATCH!r});data=pathlib.Path({DATA!r})
assert not pathlib.Path('/run/systemd/shutdown/scheduled').exists()
assert shutil.disk_usage('/root').free>int(2.7*1024**3)
packages={packages!r}
missing=sum(row['bytes'] for row in packages if not (data/'input_packages'/('inputs_'+row['sequence']+'.tar')).exists())
assert shutil.disk_usage('/root/rivermind-data').free>missing+{DATA_MIN_FREE}
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip();assert not compute
owner=dict(task='STAGE2C_STANDARD_ROBUSTNESS_20261202',policy='KEEP_REMOTE_ONLINE')
for p in [scratch,data]:
 if p.exists():assert json.loads((p/'OWNER.json').read_text())==owner
 else:p.mkdir();(p/'OWNER.json').write_text(json.dumps(owner))
for p in [scratch/'runtime',scratch/'inputs',scratch/'tmp',scratch/'runs',scratch/'upload',data/'input_packages',data/'deliveries']:p.mkdir(exist_ok=True)
print(json.dumps(dict(status='PASS',root_free=shutil.disk_usage(scratch).free,data_free=shutil.disk_usage(data).free,input_package_bytes={total},time=time.time())))
'''
    write(HERE/'REMOTE_PREPARATION_ADMISSION.json',json.loads(remote(code)))
    files={n:dict(bytes=(HERE/n).stat().st_size,sha256=sha(HERE/n)) for n in RUNTIME}
    path=HERE/'runtime_package.tar'
    with tarfile.open(path,'w') as archive:
        for n in RUNTIME:archive.add(HERE/n,arcname=n,recursive=False)
    transfer(path,SCRATCH+'/upload/runtime_package.tar')
    code=f'''import pathlib,json,hashlib,tarfile
scratch=pathlib.Path({SCRATCH!r});p=scratch/'upload/runtime_package.tar'
assert hashlib.sha256(p.read_bytes()).hexdigest()=={sha(path)!r}
with tarfile.open(p) as archive:
 assert all(m.isfile() and m.name in {RUNTIME!r} for m in archive.getmembers())
 archive.extractall(scratch/'runtime')
for n,r in {files!r}.items():
 q=scratch/'runtime'/n;assert q.stat().st_size==r['bytes'] and hashlib.sha256(q.read_bytes()).hexdigest()==r['sha256']
p.unlink();print(json.dumps(dict(status='PASS',files={len(files)})))
'''
    remote(code)
    for row in packages:
        p=Path(row['path'])
        target=DATA+'/input_packages/'+p.name
        if p.exists():assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256']
        else:assert row.get('remote_path')==target and row.get('remote_verified_sha256')==row['sha256']
        existing=json.loads(remote(f"import pathlib,json;print(json.dumps(pathlib.Path({target!r}).exists()))"))
        if not existing:
            assert p.is_file(),'Missing both verified local and remote input package'
            transfer(p,target)
        code=f'''import pathlib,json,hashlib,tarfile
p=pathlib.Path({target!r});assert p.stat().st_size=={row['bytes']} and hashlib.sha256(p.read_bytes()).hexdigest()=={row['sha256']!r}
meta=next(s for s in json.loads(pathlib.Path({(SCRATCH+'/runtime/INPUTS_FROZEN.json')!r}).read_text())['sequences'] if s['sequence']=={row['sequence']!r})
expected={{'inputs/'+meta['sequence']+'/'+r['file']:r for r in meta['images']}}
with tarfile.open(p) as archive:
 members=archive.getmembers();assert len(members)==len(expected)
 for m in members:
  assert m.isfile() and m.name in expected
  r=expected[m.name];assert m.size==r['bytes']
  assert hashlib.sha256(archive.extractfile(m).read()).hexdigest()==r['png_sha256']
print(json.dumps(dict(sequence=meta['sequence'],frames=meta['frames'],sha256={row['sha256']!r},GT_pose_read=False)))
'''
        receipt=json.loads(remote(code,timeout=300));write(HERE/'transfer_receipts'/f'package_{row["sequence"]}.json',receipt)
        print('REMOTE_PACKAGE_FROZEN',row['sequence'],row['bytes'],flush=True)
    # The required final CPU runs occur only after all sixteen packages have
    # been frozen remotely; preliminary local checks did not admit GPU work.
    env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
    subprocess.run([sys.executable,str(HERE/'check_ba_cpu.py')],env=env,cwd=HERE,check=True)
    subprocess.run([sys.executable,str(HERE/'check_stage2c_cpu.py')],env=env,cwd=HERE,check=True)
    code=f'''import pathlib,os,subprocess,json
runtime=pathlib.Path({SCRATCH!r})/'runtime';env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
for n in ['check_ba_cpu.py','check_stage2c_cpu.py']:
 p=subprocess.run([{PYTHON!r},str(runtime/n)],env=env,cwd=runtime,capture_output=True,text=True)
 assert p.returncode==0,p.stdout+p.stderr
print(json.dumps(dict(v4=json.loads((runtime/'CPU_BA_CHECKS.json').read_text()),stage2c=json.loads((runtime/'CPU_STAGE2C_CHECKS.json').read_text()))))
'''
    checks=json.loads(remote(code,timeout=180))
    for k,n in [('v4','CPU_BA_CHECKS_REMOTE.json'),('stage2c','CPU_STAGE2C_CHECKS_REMOTE.json')]:
        assert checks[k]['status']=='PASS' and not checks[k]['CUDA_initialized'];write(HERE/n,checks[k])
    write(HERE/'RUNTIME_DEPLOYMENT.json',dict(status='RUNTIME_VERIFIED',files=files,GT_pose_read=False))
    names=RUNTIME+['manage.py','run_matrix.py','prepare.py','prepare_inputs.py','preregister.py',
        'HISTORICAL_REFERENCES.json','TASK_SPEC.md','FROZEN_SCORER_SHA256.json','SOURCE_PROVENANCE.json',
        'CPU_BA_CHECKS.json','CPU_BA_CHECKS_REMOTE.json','CPU_STAGE2C_CHECKS.json','CPU_STAGE2C_CHECKS_REMOTE.json',
        'DATA_ADMISSION.json','INPUT_PACKAGES.json','SOURCE_ADMISSION_AUDIT.json','RUNTIME_DEPLOYMENT.json',
        'NATIVE_INPUT_PIPELINE_AUDIT.json','check_native_rgb_cpu.py','NATIVE_RGB_PREPROCESSING_CHECKS.json',
        'HISTORICAL_REFERENCE_REVALIDATION.json','ADDITIONAL_FROZEN_SCORER_HASHES.json']
    write(HERE/'PRE_GPU_CODE_SEAL.json',dict(status='LOCAL_REMOTE_CPU_PASS_ALL_INPUTS_FROZEN',
        files={n:dict(bytes=(HERE/n).stat().st_size,sha256=sha(HERE/n)) for n in dict.fromkeys(names)},
        GT_pose_read=False,scorer_source_read=False,GPU_started=False,time=time.time()))
    print('STAGE2C_READY_GPU_LOCAL_REMOTE_CPU_PASS',checks['v4']['count'],checks['stage2c']['count'],flush=True)

if __name__=='__main__':main()
