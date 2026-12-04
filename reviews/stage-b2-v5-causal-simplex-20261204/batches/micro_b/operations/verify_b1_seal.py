"""Independently rehash every sealed output and inherited source."""
import json
import time
from pathlib import Path

from control import HERE,write
from io_utils import sha
from workflow_protocol import TOTAL_COUNT,NEW_COUNT,PHASE


def verify():
    p=HERE/'PRE_GT_SEAL.json'
    complete=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
    assert complete['status']=='DELIVERED_AND_VERIFIED' and len(complete['runs'])==TOTAL_COUNT
    digest=sha(p)
    assert digest==complete['seal_sha256']
    seal=json.loads(p.read_text(encoding='utf-8'))
    assert seal['phase']==PHASE and seal['new_runs']==NEW_COUNT and not seal['GT_pose_read']
    bad=[]
    for row in seal['files']:
        file=Path(row['path'])
        if not file.is_file() or file.stat().st_size!=row['bytes'] or sha(file)!=row['sha256']:
            bad.append(str(file))
    for rel,digest_expected in json.loads((HERE/'SOURCE_REFERENCE_SHA256.json').read_text())['files'].items():
        if sha(HERE/rel)!=digest_expected:bad.append(rel)
    result=dict(status='PASS' if not bad else 'FAIL',pre_GT_seal_sha256=digest,files=len(seal['files']),
                mismatches=bad,phase=PHASE,time=time.time())
    write(HERE/'POST_SEAL_INTEGRITY_VERIFICATION.json',result)
    assert not bad,bad
    return result


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
