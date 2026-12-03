"""Verify every pre-GT byte seal before/after independent CPU scoring."""
import json,time
from pathlib import Path
from control import HERE,write
from io_utils import sha

def verify(output='POST_SEAL_INTEGRITY_VERIFICATION.json'):
 seal=HERE/'PRE_GT_SEAL.json';complete=json.loads((HERE/'MATRIX_COMPLETE.json').read_text(encoding='utf-8'))
 assert complete['status']=='ALL52_DELIVERED_AND_VERIFIED' and len(complete['runs'])==52
 assert sha(seal)==complete['seal_sha256']
 locked=json.loads(seal.read_text(encoding='utf-8'));assert locked['runs']==52 and locked['new_runs']==39 and locked['reused_runs']==13 and locked['auxiliary_runs']==52
 errors=[]
 for row in locked['files']:
  p=Path(row['path'])
  if not p.is_file() or p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:errors.append(str(p))
 probe=json.loads((HERE/'GPU_CONTRACT_PROBES_PASS.json').read_text(encoding='utf-8'))
 probe_files=0
 assert probe['status']=='PASS' and len(probe['probes'])==2
 for evidence in probe['probes']:
  for name,row in evidence['files'].items():
   p=HERE/'probe_receipts'/evidence['probe_id']/name
   if not p.is_file() or p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:errors.append(str(p))
   probe_files+=1
 references=json.loads((HERE/'SOURCE_REFERENCE_SHA256.json').read_text(encoding='utf-8'))['files']
 for name,digest in references.items():
  p=HERE/name
  if not p.is_file() or sha(p)!=digest:errors.append(str(p))
 record=dict(status='PASS' if not errors else 'FAIL',files=len(locked['files']),mismatches=errors,
  pre_GT_seal_sha256=sha(seal),runs=52,new_runs=39,reused_runs=13,
  auxiliary_runs=52,transitive_probe_files=probe_files,source_reference_files=len(references),time=time.time())
 write(HERE/output,record);assert not errors,errors
 return record

if __name__=='__main__':print(json.dumps(verify(),indent=2))
