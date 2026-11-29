"""Capture bounded, read-only R10 evidence without importing any research module."""
from pathlib import Path
import base64
import datetime
import hashlib
import json
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / 'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote, atomic, sha


def main():
    prep = json.loads((BASE / 'R10_PREPARATION.json').read_text())
    code = r'''import base64,hashlib,json,pathlib,time
root=pathlib.Path(REMOTE_ROOT); task=root/'repo/experiments/TASK011E'
run=task/'runs/43/val_039_00350-00413/A0'
ledger=task/'execution_ledger/s43_val_039_00350-00413_A0'
files=[]
def take(p):
 if not p.is_file():return
 if p.stat().st_size>8*1024**2:raise RuntimeError('Bounded read exceeded: '+p.name)
 data=p.read_bytes()
 files.append(dict(path=p.relative_to(root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),data_b64=base64.b64encode(data).decode()))
for name in ['BATCH_CHECKPOINT.json','BATCH_STOPPED.json','BATCH_TERMINAL.json','ARCHIVE_RECEIVER.json']:
 take(task/name)
for name in ['ATTEMPT.json','CHILD_STAGE.json','CHILD_EXCEPTION.json','TRACKING_CHILD_COMPLETE.json',
 'NATIVE_CACHE_EQUIVALENCE.json','GRAPHAGG_DIAGNOSTICS.jsonl','native_ba_calls.jsonl','native_config.yaml',
 'FINAL_STAGE.json','SUCCESS.json','RESULT.json','FINAL_EVALUATION.json']:
 take(run/name)
for p in ledger.glob('*'):
 if p.is_file() and p.suffix in ('.json','.txt','.log'):take(p)
for p in (task/'fixed_state/snapshots'/__ATTEMPT_ID__/'43/val_039_00350-00413').glob('*.jsonl'):take(p)
print(json.dumps(dict(as_of_unix=time.time(),files=files)))
'''.replace('REMOTE_ROOT', repr(prep['remote_root'])).replace('__ATTEMPT_ID__', repr(prep['attempt_id']))
    value = json.loads(remote(code, timeout=90))
    stamp = datetime.datetime.fromtimestamp(value['as_of_unix'], datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    root = BASE / 'evidence' / ('R10_runtime_' + stamp)
    root.mkdir(parents=True, exist_ok=False)
    saved = []
    for row in value['files']:
        rel = Path(row['path'])
        if rel.is_absolute() or '..' in rel.parts:
            raise RuntimeError('Unsafe evidence path')
        data = base64.b64decode(row['data_b64'], validate=True)
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise RuntimeError('Evidence transport hash mismatch')
        out = root / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        saved.append({k: v for k, v in row.items() if k != 'data_b64'})
    graph = next(root.rglob('GRAPHAGG_DIAGNOSTICS.jsonl'))
    def events(p):
        result=[]
        for line in p.read_text().splitlines():
            try: result.append(json.loads(line))
            except json.JSONDecodeError: pass  # A growing journal may have one unfinished last line.
        return result
    before=events(next((BASE/'evidence/R9').rglob('GRAPHAGG_DIAGNOSTICS.jsonl')))
    after=events(graph)
    a={r['call_id']:r for r in before if r.get('event')=='graphagg_enter'}
    b={r['call_id']:r for r in after if r.get('event')=='graphagg_enter'}
    keys=('net_shape','net_dtype','net_device','ii_shape','ii_dtype','ii_device','ii_sha256')
    common=sorted(set(a)&set(b))
    differences=[dict(call_id=i,fields=[k for k in keys if a[i].get(k)!=b[i].get(k)]) for i in common
                 if any(a[i].get(k)!=b[i].get(k) for k in keys)]
    exits=[r for r in after if r.get('event')=='graphagg_exit']
    call60=[r for r in exits if r.get('call_id')==60]
    status=dict(as_of_unix=value['as_of_unix'],evidence_directory=str(root),captured_files=saved,
        comparison_previous_attempt='R9',
        completed_GraphAgg_calls=len(exits),last_GraphAgg_exit=exits[-1] if exits else None,
        original_failure_call60=call60[0] if call60 else None,
        common_index_shape_contexts=len(common),same_index_shape_contexts=len(common)-len(differences),
        context_differences=differences,feature_or_trajectory_equivalence_claimed=False,
        research_processes_modified=False,CUDA_initialized=False)
    archive=Path(prep['local_archive'])
    receipts=[json.loads(line) for line in (archive/'ARCHIVE_RECEIPTS.jsonl').read_text().splitlines()]
    identity=[]
    for row in receipts:
        manifest=Path(row['local_manifest'])
        if not manifest.is_relative_to(archive) or sha(manifest)!=row['local_manifest_sha256']:
            raise RuntimeError('Archived manifest identity differs')
        if row.get('local_full_read_verified') is not True:
            raise RuntimeError('Archive read verification missing')
        identity.append(row)
    atomic(root/'LOCAL_ARCHIVE_RECEIPTS.json', identity)
    status['verified_archive_receipts']=len(identity)
    atomic(root/'RUNTIME_CAPTURE_SUMMARY.json', status)
    atomic(BASE/'R10_REAL_RUNTIME_EVIDENCE.json', status)
    print(json.dumps({k:v for k,v in status.items() if k not in ('captured_files','last_GraphAgg_exit')},indent=2))


if __name__=='__main__':main()
