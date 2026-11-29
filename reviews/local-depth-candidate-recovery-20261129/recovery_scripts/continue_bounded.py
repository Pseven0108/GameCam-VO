"""Resume the seven unfinished conditions with diagnosed cache-residency controls."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TASK=ROOT/"candidate"
sys.path.insert(0,str(HERE))
from resume_schedule import put,sha,validate_complete,planned_command

POLICY="expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128"


def bounded_command(row):
    cmd=planned_command(row)
    cmd=[("PYTORCH_CUDA_ALLOC_CONF="+POLICY) if x.startswith("PYTORCH_CUDA_ALLOC_CONF=") else x for x in cmd]
    return [x.replace(HERE.name+"/run_observed.py",HERE.name+"/run_bounded_observed.py") for x in cmd]


def prepare():
    old=json.loads((HERE/"ALLOCATOR_FIX_PROTOCOL.json").read_text(encoding="utf-8"))
    previous=json.loads((HERE/"reports/ALLOCATOR_FIX_SCHEDULE_FAILED.json").read_text(encoding="utf-8"))
    assert previous["run"]["run_id"]=="SPLAT_JDSA_seed44_001"
    assert len(previous["completed"])==1
    keep=old["keep_completed"]+previous["completed"]
    for row in keep:validate_complete(row)
    rows=[dict(r) for r in old["schedule"][1:]]
    rows[0].update(attempt="002",run_id="SPLAT_JDSA_seed44_002",replaces_failed_attempts=["SPLAT_JDSA_seed44_001"])
    put(HERE/"BOUNDED_RESUME_PROTOCOL.json",dict(
        authorization=old["authorization"],sealed_protocol_sha256=old["sealed_protocol_sha256"],
        keep_completed=keep,schedule=rows,additional_conditions=7,
        allocator_policy=POLICY,allocator_fraction=0.80,
        frozen_model_algorithm_inputs_unchanged=True,all_completed_outputs_reused=True,
        diagnosis="VMM mapping failure bypassed, but ordinary cache also exhausted WSL residency; _001 SPLAT failed with allocated4662MiB vs reserved7280MiB and new make_resident -12",
        failed_attempts_retained=["A5_HI_GRID_JDSA_seed44_001","A5_HI_GRID_JDSA_seed44_002","SPLAT_JDSA_seed44_001"],
        stop="Any new failure stops the entire seven-condition schedule; no automatic retries or skipping",
        interpretation="Algorithm settings remain identical. Seed43 uses expandable allocator; seed44 has one ordinary-cache and three bounded-cache runs; seed45 all bounded. Resource-policy heterogeneity is disclosed and prevents a strict uniform-runtime repeatability claim."))
    print("BOUNDED_NATIVE_POLICY_PREPARED")


def main():
    p=json.loads((HERE/"BOUNDED_RESUME_PROTOCOL.json").read_text(encoding="utf-8"))
    assert sha(TASK/"configs/PROTOCOL.json")==p["sealed_protocol_sha256"]
    test=json.loads((HERE/"reports/BOUNDED_POLICY_CPU_TESTS.json").read_text(encoding="utf-8"))
    assert test["successful"] and not test["cuda_initialized"]
    probe=json.loads((HERE/"diagnostics/bounded_native_001/RESULT.json").read_text(encoding="utf-8"))
    assert probe["status"]=="PASS" and probe["allocator"]==POLICY
    assert probe["peak_reserved"]<=0.80*probe["initial_memory_free_total"][1]
    for r in p["keep_completed"]:validate_complete(r)
    put(HERE/"reports/BOUNDED_SCHEDULER_START.json",dict(
        start=datetime.datetime.now().astimezone().isoformat(),protocol_sha256=sha(HERE/"BOUNDED_RESUME_PROTOCOL.json"),
        keep_completed=5,remaining=7,policy=POLICY,fraction=.80,authorization="Existing user requested diagnosis, correction, and continuation"))
    done=[]
    for row in p["schedule"]:
        log=HERE/"reports"/("RUN_"+row["run_id"]+".log")
        if log.exists() or (TASK/"outputs"/row["run_id"]).exists():raise RuntimeError("Attempt already exists")
        print("START_BOUNDED",row["sequence"],row["run_id"],flush=True)
        put(HERE/"reports"/f'BOUNDED_SLOT_{row["sequence"]:02d}_START.json',dict(run=row,time=datetime.datetime.now().astimezone().isoformat()))
        started=time.monotonic()
        with log.open("x",encoding="utf-8") as f:r=subprocess.run(bounded_command(row),stdout=f,stderr=subprocess.STDOUT)
        if r.returncode:
            put(HERE/"reports/BOUNDED_SCHEDULE_FAILED.json",dict(run=row,exit_code=r.returncode,completed=done,automatic_retries=0))
            print("STOP_BOUNDED_FAILURE",row["run_id"],flush=True);raise SystemExit(r.returncode)
        e=validate_complete(row)
        entry=dict(**row,wall_seconds=time.monotonic()-started,trajectory_sha256=e["trajectory_sha256"])
        done.append(entry)
        put(HERE/"reports"/f'BOUNDED_SLOT_{row["sequence"]:02d}_COMPLETE.json',entry)
        print("DONE_BOUNDED",len(done),"OF_7",row["run_id"],round(entry["wall_seconds"],2),flush=True)
    put(HERE/"reports/FINAL_SCHEDULE_COMPLETE.json",dict(status="ALL_12_CONDITIONS_COMPLETE",
        runs=p["keep_completed"]+done,successes=12,lifetime_attempts=15,preserved_failed_attempts=3,
        newly_completed_this_user_task=8,completed_before_task=4,automatic_retries=0,
        authorized_reexecutions=3,resource_policy_heterogeneity=p["interpretation"]))
    print("ALL_12_CONDITIONS_COMPLETE",flush=True)


if __name__=="__main__":prepare() if sys.argv[1:]==["prepare"] else main()
