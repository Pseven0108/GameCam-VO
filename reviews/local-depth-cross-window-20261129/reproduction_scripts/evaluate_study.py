"""Offline paired analysis: seeds within windows, windows as scene-level units."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
from scipy.stats import t
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"
sys.path.insert(0,str(TASK/"src"))
from evaluation import evaluate


def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def put(p,v):
    with p.open("x",encoding="utf-8") as f:json.dump(v,f,ensure_ascii=False,indent=2,allow_nan=False)


def csvout(p,rows):
    if not rows:return
    with p.open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)


def main():
    protocol=json.loads((TASK/"configs/PROTOCOL.json").read_text())
    finish=json.loads((TASK/"reports/SCHEDULE_COMPLETE.json").read_text())
    assert finish["attempted"]==36 and len(finish["runs"])==36
    out=TASK/"evaluation/final";out.mkdir(exist_ok=False)
    rows=[];status=[];stages=[];segments=[];keyframes={};arrays={};rng=[];diagnostics=[];configs={}
    known={r["run_id"]:r for r in finish["runs"]}
    for spec in protocol["schedule"]:
        rid=spec["run_id"];folder=TASK/"outputs"/rid;terminal=known[rid]
        result=dict(**spec,execution_status=terminal["status"],scoring_status="NOT_APPLICABLE",frames_scored=0)
        if terminal["status"]!="COMPLETE":status.append(result);continue
        receipt=json.loads((folder/"COMPLETE.json").read_text())
        if sha(folder/"trajectory.npz")!=receipt["trajectory_sha256"]:raise RuntimeError("Trajectory hash drift")
        with np.load(TASK/"data"/spec["window"]/"offline_gt.npz",allow_pickle=False) as z:truth=z["gt_c2w"].astype(np.float64);ids=z["rgb_ids"].copy()
        with np.load(folder/"trajectory.npz",allow_pickle=False) as z:
            np.testing.assert_array_equal(z["rgb_ids"],ids);pred=z["c2w"].astype(np.float64)
        if pred.shape!=(64,4,4) or not np.isfinite(pred).all():raise RuntimeError("Invalid full pose output")
        try:metrics,arr=evaluate(pred,truth,ids)
        except ValueError as e:
            result.update(scoring_status="UNSCORABLE",reason=str(e));status.append(result);continue
        metrics["raw_scale_log_error"]=abs(math.log(metrics["raw_path_ratio"]))
        result.update(scoring_status="SCORED",frames_scored=64);status.append(result)
        arrays[rid]=arr;np.savez_compressed(out/(rid+"_aligned.npz"),rgb_ids=ids,**arr)
        with np.load(folder/"keyframe_state.npz",allow_pickle=False) as z:
            ts=z["timestamps"];np.testing.assert_array_equal(ts,ts.round());keyframes[rid]=(ids[0]+ts.astype(int)).tolist()
        events=[json.loads(x) for x in (folder/"BA_CALLS.jsonl").read_text().splitlines() if x.strip()]
        required={"INITIALIZATION","FRONTEND_MAIN_LOOP_LOCAL_BA","FINAL_GLOBAL_BA","TRAJECTORY_FILLER"}
        if not required.issubset({x["stage"] for x in events}):raise RuntimeError("Missing preserved native stage")
        if any((x["strength_active"] or x["jdsa_active"]) and x["stage"]!="FRONTEND_MAIN_LOOP_LOCAL_BA" for x in events):raise RuntimeError("Candidate phase escape")
        weight=sum(x["strength_active"] for x in events);aux=sum(x["jdsa_active"] for x in events)
        if bool(weight)!=(spec["arm"] in {"A5","A5_HI_GRID_JDSA"}) or bool(aux)!=(spec["arm"] in {"SPLAT_JDSA","A5_HI_GRID_JDSA"}):raise RuntimeError("Candidate arm activation mismatch")
        stages.append(dict(run_id=rid,window=spec["window"],arm=spec["arm"],seed=spec["seed"],calls=len(events),strength_calls=weight,jdsa_calls=aux,phase_isolation=True))
        for p in (folder/"module_evidence").glob("jdsa_*.npz"):
            with np.load(p,allow_pickle=False) as z:
                accepted=z["accepted"].astype(bool)
                if not np.isfinite(z["disparity_after"]).all():raise RuntimeError("Nonfinite auxiliary proposal")
                if (z["disparity_after"][accepted]<1e-5).any():raise RuntimeError("Accepted proposal below floor")
                np.testing.assert_array_equal(z["disparity_before"][~accepted],z["disparity_after"][~accepted])
        seed=json.loads((folder/"SEED_RECEIPT.json").read_text());rng.append(dict(run_id=rid,window=spec["window"],**seed))
        if seed["seed"]!=spec["seed"] or not seed["cudnn_deterministic"] or seed["cudnn_benchmark"]:raise RuntimeError("Seed or numerical flag changed")
        import yaml
        cfg=yaml.safe_load((folder/"native_config.yaml").read_text());cfg["data"]["output"]="NORMALIZED";cfg["setup_seed"]="PAIRED"
        if spec["window"] in configs and configs[spec["window"]]!=cfg:raise RuntimeError("Within-window config drift")
        configs[spec["window"]]=cfg
        diag=TASK/"reports/diagnostics"/rid
        obs=json.loads((diag/"RECEIPT.json").read_text())
        if obs["allocator"]!=protocol["allocator"] or obs["fraction"]!=.8:raise RuntimeError("Nonuniform runtime policy")
        before=set((diag/"DMESG_BEFORE.txt").read_text().splitlines());after=(diag/"DMESG_AFTER.txt").read_text().splitlines()
        residency=[x for x in after if "dxgkio_make_resident: Ioctl failed: -12" in x and x not in before]
        diagnostics.append(dict(run_id=rid,allocator=obs["allocator"],fraction=obs["fraction"],new_residency_warnings=len(residency),
                                peak_allocated_GiB=receipt["peak_allocated_bytes"]/1024**3,peak_allocator_reserved_GiB=receipt["peak_reserved_bytes"]/1024**3))
        for off in [16,32]:
            for i in range(64-off):
                g=float(np.linalg.norm(truth[i+off,:3,3]-truth[i,:3,3]));p=float(np.linalg.norm(pred[i+off,:3,3]-pred[i,:3,3]))
                segments.append(dict(run_id=rid,window=spec["window"],arm=spec["arm"],seed=spec["seed"],offset=off,
                    rgb_start=int(ids[i]),rgb_end=int(ids[i+off]),gt_displacement=g,estimated_raw_displacement=p,
                    raw_displacement_ratio=p/g if g>1e-8 else None,valid_gt_motion=g>1e-8))
        rows.append(dict(**spec,frames=64,keyframes=receipt["keyframes"],runtime_seconds=receipt["seconds"],
                         peak_allocated_GiB=receipt["peak_allocated_bytes"]/1024**3,peak_allocator_reserved_GiB=receipt["peak_reserved_bytes"]/1024**3,
                         negative_pixel_visits=sum(x["negative_before_clamp"] for x in events),floor_pixel_visits=sum(x["clamp_below_1e5"] for x in events),**metrics))
    for w in protocol["windows"]:
        for s in protocol["seeds"]:
            block=[x for x in rng if x["window"]==w["window"] and x["seed"]==s]
            for key in ["python_state_sha256","numpy_state_sha256","torch_cpu_state_sha256","torch_cuda_state_sha256"]:
                if block and any(x[key]!=block[0][key] for x in block):raise RuntimeError("Unpaired initial RNG states")
    by={(r["window"],r["seed"],r["arm"]):r for r in rows};pairs=[];summary=[];arm_summary=[]
    for w in protocol["windows"]:
        for arm in protocol["arms"]:
            group=[r for r in rows if r["window"]==w["window"] and r["arm"]==arm]
            if group:
                record=dict(window=w["window"],environment=w["environment"],arm=arm,n_scored=len(group),n_planned=3)
                for key in ["ate_sim3_rmse","ate_se3_rmse","ate_sim3_percent_gt_path","raw_path_ratio","raw_scale_log_error","rpe1_translation_rmse","rpe15_translation_rmse","rpe15_rotation_rmse_deg","runtime_seconds","keyframes"]:
                    values=np.array([r[key] for r in group],dtype=float)
                    record[key+"_mean"]=float(values.mean());record[key+"_sd"]=float(values.std(ddof=1)) if len(values)>1 else None
                arm_summary.append(record)
        for candidate,reference in protocol["pairs"]:
            block=[]
            for s in protocol["seeds"]:
                if (w["window"],s,candidate) not in by or (w["window"],s,reference) not in by:continue
                a,b=by[w["window"],s,candidate],by[w["window"],s,reference]
                ka,kb=set(keyframes[a["run_id"]]),set(keyframes[b["run_id"]])
                row=dict(window=w["window"],environment=w["environment"],seed=s,candidate=candidate,reference=reference,
                    delta_sim3=a["ate_sim3_rmse"]-b["ate_sim3_rmse"],percent_sim3=100*(a["ate_sim3_rmse"]/b["ate_sim3_rmse"]-1) if b["ate_sim3_rmse"]>0 else None,
                    delta_normalized_sim3=a["ate_sim3_percent_gt_path"]-b["ate_sim3_percent_gt_path"],
                    delta_se3=a["ate_se3_rmse"]-b["ate_se3_rmse"],delta_scale_log_error=a["raw_scale_log_error"]-b["raw_scale_log_error"],
                    delta_rpe15_translation=a["rpe15_translation_rmse"]-b["rpe15_translation_rmse"],
                    candidate_keyframes=a["keyframes"],reference_keyframes=b["keyframes"],keyframe_jaccard=len(ka&kb)/len(ka|kb))
                block.append(row);pairs.append(row)
            if block:
                record=dict(window=w["window"],environment=w["environment"],candidate=candidate,reference=reference,n_paired=len(block),
                            shape_wins=sum(x["delta_sim3"]<0 for x in block))
                for key in ["delta_sim3","percent_sim3","delta_normalized_sim3","delta_se3","delta_scale_log_error","delta_rpe15_translation"]:
                    values=[x[key] for x in block if x[key] is not None];record["mean_"+key]=float(np.mean(values)) if values else None
                record["descriptive_shape_scale_screen"]=bool(len(block)==3 and record["shape_wins"]>=2 and record["mean_delta_sim3"]<0 and record["mean_delta_se3"]<=0 and record["mean_delta_scale_log_error"]<=0)
                summary.append(record)
    scene=[]
    for candidate,reference in protocol["pairs"]:
        group=[r for r in summary if r["candidate"]==candidate and r["n_paired"]==3]
        if group:
            values=np.asarray([r["mean_delta_normalized_sim3"] for r in group]);n=len(values)
            half=float(t.ppf(.975,n-1)*values.std(ddof=1)/math.sqrt(n)) if n>1 else None
            scene.append(dict(candidate=candidate,reference=reference,n_complete_windows=n,
                window_units=[r["window"] for r in group],mean_window_delta_normalized_sim3=float(values.mean()),
                t95_low=float(values.mean()-half) if half is not None else None,t95_high=float(values.mean()+half) if half is not None else None,
                favorable_windows=sum(r["mean_delta_sim3"]<0 for r in group),
                all_three_metric_screen_windows=sum(r["descriptive_shape_scale_screen"] for r in group),
                caveat="Three selected Train environments are a small exploratory set; seeds are not independent scenes; no universal or metric-metre claim"))
    protected=json.loads((TASK/"reports/PROTECTED_BEFORE.json").read_text())["files"]
    for entry in protected:
        p=Path(entry["path"].replace("D:\\","/mnt/d/").replace("D:/","/mnt/d/").replace("\\","/"))
        if p.stat().st_size!=entry["bytes"] or sha(p)!=entry["sha256"]:raise RuntimeError("Protected historical asset drift: "+str(p))
    put(TASK/"reports/PROTECTION_AFTER.json",dict(count=len(protected),all_unchanged=True))
    csvout(out/"ALL_36_CONDITION_STATUS.csv",status);csvout(out/"RUN_METRICS.csv",rows);csvout(out/"WINDOW_ARM_SUMMARY.csv",arm_summary)
    csvout(out/"PAIRED_SEED_COMPARISONS.csv",pairs);csvout(out/"WINDOW_PAIRED_SUMMARY.csv",summary);csvout(out/"RUNTIME_POLICY_CHECKS.csv",diagnostics)
    csvout(out/"BA_STAGE_CHECKS.csv",stages);csvout(out/"RAW_SEGMENT_DISPLACEMENTS.csv",segments)
    put(out/"KEYFRAME_IDS.json",keyframes);put(out/"SEED_RNG_RECORDS.json",rng)
    put(out/"RESULTS.json",dict(planned=36,attempted=36,complete=finish["success"],algorithm_failure=finish["algorithm_failure"],
        scored=len(rows),unscorable=sum(x["scoring_status"]=="UNSCORABLE" for x in status),rows=rows,window_comparisons=summary,
        scene_level=scene,uniform_runtime_policy=True,protected_files_unchanged=len(protected),automatic_retries=0,
        new_residency_warnings=sum(x["new_residency_warnings"] for x in diagnostics),no_automatic_baseline_promotion=True))
    if rows:
        fig,axes=plt.subplots(2,3,figsize=(15,8))
        colors=["#687887","#218c75","#3c76b9","#ce8a35"]
        for col,w in enumerate(protocol["windows"]):
            for line,key,label in [(0,"ate_sim3_percent_gt_path","Sim3 ATE / GT path (%)"),(1,"raw_path_ratio","Raw estimated / GT path")]:
                ax=axes[line,col]
                for i,arm in enumerate(protocol["arms"]):
                    values=[r[key] for r in rows if r["window"]==w["window"] and r["arm"]==arm]
                    if values:
                        ax.bar(i,np.mean(values),color=colors[i],alpha=.6)
                        ax.scatter(i+np.linspace(-.1,.1,len(values)),values,c=colors[i],edgecolor="black",linewidth=.4,zorder=3)
                ax.set_xticks(range(4),["Original","A5","Scale/shift","A5 + grid"],rotation=15)
                ax.set_ylabel(label);ax.set_title(w["environment"]+" / Train"+w["sequence"]);ax.grid(axis="y",alpha=.2)
                if line==1:ax.axhline(1,color="black",ls="--",lw=1)
        fig.suptitle("Frozen candidates: three new windows, seeds43/44/45\nUniform bounded native allocator; missing scores remain missing")
        fig.tight_layout();fig.savefig(out/"CROSS_WINDOW_COMPARISON.png",dpi=150);fig.savefig(out/"CROSS_WINDOW_COMPARISON.pdf");plt.close(fig)
    print(json.dumps(dict(planned=36,complete=finish["success"],scored=len(rows),protected=len(protected),scene_level=scene),ensure_ascii=False,indent=2))


if __name__=="__main__":main()
