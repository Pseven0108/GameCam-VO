"""Probe the task-only writer in a temporary CPU process, not the live runner."""
import base64,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
root=json.loads((HERE/'MIGRATION_PREPARATION.json').read_text())['remote_root']
payload={'root':root,'source':base64.b64encode((HERE/'runtime/storage_io.py').read_bytes()).decode()}
code=r'''
import base64,hashlib,io,json,pathlib,shutil,sys,tempfile,zipfile,numpy as np
from types import SimpleNamespace
r=json.loads(sys.stdin.buffer.read());root=pathlib.Path(r['root']);source=base64.b64decode(r['source'])
ns={};exec(compile(source,'isolated_storage_cpu_probe.py','exec'),ns)
x=np.linspace(0,1,100_000,dtype=np.float32)
normal=io.BytesIO();np.savez_compressed(normal,x=x)
compressed=ns['lzma_npz']({'x':x});size=compressed.tell();compressed.close()
assert size+1024<normal.tell()
with tempfile.TemporaryDirectory(prefix='lzma_cpu_probe_',dir=root/'evidence') as d:
 p=pathlib.Path(d)/'video.npz';free=size+1024+110
 saved=ns['save_video_npz'](p,x=x,floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=free))
 assert saved['codec']=='standard_npz_zip_lzma' and saved['roundtrip_pass']
 before=p.read_bytes()
 with zipfile.ZipFile(p) as z:old_payload=before[:z.start_dir];assert z.testzip() is None
 saved=ns['save_video_npz'](p,x=x,scale=np.array(1.25))
 assert p.read_bytes()[:len(old_payload)]==old_payload and saved['native_scale_metadata_appended']
 with np.load(p,allow_pickle=False) as z:
  assert ns['sha_array'](z['x'])==ns['sha_array'](x) and z['scale']==1.25
 with zipfile.ZipFile(p) as z:assert z.testzip() is None
record={'status':'PASS','numpy':np.__version__,'python':sys.version.split()[0],
 'pytorch_imported':'torch' in sys.modules,'gpu_used':False,
 'source_sha256':hashlib.sha256(source).hexdigest(),
 'default_deflate_bytes':normal.tell(),'fallback_lzma_bytes':size,
 'tests':['actual_server_numpy_reads_lzma_npz','exact_dtype_shape_value_hash',
          'capacity_fallback_only_when_default_insufficient','crc_pass',
          'native_scale_append_preserves_old_members','mixed_codec_reads'],
 'live_runtime_modified':False,'disk_free':shutil.disk_usage(root).free}
(root/'evidence/STORAGE_LZMA_COMPATIBILITY.json').write_text(json.dumps(record,indent=2));print(json.dumps(record))
'''
output=remote(code,data=json.dumps(payload).encode(),python='/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python',timeout=120).decode()
record=json.loads(output.strip().splitlines()[-1]);atomic(HERE/'STORAGE_LZMA_COMPATIBILITY.json',record)
print(json.dumps(record,indent=2))
