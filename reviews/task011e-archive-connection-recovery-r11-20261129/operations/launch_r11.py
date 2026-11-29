"""Run the R11 admission checks, then start the authorized serial continuation once."""
from __future__ import annotations

import json
import pathlib
import sys
import time

BASE = pathlib.Path(__file__).resolve().parent
R6 = BASE.parent / "TASK011E_ARCHIVE_RECOVERY_R6_20261129"
sys.path.insert(0, str(R6))
from transport import PYTHON, atomic, remote  # noqa: E402


def main() -> None:
    if (BASE / "SERVICE_START.json").exists():
        raise FileExistsError("R11 runtime launch is one-shot; no automatic restart")
    admission=json.loads((BASE/'reports/R11_DEPLOYMENT_ADMISSION.json').read_text(encoding='utf-8'))
    if not (admission['status']=='PASS' and admission['cpu_tests_passed'] and admission['receiver_tests_passed'] and admission['code_scope_unchanged_math'] and admission['all99_sealed_terminals_verified']):
        raise RuntimeError('R11 transport-only repair admission is incomplete')
    prep = json.loads((BASE / "R11_PREPARATION.json").read_text(encoding="utf-8"))
    deployment = json.loads((BASE / "DEPLOYMENT.json").read_text(encoding="utf-8"))
    target = json.loads((BASE / "targets/R11.json").read_text(encoding="utf-8"))
    receiver = json.loads((BASE / "R11_RECEIVER_START.json").read_text(encoding="utf-8"))
    if deployment.get("status") != "DEPLOYED_NO_MODEL_STARTED" or receiver.get("status") != "STARTED":
        raise RuntimeError("R11 deployment or archive receiver is not ready")
    if prep["attempt_id"] != target["attempt_id"] or target["remote_task"] != deployment["task"]:
        raise RuntimeError("R11 launch identity mismatch")

    code = r'''
import json,os,pathlib,shutil,subprocess,sys,time
root=pathlib.Path(__R11_ROOT_LITERAL__);task=pathlib.Path(__R11_TASK_LITERAL__);approval=task/'RUNTIME_AUTHORIZATION.json'
sys.path.insert(0,str(task))
from offline_environment import runtime_environment
runtime_env=runtime_environment(task)
(task/'tmp').mkdir(exist_ok=True)
assert not (root/'SERVICE_START.json').exists(),'R11 is one-shot; never restart'
assert json.loads((root/'DEPLOYMENT.json').read_text())['status']=='DEPLOYED_NO_MODEL_STARTED'
assert shutil.disk_usage(task).free>=10*1024**3,'R11 safety floor is 10 GiB'
assert shutil.disk_usage('/dev/shm').free>=8*1024**3,'R11 approved SHM gate not met'
gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader,nounits'],text=True).strip()
assert '3090' in gpu and int(gpu.rsplit(',',1)[1].strip())>=23000,'RTX 3090 capacity gate failed'
assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU is busy'
hb=json.loads((task/'ARCHIVE_RECEIVER.json').read_text())
assert hb['attempt_id']==__R11_ATTEMPT_LITERAL__ and hb['receiver_id']==__R11_RECEIVER_LITERAL__ and time.time()-hb['when_unix']<30,'R11 archive receiver heartbeat stale'
assert shutil.disk_usage(__R11_ROOT_LITERAL__).free>=10*1024**3,'R11 disk reserve failed'
with (root/'SERVICE.log').open('xb') as log:
 p=subprocess.Popen([__R11_PYTHON_LITERAL__,'-B','-u',str(task/'r11_orchestrator.py'),'--approval',str(approval)],cwd=task,
   env=runtime_env,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
value=dict(status='STARTED_ONCE',pid=p.pid,root=str(root),task=str(task),attempt_id=__R11_ATTEMPT_LITERAL__,
 retry_job=__R11_RETRY_LITERAL__,approved_new_attempts=186,shutdown=False,when_unix=time.time(),
 offline_cache_environment={k:runtime_env[k] for k in ('HF_HOME','HUGGINGFACE_HUB_CACHE','HF_HUB_CACHE','TORCH_HOME','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE')})
with (root/'SERVICE_START.json').open('x') as f:json.dump(value,f,indent=2)
print(json.dumps(value))
'''
    literals = {
        "__R11_ROOT_LITERAL__": repr(prep["remote_root"]),
        "__R11_TASK_LITERAL__": repr(prep["remote_task"]),
        "__R11_ATTEMPT_LITERAL__": repr(prep["attempt_id"]),
        "__R11_RECEIVER_LITERAL__": repr(target["receiver_id"]),
        "__R11_RETRY_LITERAL__": repr(prep["retry_job"]),
        "__R11_PYTHON_LITERAL__": repr(PYTHON),
    }
    for marker, literal in literals.items():
        code = code.replace(marker, literal)
    if "__R11_" in code or "ARCHIVE_RECEIVER.json" not in code:
        raise RuntimeError("R11 launch template did not preserve its protocol identifiers")
    compile(code, "<R11 remote launch>", "exec")
    result = json.loads(remote(code, timeout=90, python=PYTHON).decode("utf-8"))
    atomic(BASE / "SERVICE_START.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
