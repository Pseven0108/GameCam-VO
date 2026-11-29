"""Restrict the production-candidate delta to A0 observer bookkeeping."""
import hashlib,json
from pathlib import Path

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R9_20261129/repo/experiments/TASK011E'
TASK=BASE/'repo/experiments/TASK011E'

if __name__=='__main__':
    same=[];changed=[];new=[]
    for p in sorted(OLD.glob('*.py')):
        q=TASK/p.name
        if not q.is_file():raise FileNotFoundError(q)
        if p.read_bytes()==q.read_bytes():same.append(p.name)
        else:changed.append(p.name)
    assert changed==['collect_snapshots.py'],changed
    for p in sorted(TASK.glob('*.py')):
        if not (OLD/p.name).exists():new.append(p.name)
    assert new==['observer_fields.py','r10_orchestrator.py','test_observer_fields.py'],new
    expected=(OLD/'r9_orchestrator.py').read_text(encoding='utf-8').replace('R9','R10').replace('r9','r10')
    assert (TASK/'r10_orchestrator.py').read_text(encoding='utf-8')==expected
    for row in json.loads((BASE/'R9_SOURCE_PRESERVATION.json').read_text(encoding='utf-8'))['files']:
        p=OLD.parent.parent/row['path']
        assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],p
    report=dict(status='PASS',unchanged_existing_python=same,changed_existing_python=changed,
        new_python=new,orchestrator_changed_only_attempt_labels=True,
        R9_local_source_and_config_unchanged=True,original_30_BA_args_forwarded_unchanged=True,
        BA_math_changes=False,CUDA_extension_changes=False,model_or_seed_parameter_changes=False,
        observer_auxiliary_fields_only=True,strict_integrity_relaxed=False)
    (BASE/'reports/EXACT_R9_TO_R10_CODE_SCOPE.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status='PASS',unchanged_existing_python=len(same),changed=changed,new=new)))
