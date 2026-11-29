import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run_wsl import command

POLICY="expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128"
cmd=command(HERE.name+"/gpu_probe_bounded.py",["--id","bounded_native_001","--cycles","4"])
cmd=[("PYTORCH_CUDA_ALLOC_CONF="+POLICY) if x.startswith("PYTORCH_CUDA_ALLOC_CONF=") else x for x in cmd]
with (HERE/"diagnostics/bounded_native_001.log").open("x",encoding="utf-8") as f:
    p=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
out=HERE/"diagnostics/bounded_native_001/RESULT.json"
if out.exists():
    r=json.loads(out.read_text(encoding="utf-8"));print(json.dumps({k:v for k,v in r.items() if k not in {"cycles","traceback"}},indent=2))
raise SystemExit(p.returncode)
