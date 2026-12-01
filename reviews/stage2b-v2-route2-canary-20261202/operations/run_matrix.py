"""Complete only the approved24 runs, verifying delivery and sealing before GT."""
import hashlib
import json
import time
from pathlib import Path
from control import HERE, write, remote
from manage import start, status, upload_input, deliver, cleanup_input

ARMS=['R2v2_M3D_FinalOnly', 'R2v2_M3D_PostInitMaskFinal', 'R2v2_DA3_PostInitMaskFinal']


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()


def completed():
    result={}
    for folder in (HERE/'received').glob('*'):
        if (folder/'DELIVERY_VERIFIED.json').is_file():
            a=json.loads((folder/'attempt.json').read_text())
            if a['status']=='COMPLETE':
                key=(a['sequence'],a['arm'])
                assert key not in result, 'Preserve duplicate completed attempts'
                result[key]=folder.name
    return result


def wait_and_deliver(name,done):
    previous=None
    consecutive_ssh_errors=0
    missing_attempt_since=None
    while True:
        try:
            state=status(name);consecutive_ssh_errors=0
        except Exception as exc:
            consecutive_ssh_errors+=1
            write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=24,active=name,
                status_query_error=str(exc),consecutive_ssh_errors=consecutive_ssh_errors,updated=time.time()))
            print('SSH_RETRY',name,consecutive_ssh_errors,str(exc)[:300],flush=True)
            if consecutive_ssh_errors>=12:
                write(HERE/'MATRIX_STOPPED.json',dict(reason='SSH status unavailable; preserve remote attempt',active=name,
                    consecutive_ssh_errors=consecutive_ssh_errors,time=time.time()))
                raise
            time.sleep(min(30,2**consecutive_ssh_errors));continue
        a=state.get('attempt') or {};value=a.get('status')
        write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=24,active=name,remote=state,updated=time.time()))
        if value!=previous:
            print('STATE',name,value,'completed',len(done),'/24',flush=True);previous=value
        if value=='COMPLETE':
            deliver(name);done[(a['sequence'],a['arm'])]=name
            print('PROGRESS',len(done),'/24',name,'seconds',round(a['elapsed_seconds'],2),'peakMiB',a['peak_gpu_used_mib'],flush=True)
            return a
        if not a:
            if missing_attempt_since is None:missing_attempt_since=time.time()
            if (state.get('run_exists') or state.get('controller_log_exists')) and time.time()-missing_attempt_since<180:
                time.sleep(8);continue
            write(HERE/'MATRIX_STOPPED.json',dict(reason='No attempt record; preserve any remote artifacts',active=name,remote=state,time=time.time()))
            raise RuntimeError('No remote attempt record for '+name)
        if value in ('FAILED','PREFLIGHT_FAILED','ARTIFACT_VALIDATION_FAILED') or not state['alive']:
            write(HERE/'MATRIX_STOPPED.json',dict(reason='Attempt failed; preserve evidence',active=name,remote=state,time=time.time()))
            print('FAILED',json.dumps(state),flush=True)
            raise RuntimeError('Stopped matrix on failure '+name)
        time.sleep(8)


def check_smoke(name):
    run=HERE/'received'/name
    a=json.loads((run/'attempt.json').read_text());v=a['validation']
    ratio=v['final_scale_diagnostic']['final_over_pre_median_ratio']
    nontrivial=v['masked_frac_max']>0 and v['masked_frac_min']<1
    filters=[json.loads(line) for line in (run/'telemetry/ROUTE2_FILTER_STATS.jsonl').read_text().splitlines() if line.strip()]
    filters=[x for x in filters if x['event']=='BA_FILTER']
    initialization=[x for x in filters if x['phase'].startswith('INITIALIZATION')]
    phases={phase:dict(calls=len(rows),max_masked_frac=max(x['masked_frac'] for x in rows),max_conflict_frac=max(x['conflict_frac'] for x in rows))
            for phase in sorted({x['phase'] for x in filters})
            for rows in [[x for x in filters if x['phase']==phase]]}
    zero_initialization=bool(initialization) and all(x['conflict_frac']==0 and x['steps_before']==[0]*x['kx_count'] for x in initialization)
    warmup_protected=all(x['warmup_conflict_pixels']==0 for x in filters)
    mask_reasonable=all(phases[phase]['max_masked_frac']<.10 for phase in ('FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA'))
    passed=.90<=ratio<=1.15 and nontrivial and a['peak_gpu_used_mib']<20000 and zero_initialization and warmup_protected and mask_reasonable
    result=dict(status='PASS' if passed else 'FAIL',name=name,final_over_pre_median_ratio=ratio,
        min_masked_fraction=v['masked_frac_min'],max_masked_fraction=v['masked_frac_max'],
        peak_gpu_used_mib=a['peak_gpu_used_mib'],no_numeric_or_CUDA_errors=True,
        GT_pose_read=False,predicted_trajectory_content_read=False,
        phase_masks=phases,zero_initialization=zero_initialization,
        warmup_protected=warmup_protected,mask_reasonable=mask_reasonable)
    write(HERE/'SMOKE_CHECK.json',result)
    print('SMOKE',json.dumps(result),flush=True)
    assert passed, 'Scientific/numerical smoke gate failed; no parameter tuning or expansion'


def seal(done,prereg):
    expected={(s,a) for s in prereg['sequences'] for a in ARMS}
    assert set(done)==expected and len(done)==24
    code='''import pathlib,json,hashlib,subprocess,shutil,time
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
lock=json.loads((hist/'RUNTIME_SHA256.json').read_text());mismatch=[]
for rel,h in lock.items():
 if hashlib.sha256((hist/rel).read_bytes()).hexdigest()!=h:mismatch.append(rel)
assert not mismatch,mismatch
print(json.dumps(dict(checked=len(lock),mismatches=mismatch,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free','--format=csv,noheader'],text=True),compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip(),root_free=shutil.disk_usage('/root').free,data_free=shutil.disk_usage(hist).free,time=time.time())))
'''
    audit=json.loads(remote(code));assert not audit['compute']
    write(HERE/'SOURCE_FINAL_AUDIT.json',audit)
    files=[]
    for (seq,arm),name in sorted(done.items()):
        run=HERE/'received'/name
        a=json.loads((run/'attempt.json').read_text());assert a['status']=='COMPLETE'
        locked=json.loads((run/'SEALED_SHA256.json').read_text())
        for rel,row in locked.items():
            path=run/rel
            assert path.stat().st_size==row['bytes'] and sha(path)==row['sha256'],path
        for path in sorted(run.rglob('*')):
            if path.is_file():files.append(dict(path=path.relative_to(HERE).as_posix(),bytes=path.stat().st_size,sha256=sha(path)))
    for name in ['INPUTS_FROZEN.json','PREREGISTRATION.json','RUNTIME_DEPLOYMENT.json','CPU_BA_CHECKS.json','CPU_BA_CHECKS_REMOTE.json','SMOKE_CHECK.json','SOURCE_FINAL_AUDIT.json','FROZEN_SCORER_SHA256.json','SOURCE_PROVENANCE.json','TASK_SPEC.md']:
        p=HERE/name;files.append(dict(path=name,bytes=p.stat().st_size,sha256=sha(p)))
    write(HERE/'PRE_GT_SEAL.json',dict(status='ALL24_INPUT_OUTPUT_SEALED_PRE_GT',
        runs=24,files=files,time=time.time(),GT_pose_read=False,
        predicted_trajectory_content_read=False,independent_scorer_read=False,scoring_logic_modified_before_seal=False,
        prior_source_metadata_sha256=sha(HERE/'INPUTS_FROZEN.json'),
        source_runtime_unchanged=True,Stage2C_started=False))
    write(HERE/'MATRIX_COMPLETE.json',dict(status='ALL_24_DELIVERED_VERIFIED',
        runs=[dict(sequence=s,arm=a,name=n) for (s,a),n in sorted(done.items())],
        time=time.time(),seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),Stage2C_started=False))
    print('ALL24_SEALED_PRE_GT',len(files),flush=True)


def main():
    prereg=json.loads((HERE/'PREREGISTRATION.json').read_text())
    done=completed()
    smoke_name='train_034_00956-01019__R2v2_M3D_PostInitMaskFinal__s43_a01'
    smoke_key=('train_034_00956-01019','R2v2_M3D_PostInitMaskFinal')
    if smoke_key not in done:
        state=status(smoke_name)
        if not state.get('attempt') and not state.get('run_exists') and not state.get('controller_log_exists'):
            upload_input(smoke_key[0])
            start(smoke_key[0],smoke_key[1],'a01')
        wait_and_deliver(smoke_name,done)
    check_smoke(smoke_name)
    for seq in prereg['sequences']:
        if all((seq,arm) in done for arm in ARMS):continue
        for arm in ARMS:
            if (seq,arm) in done:continue
            name=seq+'__'+arm+'__s43_a01'
            state=status(name);attempt=state.get('attempt') or {}
            if attempt:
                if attempt.get('status')=='COMPLETE':
                    deliver(name);done[(seq,arm)]=name
                    print('PROGRESS',len(done),'/24',name,'already complete remotely',flush=True)
                    continue
                if attempt.get('status') in ('FAILED','PREFLIGHT_FAILED','ARTIFACT_VALIDATION_FAILED') or not state.get('alive'):
                    write(HERE/'MATRIX_STOPPED.json',dict(reason='Existing remote attempt is not safely resumable',active=name,remote=state,time=time.time()))
                    raise RuntimeError('Preserving existing non-complete attempt '+name)
                print('RESUME',name,flush=True)
            elif state.get('run_exists') or state.get('controller_log_exists'):
                print('RECOVER',name,'remote artifacts exist; will not launch a duplicate',flush=True)
            else:
                upload_input(seq)
                name=start(seq,arm,'a01')
            wait_and_deliver(name,done)
        if all((seq,arm) in done for arm in ARMS):cleanup_input(seq)
    seal(done,prereg)


if __name__=='__main__':main()
