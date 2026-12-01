"""CPU probe of metadata compatibility without touching an active runtime."""
import base64,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
root=json.loads((HERE/'MIGRATION_PREPARATION.json').read_text())['remote_root']
request={'root':root,'module':base64.b64encode((HERE/'runtime/storage_io.py').read_bytes()).decode()}
code=r'''
import base64,hashlib,json,pathlib,sys,tempfile,numpy as np,zipfile
r=json.loads(sys.stdin.buffer.read());root=pathlib.Path(r['root']);code=base64.b64decode(r['module'])
ns={};exec(compile(code,'isolated_storage_candidate','exec'),ns);save=ns['save_video_npz']
with tempfile.TemporaryDirectory(prefix='metadata_cpu_probe_',dir=root/'evidence') as d:
 p=pathlib.Path(d)/'video.npz';x=np.arange(128,dtype=np.float32)
 save(p,poses=x)
 with zipfile.ZipFile(p) as z:prefix=p.read_bytes()[:z.start_dir]
 save(p,poses=x,scale=np.array(1.25))
 assert p.read_bytes()[:len(prefix)]==prefix
 with np.load(p) as z:assert np.array_equal(z['poses'],x) and z['scale']==1.25
 prior=p.read_bytes()
 try:save(p,poses=x+1,scale=np.array(1.5))
 except FileExistsError:pass
 else:raise AssertionError('Changed original array accepted')
 assert p.read_bytes()==prior
result={'status':'PASS','server_numpy':np.__version__,'preserves_original_zip_member_bytes':True,
        'preserves_exact_values':True,'rejects_modified_pose_array':True,'pytorch_imported':'torch' in sys.modules,
        'runtime_modified':False,'candidate_sha256':hashlib.sha256(code).hexdigest()}
(root/'evidence/STORAGE_METADATA_CPU_TEST.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
'''
out=remote(code,json.dumps(request).encode(),python='/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python',timeout=90).decode()
result=json.loads(out.strip().splitlines()[-1]);atomic(HERE/'STORAGE_METADATA_CPU_TEST.json',result)
print(json.dumps(result,indent=2))
