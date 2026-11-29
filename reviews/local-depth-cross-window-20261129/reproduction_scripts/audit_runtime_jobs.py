"""Account for all six prior-cache jobs and36 Tracker jobs without using CUDA."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"
p=json.loads((TASK/"configs/PROTOCOL.json").read_text(encoding="utf-8"))
rows=[]
for folder in sorted((TASK/"reports/diagnostics").iterdir()):
    if not folder.is_dir():continue
    r=json.loads((folder/"RECEIPT.json").read_text(encoding="utf-8"))
    assert r["status"]=="COMPLETE" and r["allocator"]==p["allocator"] and r["fraction"]==.8
    before=set((folder/"DMESG_BEFORE.txt").read_text(encoding="utf-8").splitlines())
    added=[s for s in (folder/"DMESG_AFTER.txt").read_text(encoding="utf-8").splitlines() if "dxgkio_make_resident: Ioctl failed: -12" in s and s not in before]
    rows.append(dict(job=r["job"],mode=r["mode"],status=r["status"],new_residency_warnings=len(added),allocator=r["allocator"],fraction=.8))
assert len(rows)==42 and sum(x["mode"]=="track" for x in rows)==36
record=dict(total_jobs=42,cache_jobs=6,tracker_jobs=36,all_complete=True,uniform_policy=True,
            new_residency_warnings=sum(r["new_residency_warnings"] for r in rows),jobs=rows)
with (TASK/"reports/RUNTIME_JOB_AUDIT.json").open("x",encoding="utf-8") as f:json.dump(record,f,indent=2)
print(json.dumps({k:v for k,v in record.items() if k!="jobs"}))
