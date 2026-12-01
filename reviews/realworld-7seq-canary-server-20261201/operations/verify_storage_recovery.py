"""CPU-only validation of the isolated output-writer recovery."""
import json,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
ROOT=json.loads((HERE/'MIGRATION_PREPARATION.json').read_text())['remote_root']
PYTHON='/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python'
code=r'''
import json,sys,tempfile,pathlib,numpy as np,shutil
from types import SimpleNamespace
root=pathlib.Path(__ROOT__);sys.path.insert(0,str(root/'runtime'))
from storage_io import save_video_npz,sha_array
tests=[]
with tempfile.TemporaryDirectory(prefix='storage_cpu_test_',dir=root/'evidence') as d:
 p=pathlib.Path(d)/'video.npz';x=np.arange(4096,dtype=np.float32).reshape(64,64)[::2,::2]
 r=save_video_npz(p,images=np.zeros((4,3,36,48),np.uint8),x=x)
 assert r['roundtrip_pass'] and r['file_bytes']==r['compressed_bytes'];tests.append('real_disk_lossless_roundtrip')
 q=pathlib.Path(d)/'small_budget.npz'
 r=save_video_npz(q,zeros=np.zeros(4_000_000,np.float32),floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=100_000))
 assert r['logical_bytes']>100_000 and r['compressed_bytes']+110<100_000;tests.append('exact_compressed_budget')
 try:save_video_npz(pathlib.Path(d)/'blocked.npz',x=x,floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=110))
 except RuntimeError:tests.append('insufficient_compressed_budget_stops')
 else:raise AssertionError('Expected disk stop')
 try:save_video_npz(p,x=x)
 except FileExistsError:tests.append('previous_result_not_overwritten')
 else:raise AssertionError('Expected existing-path stop')
record={'status':'PASS','tests':tests,'test_count':len(tests),'pytorch_imported':'torch' in sys.modules,'gpu_used':False,'numpy':np.__version__,'disk_free':shutil.disk_usage(root).free}
(root/'evidence/STORAGE_CPU_RECOVERY_TEST.json').write_text(json.dumps(record,indent=2));print(json.dumps(record))
'''.replace('__ROOT__',repr(ROOT))
out=remote(code,python=PYTHON,timeout=120).decode()
print(out)
record=json.loads(out.strip().splitlines()[-1]);atomic(HERE/'STORAGE_CPU_RECOVERY_TEST.json',record)
failure=json.loads((HERE/'received/native_downtown1_b560_server_a02/attempt.json').read_text())
assert failure['status']=='FAILED'
log=(HERE/'received/native_downtown1_b560_server_a02/logs/stdout.log').read_text(errors='replace')
assert 'STORAGE_BLOCKED: video write would breach 10GiB reserve' in log
assert 'Final Global BA Done!' in log and '1427/1427' in log
assert not (HERE/'received/native_downtown1_b560_server_a02/outputs/downtown1/video.npz').exists()
atomic(HERE/'STORAGE_RECOVERY_REVIEW.json',{'reviewed_unix':time.time(),
 'failed_attempt':'native_downtown1_b560_server_a02','tracking_complete':True,
 'final_ba_complete':True,'filler_complete':False,'recoverable_video_or_full_poses':False,
 'failure':'ISOLATED_OUTPUT_WRITER_USED_UNCOMPRESSED_BUDGET',
 'original_failure_preserved_and_locally_hash_verified':True,
 'fix':'Exact lossless compressed size in CPU RAM, floor checks before and during disk write, full array hash round-trip',
 'math_changed':False,'buffer':560,'seed':43,'resolution_or_parameters_changed':False,
 'remote_tests':record,'reviewed_replacement_attempt':'native_downtown1_b560_server_a03',
 'automatic_retry_on_future_failure':False})
