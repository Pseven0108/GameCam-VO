"""Reuse the proven release/receiver launcher with independent R10 names."""
from pathlib import Path
import json

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129'
TASK=BASE/'repo/experiments/TASK011E'

if __name__=='__main__':
    for name in ('deploy_r9.py','launch_r9.py','start_r9_receiver.py','read_status.py',
                 'check_progress.py','run_cpu_tests.py','handover_visualization.py','verify_visualization.py',
                 'capture_continuation_evidence.py','reclose_r9_predeploy.py'):
        target=BASE/name.replace('r9','r10')
        if target.exists():raise FileExistsError(target)
        text=(OLD/name).read_text(encoding='utf-8').replace('R9','R10').replace('r9','r10')
        if name=='reclose_r9_predeploy.py':
            text=text.replace('"native_driver.py", "graphagg_observer.py", "test_graphagg_observer.py",',
                '"observer_fields.py", "test_observer_fields.py", "collect_snapshots.py",\n        "native_driver.py", "graphagg_observer.py", "test_graphagg_observer.py",')
        target.write_text(text,encoding='utf-8')
    orch=TASK/'r10_orchestrator.py'
    if orch.exists():raise FileExistsError(orch)
    orch.write_text((TASK/'r9_orchestrator.py').read_text(encoding='utf-8').replace('R9','R10').replace('r9','r10'),encoding='utf-8')
    print(json.dumps(dict(status='R10_LAUNCHERS_PREPARED',model_started=False)))
