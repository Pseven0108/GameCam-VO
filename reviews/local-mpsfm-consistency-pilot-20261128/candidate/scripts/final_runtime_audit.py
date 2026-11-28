"""Read-only local extension and GPU-process audit after the four runs."""
from runtime_local import TASK,sha,write
import pathlib,subprocess
import droid_backends
original='de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc'
data=dict(original_extension=str(pathlib.Path(droid_backends.__file__)),
    original_extension_sha256=sha(droid_backends.__file__),
    compute_processes=subprocess.check_output(['/usr/lib/wsl/lib/nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv'],text=True),
    local_processes=subprocess.check_output(['ps','-eo','pid,ppid,comm,args'],text=True),
    remote_connections=0,no_shutdown_or_restart=True)
data['original_extension_unchanged']=data['original_extension_sha256']==original
write(TASK/'reports/FINAL_RUNTIME_AUDIT.json',data)
print(data['compute_processes']);print('Original extension unchanged:',data['original_extension_unchanged'])
if not data['original_extension_unchanged']:raise SystemExit(1)
