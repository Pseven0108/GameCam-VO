"""Score only sealed D0/D1 CPU scale outputs against locked development GT."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import numpy as np
import importlib.util

ROOT = Path(r"D:\aaa\GameCam-VO-CAUSAL-D0-PROBE-20261201-RECOVERY-003")
PHASE1 = Path(r"D:\aaa\GameCam-VO-CAUSAL-FIXED-SCALE-20261130")
R3 = Path(r"D:\aaa\GameCam-VO-ONLINE-LOCAL-SCALE-20261130-R3")
ANALYSIS = ROOT / "analysis_cpu"
OUT = ANALYSIS / "outputs"
SCORE_OUT = ANALYSIS / "score_v2"


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")


def save_csv(path, rows):
    if not rows: raise RuntimeError("Refusing to write empty CSV: "+str(path))
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with Path(path).open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)


def load_npz(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}


def load_eval():
    p=PHASE1/"reference_sources"/"evaluation.py"
    spec=importlib.util.spec_from_file_location("sealed_viper_evaluation",p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


def metrics(evaluator, poses, truth, ids):
    result,_=evaluator.evaluate(np.asarray(poses,dtype=float),np.asarray(truth,dtype=float),np.asarray(ids,dtype=int))
    result["frame_count"]=int(len(ids))
    for offset in (1,15,60):
        r=evaluator.rpe(poses[:,:3,3],poses[:,:3,:3],truth[:,:3,3],truth[:,:3,:3],ids,offset)
        result[f"raw_rpe{offset}_pairs"]=r["pairs"]
        result[f"raw_rpe{offset}_translation_rmse"]=r["translation_rmse"]
        result[f"raw_rpe{offset}_rotation_rmse_deg"]=r["rotation_rmse_deg"]
    pred_delta=poses[-1,:3,3]-poses[0,:3,3]
    gt_delta=truth[-1,:3,3]-truth[0,:3,3]
    pn=float(np.linalg.norm(pred_delta));gn=float(np.linalg.norm(gt_delta))
    result["endpoint_displacement_ratio"]=pn/gn if gn>1e-12 else None
    if pn>1e-12 and gn>1e-12:
        cos=float(np.clip(np.dot(pred_delta,gt_delta)/(pn*gn),-1.,1.))
        result["endpoint_direction_error_deg"]=float(np.degrees(np.arccos(cos)))
    else:
        result["endpoint_direction_error_deg"]=None
    result["absolute_log_path_error"]=float(abs(np.log(result["raw_path_ratio"])))
    return result


def adjacent_keyframe_rpe(poses,truth,ids):
    """Raw-scale relative pose error on adjacent retained KFs, regardless of RGB gap."""
    poses=np.asarray(poses,dtype=float);truth=np.asarray(truth,dtype=float);ids=np.asarray(ids,dtype=int)
    if poses.shape!=truth.shape or poses.shape!=(len(ids),4,4) or len(ids)<2:
        raise ValueError("Adjacent-KF RPE needs at least two aligned 4x4 poses")
    if np.any(np.diff(ids)<=0):
        raise ValueError("Adjacent-KF RGB IDs must increase strictly")
    er=poses[:-1,:3,:3]; gr=truth[:-1,:3,:3]
    et=er.transpose(0,2,1)@(poses[1:,:3,3]-poses[:-1,:3,3])[:,:,None]
    gt=gr.transpose(0,2,1)@(truth[1:,:3,3]-truth[:-1,:3,3])[:,:,None]
    e_rel=er.transpose(0,2,1)@poses[1:,:3,:3]
    g_rel=gr.transpose(0,2,1)@truth[1:,:3,:3]
    from scipy.spatial.transform import Rotation
    angle=np.degrees(Rotation.from_matrix(g_rel.transpose(0,2,1)@e_rel).magnitude())
    return dict(adjacent_kf_pairs=int(len(ids)-1),
        adjacent_kf_translation_rmse=float(np.sqrt(np.mean(np.sum((et[:,:,0]-gt[:,:,0])**2,axis=1)))),
        adjacent_kf_rotation_rmse_deg=float(np.sqrt(np.mean(angle**2))),
        median_adjacent_kf_rgb_gap=float(np.median(np.diff(ids))))


def main():
    if (SCORE_OUT/"SCORING_COMPLETE.json").exists():
        raise RuntimeError("Scoring already sealed")
    SCORE_OUT.mkdir(parents=True,exist_ok=True)
    seal=read(ANALYSIS/"SCALE_OUTPUTS_SEAL.json")
    if seal.get("status")!="SEALED_PRE_GT" or seal.get("all_GT_read") is not False:
        raise RuntimeError("Scale output seal is missing or invalid")
    if sha(ROOT/"RUN_STATUS.json")!=seal["d0_run_status_sha256"]:
        raise RuntimeError("D0 run status changed after scale seal")
    if sha(ROOT/"PROTOCOL.json")!=seal["d0_protocol_sha256"]:
        raise RuntimeError("D0 protocol changed after scale seal")
    if sha(PHASE1/"PROTOCOL.json")!=seal["phase1_protocol_sha256"]:
        raise RuntimeError("Scale protocol changed after seal")
    for row in seal["output_files"]:
        p=ANALYSIS/row["path"]
        if p.stat().st_size!=row["bytes"] or sha(p)!=row["sha256"]:
            raise RuntimeError("Sealed scale output changed: "+str(p))
    start=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),
               scale_outputs_seal_sha256=sha(ANALYSIS/"SCALE_OUTPUTS_SEAL.json"),
               parameters_frozen_before_GT=True,GT_access="independent CPU scorer only",
               GPU_runs=0,remote_connections=0)
    write(SCORE_OUT/"GT_SCORING_START.json",start)
    protocol=read(ROOT/"PROTOCOL.json")
    evaluator=load_eval()
    final_rows=[]; online_rows=[]; paired_rows=[]; deltas=[]; keyframe_rows=[]; gt_files=[]
    methods=["RAW","CAUSAL_RAW_MEDIAN","CAUSAL_DAMPED_GATED_INIT_MAD",
             "CAUSAL_DAMPED_GATED_INIT_MAD_HALF","CAUSAL_CLEAN_LATEST_MEDIAN","OFFLINE_GLOBAL_SCALE"]
    for w in protocol["windows"]:
        name=w["window"];environment=w["environment"];outdir=OUT/name
        gt_path=Path(w["data"])/"offline_gt.npz"
        if not gt_path.is_file():raise FileNotFoundError("Missing locked GT: "+str(gt_path))
        gt=load_npz(gt_path)
        need={"gt_c2w","rgb_ids","camera_ids"}
        if not need.issubset(gt):raise RuntimeError("GT lacks required identity fields: "+name)
        truth=np.asarray(gt["gt_c2w"],dtype=float);rgb_ids=np.asarray(gt["rgb_ids"],dtype=int)
        camera_ids=np.asarray(gt["camera_ids"],dtype=int)
        if truth.shape!=(64,4,4) or rgb_ids.shape!=(64,) or camera_ids.shape!=(64,):
            raise RuntimeError("GT/identity must cover exactly 64 frames: "+name)
        if not np.array_equal(np.diff(rgb_ids),np.ones(63,dtype=int)):
            raise RuntimeError("GT RGB IDs are not contiguous: "+name)
        if not np.array_equal(camera_ids,rgb_ids-1):
            raise RuntimeError("RGB/Camera ID mapping mismatch: "+name)
        gt_files.append(dict(window=name,path=str(gt_path),bytes=gt_path.stat().st_size,sha256=sha(gt_path),
                             rgb_id_first=int(rgb_ids[0]),rgb_id_last=int(rgb_ids[-1]),
                             camera_id_first=int(camera_ids[0]),camera_id_last=int(camera_ids[-1])))
        local_ids=np.arange(64,dtype=int)
        arm_full={}
        for arm in ("D1","D0"):
            raw=load_npz(outdir/(arm+"_RAW_final64.npz"))
            if not np.array_equal(raw["rgb_ids"].astype(int),rgb_ids):
                raise RuntimeError("RGB IDs do not match prediction output: "+arm+" "+name)
            for method in methods:
                record=load_npz(outdir/(arm+"_"+method+"_final64.npz"))
                if not np.array_equal(record["rgb_ids"].astype(int),rgb_ids):
                    raise RuntimeError("Candidate changed RGB identity")
                poses=record["c2w"].astype(float)
                if poses.shape!=(64,4,4):raise RuntimeError("Candidate lacks full 64-frame coverage")
                m=metrics(evaluator,poses,truth,local_ids)
                row=dict(window=name,environment=environment,arm=arm,method=method,
                         scale=float(record["scale"]),stage="FINAL64_UNIFORM_SCALE",
                         units="VIPER game-coordinate units; not metres",**m)
                final_rows.append(row);arm_full[(arm,method)]=row
            raw_row=arm_full[(arm,"RAW")]
            for method in methods[1:]:
                r=arm_full[(arm,method)]
                if abs(r["ate_sim3_rmse"]-raw_row["ate_sim3_rmse"])>1e-8*max(1.,raw_row["ate_sim3_rmse"]):
                    raise RuntimeError("Uniform scale unexpectedly changed Sim3 shape ATE")
                if abs(r["raw_rpe1_rotation_rmse_deg"]-raw_row["raw_rpe1_rotation_rmse_deg"])>1e-10:
                    raise RuntimeError("Uniform scale changed rotation RPE")
            # Online keyframe metrics for raw and each causal filter.
            for method in ("RAW","CAUSAL_RAW_MEDIAN","CAUSAL_DAMPED_GATED_INIT_MAD","CAUSAL_DAMPED_GATED_INIT_MAD_HALF","CAUSAL_CLEAN_LATEST_MEDIAN"):
                online=load_npz(outdir/(arm+"_"+method+"_online.npz"))
                ts=online["timestamps"].astype(int)
                if len(ts)<2 or np.any(ts<0) or np.any(ts>=64) or np.any(np.diff(ts)<=0):
                    raise RuntimeError("Invalid online KF timestamps")
                if online["c2w"].shape!=(len(ts),4,4):raise RuntimeError("Online pose/ID count mismatch")
                m=metrics(evaluator,online["c2w"].astype(float),truth[ts],ts)
                m.update(adjacent_keyframe_rpe(online["c2w"],truth[ts],ts))
                online_rows.append(dict(window=name,environment=environment,arm=arm,method=method,
                    stage="CAUSAL_ONLINE_KEYFRAMES",points=len(ts),coverage=len(ts)/64,
                    delayed_points=int(np.sum(online["emitted_at"]>online["raw_emitted_at"])),
                    max_added_latency=int(np.max(online["emitted_at"]-online["raw_emitted_at"])) if len(ts) else 0,
                    units="VIPER game-coordinate units; not metres",**m))
        # Paired online comparisons: D0 and D1 are evaluated on exactly the same KFs.
        for method in ("RAW","CAUSAL_RAW_MEDIAN","CAUSAL_DAMPED_GATED_INIT_MAD","CAUSAL_DAMPED_GATED_INIT_MAD_HALF","CAUSAL_CLEAN_LATEST_MEDIAN"):
            a=load_npz(outdir/("D1_"+method+"_online.npz"))
            b=load_npz(outdir/("D0_"+method+"_online.npz"))
            common=np.asarray(sorted(set(a["timestamps"].astype(int)) & set(b["timestamps"].astype(int))),dtype=int)
            if len(common)<2:raise RuntimeError("No paired common online KFs: "+name+" "+method)
            for arm,rec in (("D1",a),("D0",b)):
                lookup={int(t):i for i,t in enumerate(rec["timestamps"])}
                idx=[lookup[int(t)] for t in common]
                m=metrics(evaluator,rec["c2w"][idx].astype(float),truth[common],common)
                m.update(adjacent_keyframe_rpe(rec["c2w"][idx],truth[common],common))
                paired_rows.append(dict(window=name,environment=environment,method=method,arm=arm,
                    common_keyframes=len(common),common_timestamps=";".join(map(str,common.tolist())),
                    stage="PAIRED_COMMON_CAUSAL_ONLINE_KEYFRAMES",
                    units="VIPER game-coordinate units; not metres",**m))
        # D0 minus D1 deltas on uniform full-trajectory outputs.
        for method in methods:
            d1=arm_full[("D1",method)];d0=arm_full[("D0",method)]
            deltas.append(dict(window=name,environment=environment,method=method,
                D1_keyframes=read_json_keyframes(name,"D1"),
                D0_keyframes=read_json_keyframes(name,"D0"),
                D0_minus_D1_ate_sim3=d0["ate_sim3_rmse"]-d1["ate_sim3_rmse"],
                D0_minus_D1_ate_se3=d0["ate_se3_rmse"]-d1["ate_se3_rmse"],
                D0_minus_D1_raw_rpe1_translation=d0["raw_rpe1_translation_rmse"]-d1["raw_rpe1_translation_rmse"],
                D0_minus_D1_raw_rpe1_rotation_deg=d0["raw_rpe1_rotation_rmse_deg"]-d1["raw_rpe1_rotation_rmse_deg"],
                D0_minus_D1_abs_log_path_error=d0["absolute_log_path_error"]-d1["absolute_log_path_error"],
                D0_scale=d0["scale"],D1_scale=d1["scale"]))
        for arm in ("D1","D0"):
            record=read(outdir/(arm+"_CAUSAL_DAMPED_GATED_INIT_MAD_summary.json"))
            raw=read(outdir/(arm+"_CAUSAL_RAW_MEDIAN_summary.json"))
            half=read(outdir/(arm+"_CAUSAL_DAMPED_GATED_INIT_MAD_HALF_summary.json"))
            keyframe_rows.append(dict(window=name,environment=environment,arm=arm,
                keyframes=read_json_keyframes(name,arm),
                raw_terminal_scale=raw["terminal_scale"],damped_init_mad_terminal_scale=record["terminal_scale"],
                half_gate_terminal_scale=half["terminal_scale"],damped_status=record["status"],
                half_gate_status=half["status"],half_unavailable_holds=half["half_unavailable_holds"],
                half_disagreement_holds=half["half_disagreement_holds"]))
    save_csv(SCORE_OUT/"FINAL64_METRICS.csv",final_rows)
    save_csv(SCORE_OUT/"ONLINE_KEYFRAME_METRICS.csv",online_rows)
    save_csv(SCORE_OUT/"ONLINE_PAIRED_METRICS.csv",paired_rows)
    save_csv(SCORE_OUT/"D0_MINUS_D1_DELTAS.csv",deltas)
    save_csv(SCORE_OUT/"KEYFRAME_AND_SCALE_STATUS.csv",keyframe_rows)
    write(SCORE_OUT/"GT_INPUT_LOCK.json",dict(files=gt_files,only_four_development_windows=True,
         read_after_scale_seal_sha256=sha(ANALYSIS/"SCALE_OUTPUTS_SEAL.json"),
         parameters_frozen_before_GT=True,scorer_only_GT_access=True,
         scorer_sha256=sha(Path(__file__)),
         evaluator_path=str(PHASE1/"reference_sources"/"evaluation.py"),
         evaluator_sha256=sha(PHASE1/"reference_sources"/"evaluation.py")))
    complete=dict(status="COMPLETE_CPU_GT_SCORING",windows=4,arms=2,full_trajectory_points_per_arm=64,
        new_GPU_runs=0,remote_connections=0,parameters_changed_after_GT=False,
        scale_outputs_seal_sha256=sha(ANALYSIS/"SCALE_OUTPUTS_SEAL.json"),
        gt_files=len(gt_files),full64_metric_rows=len(final_rows),paired_online_metric_rows=len(paired_rows),
        units="VIPER game-coordinate units; no physical metres claim",
        interpretation="Development-window diagnostic only; four windows, one seed; not cross-scene or multi-seed generalization.")
    write(SCORE_OUT/"SCORING_COMPLETE.json",complete)
    print(json.dumps(complete,ensure_ascii=False,indent=2))


def read_json_keyframes(window,arm):
    """Read accepted native keyframe counts; never infer them from full-frame exports."""
    if arm=="D0":
        base=ROOT/"outputs"
        expected_arm="E1_D0_FRONTEND_MAIN_LOOP"
    elif arm=="D1":
        base=R3/"outputs"
        expected_arm="BASE"
    else:
        raise ValueError("Unknown arm: "+str(arm))
    matches=[]
    for p in base.iterdir():
        f=p/"COMPLETE.json"
        if not f.is_file():
            continue
        with f.open(encoding="utf-8-sig") as stream:
            record=json.load(stream)
        if record.get("window")==window and record.get("arm")==expected_arm:
            if record.get("status")!="COMPLETE" or int(record.get("frames",-1))!=64:
                raise RuntimeError("Incomplete native run record: "+str(f))
            count=int(record.get("keyframes",0))
            if count<1 or count>64:
                raise RuntimeError("Invalid native keyframe count: "+str(f))
            matches.append((f,count))
    if len(matches)!=1:
        raise RuntimeError("Expected exactly one complete KF record for "+arm+" "+window+
                           "; found "+str(len(matches)))
    return matches[0][1]


if __name__=="__main__":
    main()
