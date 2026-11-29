
import hashlib,json,os,pathlib,subprocess,sys,time
payload=json.loads(sys.stdin.buffer.read());task=pathlib.Path(payload['remote_task']);root=task.parents[2]
temp=root/'cpu_test_tmp';temp.mkdir(exist_ok=True)
env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',
         TMPDIR=str(temp),TEMP=str(temp),TMP=str(temp),TASK011E_TEST_TMP=str(temp))
start=time.time()
p=subprocess.run([sys.executable,'-B','-m','unittest','discover','-p','test_*.py','-v'],cwd=task,env=env,capture_output=True)
cpu=dict(status='PASS' if p.returncode==0 else 'FAIL',exit_code=p.returncode,seconds=time.time()-start,
         temporary_directory=str(temp),stdout=p.stdout.decode(),stderr=p.stderr.decode())
(root/'R9_CPU_REGRESSION.json').write_text(json.dumps(cpu,indent=2))
assert p.returncode==0,p.stderr.decode()[-8000:]
assert b'skipped=' not in p.stderr,p.stderr.decode()[-3000:]
sys.path.insert(0,str(task))
import torch,torch_scatter
from graphagg_observer import make_scatter_mean_observer
from unittest.mock import patch
import math
original=torch_scatter.scatter_mean
records=[]
saved_zeros=torch.zeros
def guard_zeros(*args,**kwargs):
 shape=args[0] if args else kwargs['size']
 if isinstance(shape,int):shape=(shape,)
 assert math.prod(shape)*2<256*1024**2,'Bounded diagnostic rejected an oversized native allocation'
 return saved_zeros(*args,**kwargs)
for case in payload['fixture']:
 shape=case['source_shape'];values=case['index_values'];groups=max(values)+1
 ix=torch.tensor(values,device='cuda:0',dtype=torch.long)
 assert hashlib.sha256(ix.cpu().numpy().tobytes()).hexdigest()==case['index_sha256']
 src=((torch.arange(math.prod(shape),device='cuda:0',dtype=torch.int32)%7)-3).to(torch.float16).reshape(shape)/64
 events=[];wrapped=make_scatter_mean_observer(original,events.append,pin_output_dim_size=True)
 pairs=[]
 for repeat in range(6):
  with patch.object(torch,'zeros',guard_zeros):expected=original(src,ix,dim=1)
  actual=wrapped(src,ix,dim=1)
  assert torch.equal(actual,expected),'R9 wrapper/native output mismatch'
  assert events[-1]['index_unchanged'] and events[-1]['output_dim_size']==groups
  pairs.append(dict(repeat=repeat,bitwise_equal=True,max_abs_error=0.0))
  del actual,expected
 records.append(dict(call_id=case['call_id'],groups=groups,source_is_synthetic=True,
                     actual_saved_index=True,pairs=pairs,events=events))
 del src,ix
 torch.cuda.empty_cache()
gpu=dict(status='PASS',torch=torch.__version__,cuda=torch.version.cuda,scatter=torch_scatter.__version__,
         pairs=sum(len(r['pairs']) for r in records),all_bitwise_equal=True,cases=records,
         model_loaded=False,BA_called=False)
(root/'R9_GPU_SCATTER_ADMISSION.json').write_text(json.dumps(gpu,indent=2))
print(json.dumps(dict(cpu=cpu,gpu=gpu)))
