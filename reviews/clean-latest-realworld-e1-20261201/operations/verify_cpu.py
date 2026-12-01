import json,os,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
env=os.environ.copy();env['CUDA_VISIBLE_DEVICES']='-1';env['PYTHONPATH']=str(HERE/'runtime')
p=subprocess.run([sys.executable,'-m','unittest','test_contracts','test_scale_contracts','-v'],cwd=HERE,env=env,capture_output=True,text=True)
dest=HERE/'tests';dest.mkdir(exist_ok=True)
(dest/'CPU_TEST_TRANSCRIPT.txt').write_text(p.stdout+p.stderr,encoding='utf-8')
result=dict(status='PASS' if p.returncode==0 else 'FAIL',returncode=p.returncode,time_unix=time.time(),command=['python','-m','unittest','test_contracts','test_scale_contracts','-v'],CUDA_VISIBLE_DEVICES='-1',real_GPU_or_model_used=False)
(dest/'CPU_TEST_RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(p.stdout+p.stderr);raise SystemExit(p.returncode)
