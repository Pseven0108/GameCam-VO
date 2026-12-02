"""Recheck completed matrix and frozen sources before allowing the scorer."""
import hashlib
import json
from pathlib import Path
from control import HERE,remote,write


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1016**2),b''):h.update(b)
    return h.hexdigest()


def main():
    complete=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
    assert complete['status']=='ALL_16_DELIVERED_VERIFIED'
    seal=json.loads((HERE/'PRE_GT_SEAL.json').read_text(encoding='utf-8'))
    assert seal['status']=='ALL16_INPUT_OUTPUT_SEALED_PRE_GT' and seal['runs']==16
    assert not seal['GT_pose_read'] and not seal['predicted_trajectory_content_read']
    checked=0
    for row in seal['files']:
        p=HERE/row['path'];assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],row['path']
        checked+=1
    code_seal=json.loads((HERE/'PRE_GPU_CODE_SEAL.json').read_text(encoding='utf-8'))
    for name,row in code_seal['files'].items():
        p=HERE/name;assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],name
    refs=json.loads((HERE/'BASELINE_REFERENCES.json').read_text(encoding='utf-8'))
    reference_files=0
    for run in refs['runs']:
        for rel,row in run['files'].items():
            p=Path(run['directory'])/rel
            assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
            reference_files+=1
    code='''import pathlib,json,hashlib,subprocess,shutil,time
hist=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
lock=json.loads((hist/'RUNTIME_SHA256.json').read_text());mismatch=[]
for rel,h in lock.items():
 if hashlib.sha256((hist/rel).read_bytes()).hexdigest()!=h:mismatch.append(rel)
assert not mismatch,mismatch
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip()
assert not compute
extensions=[('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/source/DROID-W/droid_backends.cpython-310-x86_64-linux-gnu.so','6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e'),('/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/lib/python3.10/site-packages/lietorch_backends.cpython-310-x86_64-linux-gnu.so','dac095876a6661fdb88c1a914aed7ffe600c5f859a6ba2fec8f9bc6b4db289b5')]
for p,h in extensions:assert hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()==h
print(json.dumps(dict(checked=len(lock),mismatches=mismatch,extension_hashes=extensions,gpu=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free','--format=csv,noheader'],text=True),compute=compute,root_free=shutil.disk_usage('/root').free,data_free=shutil.disk_usage(hist).free,time=time.time())))
'''
    # SOURCE_FINAL_AUDIT.json is itself covered by the immutable prediction seal.
    # Keep the second remote recheck in a separate file so verification cannot
    # invalidate the evidence it has just verified.
    audit=json.loads(remote(code));write(HERE/'SOURCE_POST_SEAL_AUDIT.json',audit)
    write(HERE/'POST_SEAL_RECHECK.json',dict(status='PASS',runs=16,
        seal_sha256=sha(HERE/'PRE_GT_SEAL.json'),files_checked=checked,
        GT_pose_read=False,predicted_trajectory_content_read=False,
        frozen_source_files_checked=audit['checked'],frozen_extensions_checked=2,
        pre_GPU_code_files_checked=len(code_seal['files']),parent_reference_files_checked=reference_files,
        Stage2C_started=False))
    print('ALL16_SEAL_REVERIFIED',checked,flush=True)


if __name__=='__main__':main()
