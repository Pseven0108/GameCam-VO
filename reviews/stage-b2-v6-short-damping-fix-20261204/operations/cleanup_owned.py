from control import HERE,remote,write
from assemble_review import read
import json

def main():
    result=read(HERE/'PIPELINE_RESULT.json')
    assert result['formal_runs']==sum(batch['new_runs'] for batch in result['batches'])
    tasks=[]
    for name in (batch['batch'] for batch in result['batches']):
        path=HERE/'batches'/name
        assert read(path/'post_seal/POWER_POLICY_FINAL_CHECK.json')['status']=='PASS'
        tasks.append(read(path/'WORKFLOW_EXECUTION.json')['task'])
    code=f'''import json, pathlib, shutil, socket, subprocess, time
tasks={tasks!r}
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.used,memory.free','--format=csv,noheader'],text=True).strip()
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
assert not compute and int(gpu.split(',')[1].strip().split()[0])==0,gpu
assert not pathlib.Path('/run/systemd/shutdown/scheduled').exists()
owned=[]
for task in tasks:
 for base,label,empty in [('/root',task+'_scratch',('runs','inputs','probes','tmp','upload')),
                          ('/root/rivermind-data',task,('deliveries',))]:
  parent=pathlib.Path(base).resolve()
  p=parent/label
  assert p.resolve().parent==parent and not p.is_symlink()
  if p.is_dir():
   assert json.loads((p/'OWNER.json').read_text())==dict(task=task,policy='KEEP_REMOTE_ONLINE')
   assert all(not any((p/name).iterdir()) for name in empty)
   owned.append(p)
for p in owned: shutil.rmtree(p)
print(json.dumps(dict(status='PASS',policy='KEEP_REMOTE_ONLINE',gpu=gpu,host=socket.gethostname(),
 ssh_alive=True,shutdown_scheduled=False,compute_processes=[],owned_temp_dirs_removed=[str(p) for p in owned],
 time=time.time())))
'''
    result=json.loads(remote(code))
    receipt=HERE/'POWER_POLICY_FINAL_CHECK.json'
    if receipt.is_file():
        receipt=HERE/'POWER_POLICY_POST_PUBLICATION.json'
    write(receipt,result)
    print('V6_REMOTE_ONLINE_IDLE',result['gpu'],flush=True)

if __name__=='__main__':
    main()
