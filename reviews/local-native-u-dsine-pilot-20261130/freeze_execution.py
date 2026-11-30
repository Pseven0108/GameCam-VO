"""Freeze scientific execution before normal inference and trajectory runs."""
from dsine_utils import *
assert read(ROOT/'results/CPU_TESTS.json')['status']=='PASS'
assert not (ROOT/'EXECUTION_CODE_LOCK.json').exists()
files=[ROOT/f for f in ['dsine_utils.py','run_wsl.py','infer_normals.py','test_cpu.py','preflight_native.py','run_experiment.py','wait_local_gpu.py']]
files+=list((ROOT/'candidate').rglob('*.py'))
write(ROOT/'EXECUTION_CODE_LOCK.json',dict(protocol_sha256=sha(ROOT/'PROTOCOL.json'),files=[dict(path=f.relative_to(ROOT).as_posix(),sha256=sha(f)) for f in sorted(files)]))
verify_lock(execution=True)
print('EXECUTION_FROZEN',len(files),flush=True)
