"""One new local tracker process; existing scores/outputs are never recomputed."""
from pathlib import Path
import json
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
arm='A5_HI_GRID_SHIFT_JDSA'
log=TASK/'reports/RUN_A5_HI_GRID_SHIFT_JDSA_001.log'
if log.exists() or (TASK/'outputs'/f'{arm}_001').exists():raise RuntimeError('Existing attempt; automatic retry is not allowed')
command=[sys.executable,'-X','utf8','-B',str(TASK/'scripts/run_wsl.py'),'run_arm.py','--arm',arm,'--freeze','RUN_INPUT_FREEZE.json']
with log.open('x') as f:
    result=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT)
(TASK/'reports/LAUNCH_RECEIPT.json').open('x').write(json.dumps(dict(exit_code=result.returncode,
    arm=arm,attempt='001',new_tracker_executions=1,command=command,remote_connections=0),indent=2)+'\n')
print('NEW_ARM_EXIT',result.returncode,flush=True)
raise SystemExit(result.returncode)
