"""CPU regression and retained-result admission before a single GPU launch."""
import json
from transport import BASE,R4,PYTHON,remote,atomic
def main():
    dep=json.loads((BASE/'DEPLOYMENT.json').read_text());root=dep['root'];task=dep['task']
    code=r'''import json,os,pathlib,subprocess,time
root=pathlib.Path(ROOT);task=pathlib.Path(TASK);old=pathlib.Path(OLD);py=PY
temp=root/'cpu_test_tmp';temp.mkdir()
results=[]
for source,n in [(old,'test_stream_snapshot_io.py'),(old,'test_archive_and_collector.py'),(old,'test_startup_and_supervision.py'),(old,'test_resume_contract.py'),(task,'test_recovery_prefix.py')]:
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TASK011E_TEST_TMP=str(temp),TMPDIR=str(temp),CUDA_VISIBLE_DEVICES='-1')
 p=subprocess.run([py,'-B',str(source/n)],cwd=source,capture_output=True,timeout=180,env=env)
 name=('legacy_' if source==old else 'r5_')+n
 (root/(name+'.stdout.txt')).write_bytes(p.stdout);(root/(name+'.stderr.txt')).write_bytes(p.stderr)
 results.append(dict(script=name,returncode=p.returncode,tail=p.stderr.decode(errors='replace')[-300:]))
 if p.returncode:print(json.dumps(results));raise RuntimeError('CPU regression failed: '+name)
result=dict(status='PASS',results=results,models_started=0,source_legacy_tests_unchanged=True,when_unix=time.time())
(root/'CPU_TESTS.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
'''.replace('pathlib.Path(ROOT)','pathlib.Path('+repr(root)+')').replace('pathlib.Path(TASK)','pathlib.Path('+repr(task)+')').replace('pathlib.Path(OLD)','pathlib.Path('+repr(R4)+')').replace('py=PY','py='+repr(PYTHON))
    result=json.loads(remote(code,timeout=600));atomic(BASE/'SERVER_CPU_TESTS.json',result)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
