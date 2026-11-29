"""Copy only R8's task code for an isolated engineering repair candidate."""
from pathlib import Path
import json
import shutil

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R8_20261129'
TASK=BASE/'repo/experiments/TASK011E'

def main():
    if TASK.exists():raise FileExistsError('R9 candidate already exists')
    shutil.copytree(OLD/'repo/experiments/TASK011E',TASK,
                    ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for source,target in (
        ('deploy_r8.py','deploy_r9.py'),('launch_r8.py','launch_r9.py'),
        ('start_r8_receiver.py','start_r9_receiver.py'),('read_status.py','read_status.py'),
        ('reclose_r8_predeploy.py','reclose_r9_predeploy.py')):
        (BASE/target).write_text((OLD/source).read_text(encoding='utf-8').replace('R8','R9').replace('r8','r9'),encoding='utf-8')
    (TASK/'r9_orchestrator.py').write_text((TASK/'r8_orchestrator.py').read_text(encoding='utf-8').replace('R8','R9').replace('r8','r9'),encoding='utf-8')
    print(json.dumps(dict(status='R9_COPY_CREATED',source=str(OLD),destination=str(TASK),sealed_R8_modified=False)))

if __name__=='__main__':main()
