"""Run only the registered matrix; finish every verified delivery before GT."""
import json
import os
import shutil
import time
from pathlib import Path
from control import HERE,remote,write
from protocol import *
from io_utils import sha
from manage import start,status,upload_input,deliver,cleanup_input

def completed():
    result={}
    refs=json.loads((HERE/'HISTORICAL_REFERENCES.json').read_text())['runs']
    for r in refs:
        key=(r['sequence'],r['arm'],r['seed']);folder=Path(r['directory'])
        for n,row in r['files'].items():
            p=folder/n;assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        result[key]=folder
    for folder in (HERE/'received').glob('*'):
        if not (folder/'DELIVERY_VERIFIED.json').exists():continue
        a=json.loads((folder/'attempt.json').read_text());assert a['status']=='COMPLETE'
        key=(a['sequence'],a['arm'],a['seed']);assert key not in result
        for n,row in json.loads((folder/'SEALED_SHA256.json').read_text()).items():
            p=folder/n;assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        deliver(folder.name) # finishes interrupted post-delivery cleanup
        result[key]=folder
    return result

def wait_and_deliver(name,done):
    previous=None;failures=0;missing_since=time.time()
    while True:
        try:state=status(name);failures=0
        except Exception as e:
            failures+=1
            write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=52,active=name,SSH_error=str(e),retries=failures,time=time.time()))
            if failures>=12:raise
            time.sleep(min(30,2**failures));continue
        a=state.get('attempt') or {};value=a.get('status')
        write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=52,active=name,remote=state,time=time.time()))
        if value!=previous:print('STATE',name,value,'completed',len(done),'/52',flush=True);previous=value
        if value=='COMPLETE' and state.get('sealed'):
            deliver(name);done[(a['sequence'],a['arm'],a['seed'])]=HERE/'received'/name
            print('PROGRESS',len(done),'/52',name,'seconds',round(a['elapsed_seconds'],1),'peakMiB',a['peak_gpu_used_mib'],flush=True)
            return a
        if not a and time.time()-missing_since<180:
            time.sleep(8);continue
        if value in ('FAILED','PREFLIGHT_FAILED','ARTIFACT_VALIDATION_FAILED') or not state.get('alive'):
            write(HERE/'MATRIX_STOPPED.json',dict(active=name,reason='Preserve noncomplete attempt; no scientific retuning',remote=state,time=time.time()))
            raise RuntimeError('Stopped matrix on failed attempt '+name)
        time.sleep(8)

def smoke(a):
    assert a['status']=='COMPLETE' and a['validation']['online_filter_calls']>0
    assert a['sequence'] in ('downtown1','downtown2','sitting_static')
    # Technical memory headroom only. Scientific ratios are logged but cannot
    # select/tune the frozen algorithm before the complete matrix is sealed.
    passed=a['peak_gpu_used_mib']<23000
    record=dict(status='PASS' if passed else 'FAIL',name=a['name'],seed=a['seed'],arm=a['arm'],
        tracking_buffer=a['tracking_buffer'],peak_gpu_used_mib=a['peak_gpu_used_mib'],
        elapsed_seconds=a['elapsed_seconds'],GT_pose_read=False,trajectory_content_read=False,
        online_solver_hooks_installed=True,CUDA_dispatch_valid=True)
    write(HERE/'smoke_checks'/f"{a['name']}.json",record)
    assert passed,'Technical smoke memory headroom failed; no protocol retuning'

def source_final_audit(label='SOURCE_FINAL_AUDIT.json',allow_owned_active=False):
    code='''import pathlib,hashlib,json,subprocess,time
root=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
locked=json.loads((root/'RUNTIME_SHA256.json').read_text())
bad=[n for n,h in locked.items() if hashlib.sha256((root/n).read_bytes()).hexdigest()!=h];assert not bad,bad
'''
    expected=json.loads((HERE/'SOURCE_ADMISSION_AUDIT.json').read_text())['extensions']+[[CADP_PATH,CADP_SHA256]]
    deployed=json.loads((HERE/'RUNTIME_DEPLOYMENT.json').read_text())['files']
    code+=f'''
for path,h in {expected!r}:assert hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()==h
runtime=pathlib.Path({SCRATCH!r})/'runtime'
deployed={deployed!r}
for n,row in deployed.items():
 p=runtime/n;assert p.stat().st_size==row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],n
assert not [p.name for p in runtime.glob('*.py') if p.name not in deployed]
assert not pathlib.Path('/run/systemd/shutdown/scheduled').exists()
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip()
if compute:
 assert {allow_owned_active!r},'GPU must be idle after the complete matrix'
 data=pathlib.Path({DATA!r});active=json.loads((data/'ACTIVE_JOB.json').read_text())
 run=(pathlib.Path({SCRATCH!r})/'runs'/active['name']).resolve()
 assert run.parent==(pathlib.Path({SCRATCH!r})/'runs').resolve()
 attempt=json.loads((run/'attempt.json').read_text())
 assert attempt['status']=='RUNNING' and attempt['name']==active['name']
 assert {{int(line.split(',')[0]) for line in compute.splitlines()}}=={{attempt['pid']}}
print(json.dumps(dict(status='PASS',frozen_source_files=len(locked),source_mismatches=bad,extensions={expected!r},compute=compute,policy='KEEP_REMOTE_ONLINE',shutdown_scheduled=False,time=time.time())))
'''
    r=json.loads(remote(code));write(HERE/label,r)

def seal(done):
    expected={(s,a,z) for s in SEQUENCES for a in ARMS for z in SEEDS}
    assert set(done)==expected and len(done)==52
    source_final_audit()
    matrix_seal=json.loads((HERE/'PRE_MATRIX_SEAL.json').read_text())
    assert matrix_seal['status']=='CPU_GPU_CONTRACTS_VERIFIED_PRE_MATRIX'
    assert all(sha(HERE/n)==digest for n,digest in matrix_seal['files'].items())
    code_seal=json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text())
    for n,row in code_seal['files'].items():
        p=HERE/n;assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
    files=[];runs=[]
    for (seq,arm,seed),folder in sorted(done.items()):
        a=json.loads((folder/'attempt.json').read_text());assert a['status']=='COMPLETE'
        locked=json.loads((folder/'SEALED_SHA256.json').read_text())
        for n,row in locked.items():
            p=folder/n;assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        runfiles=[]
        for p in sorted(folder.rglob('*')):
            if p.is_file():
                row=dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=sha(p))
                files.append(row);runfiles.append(row)
        runs.append(dict(sequence=seq,arm=arm,seed=seed,directory=str(folder),reused=folder.parent!=HERE/'received',files=len(runfiles)))
    auxiliary=[]
    references=json.loads((HERE/'HISTORICAL_REFERENCES.json').read_text(encoding='utf-8'))
    for r in references['auxiliary']:
        folder=Path(r['directory'])
        for rel,row in r['files'].items():
            file=folder/rel
            assert file.stat().st_size==row['bytes'] and sha(file)==row['sha256'],file
            files.append(dict(path=str(file.resolve()),**row))
        auxiliary.append(dict(sequence=r['sequence'],arm=r['arm'],seed=43,directory=str(folder),
                              reused=True,files=len(r['files'])))
    assert len(auxiliary)==52
    probe=json.loads((HERE/'GPU_CONTRACT_PROBES_PASS.json').read_text())
    assert probe['status']=='PASS' and len(probe['probes'])==2
    for evidence in probe['probes']:
        for rel,row in evidence['files'].items():
            p=HERE/'probe_receipts'/evidence['probe_id']/rel
            assert p.is_file() and p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],p
            files.append(dict(path=str(p.resolve()),**row))
    for p in sorted(HERE.glob('*')):
        if p.is_file() and p.suffix in ('.py','.json','.md') and p.name not in ('PRE_GT_SEAL.json','MATRIX_COMPLETE.json'):
            files.append(dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=sha(p)))
    write(HERE/'PRE_GT_SEAL.json',dict(status='ALL52_INPUT_OUTPUT_SEALED_PRE_GT',runs=52,new_runs=39,reused_runs=13,auxiliary_runs=52,
        files=files,GT_pose_read=False,predicted_trajectory_content_read=False,
        independent_scorer_read=False,scoring_logic_modified_before_seal=False,time=time.time()))
    write(HERE/'MATRIX_COMPLETE.json',dict(status='ALL52_DELIVERED_AND_VERIFIED',runs=runs,auxiliary=auxiliary,
        seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),time=time.time()))
    print('ALL52_SEALED_PRE_GT',len(files),'files',flush=True)

def main():
    assert shutil.disk_usage(HERE).free>=LOCAL_MIN_FREE,'Local 8 GiB start gate'
    matrix_seal=json.loads((HERE/'PRE_MATRIX_SEAL.json').read_text())
    assert matrix_seal['status']=='CPU_GPU_CONTRACTS_VERIFIED_PRE_MATRIX'
    assert all(sha(HERE/n)==digest for n,digest in matrix_seal['files'].items())
    assert (HERE/'PRE_GPU_CODE_SEAL.json').exists()
    for n,row in json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text())['files'].items():
        p=HERE/n;assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
    source_final_audit('SOURCE_BEFORE_MATRIX_AUDIT.json',allow_owned_active=True)
    done=completed();queue=matrix_order()
    queue += [(r['sequence'],r['arm'],r['seed']) for r in json.loads((HERE/'HISTORICAL_REFERENCES.json').read_text())['reruns_required']]
    current_input=None
    for seq,arm,seed in queue:
        if (seq,arm,seed) in done:continue
        name=run_name(seq,arm,seed);state=status(name)
        if not state.get('attempt') and not state.get('run_exists'):
            if current_input!=seq:
                if current_input:cleanup_input(current_input)
                upload_input(seq);current_input=seq
            start(seq,arm,seed)
        else:current_input=seq;print('RESUMING',name,flush=True)
        a=wait_and_deliver(name,done)
        if seq in ('downtown1','downtown2','sitting_static'):smoke(a)
    if current_input:cleanup_input(current_input)
    seal(completed())
    print('B1C_39_NEW_13_PARENT_52_AUXILIARY_SEALED',flush=True)

if __name__=='__main__':main()
