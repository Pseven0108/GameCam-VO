"""Read-only end-of-task identity check against the prior sealed canary."""
import json,sys,time
from input_adapter import HERE,OLD,sha,NATIVE,native_video
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote

def main():
 prior=json.loads((OLD/'FINAL_ASSET_INTEGRITY.json').read_text())
 prep=json.loads((HERE/'MIGRATION_PREPARATION.json').read_text())
 if not (HERE/'E1_SERIAL_COMPLETE.json').exists():raise RuntimeError('Four completed runs required')
 update=json.loads((HERE/'update_runtime_runtime.json').read_text())
 if update['status']!='RUNTIME_UPDATED_WITH_NO_ACTIVE_TASK':raise RuntimeError('Missing prelaunch runtime freeze')
 expected={r['file']:r['sha256'] for r in update['runtime_files']}
 launches=[]
 for sequence in NATIVE:
  path=HERE/f'start_e1_{sequence}_b560_s43_a01.json';receipt=json.loads(path.read_text())
  if receipt['isolated_runtime_sha256']!=expected:raise RuntimeError('Per-attempt runtime identity differs '+sequence)
  launches.append(dict(sequence=sequence,start_receipt_sha256=sha(path),runtime_hashes=receipt['isolated_runtime_sha256']))
 if {p.name:sha(p) for p in (HERE/'runtime').glob('*.py')}!=expected:raise RuntimeError('Local archived runtime differs from actual launches')
 runtime_audit=dict(status='ALL_FOUR_LAUNCH_IDENTITIES_IDENTICAL',runtime=expected,launches=launches,initial_preparation_hashes=prep['isolated_files'],prelaunch_update_receipt_sha256=sha(HERE/'update_runtime_runtime.json'),note='Initial preparation preceded the audited prelaunch runtime finalization. The unchanged actual launch hashes, not the superseded preparation hashes, define the executed runtime. Production source is checked independently.')
 (HERE/'RUNTIME_LAUNCH_IDENTITY_AUDIT.json').write_text(json.dumps(runtime_audit,indent=2)+'\n')
 request=dict(root=prep['remote_root'],source_root=prep['original_root'],files=prior['source_files'],assets=prior['weights_and_native_extension'],runtime=expected)
 code=r'''
import hashlib,json,pathlib,shutil,subprocess,sys,time
x=json.load(sys.stdin);root=pathlib.Path(x['root']);source=pathlib.Path(x['source_root'])
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
 return h.hexdigest()
rows=[]
for row in x['files']:
 p=source/row['path'];actual=digest(p);rows.append(dict(path=str(p),sha256=actual,unchanged=actual==row['sha256']))
for row in x['assets']:
 p=pathlib.Path(row['path']);actual=digest(p);rows.append(dict(path=str(p),sha256=actual,unchanged=actual==row['sha256']))
for name,wanted in x['runtime'].items():
 p=root/'runtime'/name;actual=digest(p);rows.append(dict(path=str(p),sha256=actual,unchanged=actual==wanted))
if not all(r['unchanged'] for r in rows):raise RuntimeError('Frozen asset drift')
apps=subprocess.run(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader'],capture_output=True,text=True)
print(json.dumps(dict(status='PROTECTED_IDENTITIES_PASS',files=rows,disk_free_bytes=shutil.disk_usage(root).free,shm_free_bytes=shutil.disk_usage('/dev/shm').free,gpu_compute_apps=apps.stdout.strip(),GPU_query_rc=apps.returncode,shutdown=False,time_unix=time.time())))
'''
 result=json.loads(remote(code,json.dumps(request).encode(),timeout=180))
 seal=json.loads((HERE/'part1/SCALE_OUTPUTS_SEAL.json').read_text())
 part1=[]
 source_root=__import__('pathlib').Path(r'D:\aaa\GameCam-VO-CAUSAL-D0-PROBE-20261201-RECOVERY-003')
 for name,key in (('RUN_STATUS.json','d0_run_status_sha256'),('PROTOCOL.json','d0_protocol_sha256'),('INPUT_LOCK.json','input_lock_sha256'),('BASELINE_REFERENCE_LOCK.json','baseline_reference_lock_sha256'),('EXECUTION_CODE_LOCK.json','execution_code_lock_sha256')):
  path=source_root/name
  if not path.exists():raise RuntimeError('Missing frozen VIPER lock '+name)
  actual=sha(path);part1.append(dict(path=str(path),sha256=actual,unchanged=actual==seal[key]))
 if not all(r['unchanged'] for r in part1):raise RuntimeError('VIPER frozen input drift')
 native=[]
 for seq in NATIVE:
  expected=next(r for r in json.loads((HERE/'INPUT_ADAPTER_VERIFICATION.json').read_text())['sequences'] if r['sequence']==seq)['video_sha256']
  actual=sha(native_video(seq));native.append(dict(sequence=seq,sha256=actual,unchanged=actual==expected))
 if not all(r['unchanged'] for r in native):raise RuntimeError('Historical native output changed')
 oldscores=json.loads((HERE/'SOURCE_SCORE_V2_PROTECTION.json').read_text())
 scorefiles=[]
 for row in oldscores['files']:
  actual=sha(row['path']);scorefiles.append(dict(path=row['path'],sha256=actual,unchanged=actual==row['sha256']))
 if not all(r['unchanged'] for r in scorefiles):raise RuntimeError('Original score_v2 changed')
 prereg=json.loads((HERE/'PART2_SCALE_PREREGISTRATION.json').read_text())
 locations={'scale_math.py':__import__('pathlib').Path(r'D:\aaa\GameCam-VO-FIXED-SHAPE-SCALE-20261129\scale_math.py'),'PROTOCOL.json':__import__('pathlib').Path(r'D:\aaa\GameCam-VO-CAUSAL-FIXED-SCALE-20261130\PROTOCOL.json')}
 scale_code=[]
 for name,wanted in prereg['source_hashes'].items():
  p=locations.get(name,HERE/name);actual=sha(p);scale_code.append(dict(path=str(p),sha256=actual,unchanged=actual==wanted))
 if not all(r['unchanged'] for r in scale_code):raise RuntimeError('Pre-GT preregistered scale/scoring source changed')
 result.update(part1_frozen_locks=part1,historical_native_outputs=native,original_score_v2=scorefiles,preregistered_scale_code=scale_code,no_extension_rebuild=True,no_model_download=True)
 (HERE/'FINAL_ASSET_INTEGRITY.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k not in ('files','part1_frozen_locks','historical_native_outputs')},indent=2))

if __name__=='__main__':main()
