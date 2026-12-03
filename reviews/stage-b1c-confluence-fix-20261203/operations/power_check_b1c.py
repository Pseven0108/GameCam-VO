"""Confirm B1c has left the assigned GPU idle and the remote server online."""
import json
from pathlib import Path
from control import HERE, remote, write
from protocol import SCRATCH, DATA


def check(name='POWER_POLICY_FINAL_CHECK.json'):
    code=f'''import json,pathlib,shutil,socket,subprocess,time
scratch=pathlib.Path({SCRATCH!r}).resolve()
data=pathlib.Path({DATA!r}).resolve()
for root in (scratch,data):
 assert json.loads((root/'OWNER.json').read_text())==dict(task={HERE.name!r},policy='KEEP_REMOTE_ONLINE')
gpus=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.used,memory.free','--format=csv,noheader'],text=True).strip()
compute=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],text=True).strip()
assert not compute and all(int(row.split(',')[1].strip().split()[0])==0 for row in gpus.splitlines()),gpus
scheduled=pathlib.Path('/run/systemd/shutdown/scheduled').exists()
assert not scheduled
temporary={{name:list(p.name for p in (root/name).iterdir()) for root,name in [
 (scratch,'runs'),(scratch,'inputs'),(scratch,'probes'),(scratch,'tmp'),(scratch,'upload'),(data,'deliveries')]}}
assert not any(temporary.values()),temporary
processes=[]
for p in pathlib.Path('/proc').glob('[0-9]*/cmdline'):
 try: parts=p.read_bytes().split(bytes(1))
 except OSError:continue
 if any(part in [str(scratch/'runtime'/x).encode() for x in ('launch.py','run_one_remote.py')] for part in parts):
  processes.append(p.parent.name)
assert not processes,processes
print(json.dumps(dict(status='PASS',policy='KEEP_REMOTE_ONLINE',gpu=gpus,compute_processes=[],temporary=temporary,
 shutdown_scheduled=scheduled,ssh_alive=True,active_task_processes=processes,host=socket.gethostname(),time=time.time())))
'''
    result=json.loads(remote(code))
    write(HERE/'post_seal'/name,result)
    return result


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
