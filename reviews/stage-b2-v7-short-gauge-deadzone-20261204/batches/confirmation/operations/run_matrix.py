"""Run the admitted matrix serially, verify returns and seal before scoring."""
import json
import shutil
import subprocess
import time
from pathlib import Path

from control import HERE, remote, write
from io_utils import sha
from manage import start, status, deliver, upload_input, cleanup_input
from workflow_protocol import *


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def completed():
    output={}
    for folder in sorted((HERE/'received').glob('*')):
        if not (folder/'DELIVERY_VERIFIED.json').is_file():
            continue
        if not (folder/'REMOTE_SCRATCH_CLEANUP.json').is_file():
            deliver(folder.name)
        a=read(folder/'attempt.json')
        assert a['status']=='COMPLETE' and a['arm']==CANDIDATE and a['runtime_arm']==RUNTIME_ARM
        key=(a['sequence'],a['arm'],a['seed'])
        assert key not in output
        output[key]=folder
    return output


def wait_and_deliver(name,done):
    previous=None;failures=0;missing_since=time.time()
    while True:
        try:state=status(name);failures=0
        except Exception as e:
            failures+=1
            write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=NEW_COUNT,active=name,SSH_error=str(e),retries=failures,time=time.time()))
            if failures>=12:raise
            time.sleep(min(30,2**failures));continue
        a=state.get('attempt') or {};value=a.get('status')
        write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=NEW_COUNT,active=name,remote=state,time=time.time()))
        if value!=previous:print('STATE',name,value,'completed',len(done),'/'+str(NEW_COUNT),flush=True);previous=value
        if value=='COMPLETE' and state.get('sealed'):
            deliver(name);done[(a['sequence'],a['arm'],a['seed'])]=HERE/'received'/name
            print('PROGRESS',len(done),'/'+str(NEW_COUNT),name,'seconds',round(a['elapsed_seconds'],1),'peakMiB',a['peak_gpu_used_mib'],flush=True)
            return a
        if not a and time.time()-missing_since<180:
            time.sleep(8);continue
        if value in ('FAILED','PREFLIGHT_FAILED','ARTIFACT_VALIDATION_FAILED') or not state.get('alive'):
            write(HERE/'MATRIX_STOPPED.json',dict(active=name,reason='Preserve noncomplete attempt; no scientific retuning',remote=state,time=time.time()))
            raise RuntimeError('Stopped matrix on failed attempt '+name)
        time.sleep(8)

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


def verify_record(path, record):
    assert path.is_file() and path.stat().st_size==record['bytes'] and sha(path)==record['sha256'],path


def rollup(done):
    assert set(done)==set(matrix_order()) and len(done)==NEW_COUNT
    source_final_audit()
    files=[]
    runs=[]
    def add_run(sequence,arm,seed,folder,entries,reused,**provenance):
        for name,row in entries.items():
            path=(folder/name).resolve()
            assert path.is_relative_to(folder.resolve())
            verify_record(path,row)
            files.append(dict(path=str(path),**row))
        runs.append(dict(sequence=sequence,arm=arm,seed=seed,directory=str(folder),
                         files=len(entries),reused=reused,**provenance))
    for (seq,arm,seed),folder in sorted(done.items()):
        locked=read(folder/'SEALED_SHA256.json')
        for name,row in locked.items():
            verify_record(folder/name,row)
        entries={p.relative_to(folder).as_posix():dict(bytes=p.stat().st_size,sha256=sha(p))
                 for p in sorted(folder.rglob('*')) if p.is_file()}
        add_run(seq,arm,seed,folder,entries,False)
    references=read(HERE/'HISTORICAL_REFERENCES.json')
    for row in references['candidate_reuse']+references['runs']:
        provenance={k:row[k] for k in ('bit_identical_v4','source_arm','v4_reuse_receipt') if k in row}
        add_run(row['sequence'],row['arm'],row['seed'],Path(row['directory']),row['files'],True,**provenance)
    assert len(runs)==TOTAL_COUNT
    assert {(r['sequence'],r['arm'],r['seed']) for r in runs}=={
        (s,a,z) for s,z in CASES for a in METHODS}

    probe=read(HERE/'GPU_CONTRACT_PROBES_PASS.json')
    assert probe['status']=='PASS' and len(probe['probes'])==1
    for record in probe['probes']:
        for rel,row in record['files'].items():
            p=HERE/'probe_receipts'/record['probe_id']/rel
            verify_record(p,row)
            files.append(dict(path=str(p.resolve()),**row))
    for n,checksum in read(HERE/'PRE_MATRIX_SEAL.json')['files'].items():
        p=HERE/n
        assert sha(p)==checksum,n
    for p in sorted(HERE.glob('*')):
        if p.is_file() and p.suffix in ('.py','.json','.md') and p.name not in ('PRE_GT_SEAL.json','MATRIX_COMPLETE.json'):
            files.append(dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=sha(p)))
    write(HERE/'PRE_GT_SEAL.json',dict(status='ALL_OUTPUTS_SEALED_PRE_GT',phase=PHASE,
        total=TOTAL_COUNT,new_runs=NEW_COUNT,candidate_runs=CANDIDATE_COUNT,historical_runs=HISTORY_COUNT,
        files=files,GT_pose_read=False,scorer_executed=False,time=time.time()))
    write(HERE/'MATRIX_COMPLETE.json',dict(status='DELIVERED_AND_VERIFIED',phase=PHASE,
        runs=runs,seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),time=time.time()))
    print('ALL_OUTPUTS_SEALED_PRE_GT',PHASE,len(files),flush=True)


def main():
    assert shutil.disk_usage(HERE).free>=LOCAL_MIN_FREE
    seal=read(HERE/'PRE_MATRIX_SEAL.json')
    assert seal['status']=='CPU_GPU_CONTRACTS_VERIFIED_PRE_MATRIX'
    for name,digest in seal['files'].items():
        assert sha(HERE/name)==digest,name
    source_final_audit('SOURCE_BEFORE_MATRIX_AUDIT.json',allow_owned_active=True)
    done=completed()
    current_input=None
    for seq,arm,seed in matrix_order():
        if (seq,arm,seed) in done:
            continue
        name=run_name(seq,arm,seed)
        state=status(name)
        if not state.get('attempt') and not state.get('run_exists'):
            if current_input!=seq:
                if current_input:
                    cleanup_input(current_input)
                upload_input(seq)
                current_input=seq
            start(seq,arm,seed)
        else:
            current_input=seq
        wait_and_deliver(name,done)
    if current_input:
        cleanup_input(current_input)
    rollup(completed())


if __name__=='__main__':
    main()
