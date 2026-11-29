"""Freeze three new candidate-validation windows without consulting model scores."""
import csv
import datetime
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parent
TASK=ROOT/"candidate"
PROJECT=ROOT.parent/"GameCam-VO"
PREVIOUS=ROOT.parent/"GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129"
POLICY="expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128"


def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def put(p,v):
    with Path(p).open("x",encoding="utf-8") as f:json.dump(v,f,ensure_ascii=False,indent=2,allow_nan=False)


def main():
    if TASK.exists():raise RuntimeError("Never overwrite an existing study")
    for name in ["scripts","configs","reports","outputs","data","cache","evaluation"]:(TASK/name).mkdir(parents=True,exist_ok=True)
    for name in ["src","tests"]:
        shutil.copytree(PREVIOUS/"candidate"/name,TASK/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    shutil.copytree(PREVIOUS/"upstream/DROID-W",ROOT/"upstream/DROID-W",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for name in ["run_arm.py","runtime_local.py","seed_receipt.py"]:
        shutil.copyfile(PREVIOUS/"candidate/scripts"/name,TASK/"scripts"/(name if name=="seed_receipt.py" else "sealed_"+name))
    for name in ["tmp","cache","build"]:(ROOT/"toolchain"/name).mkdir(parents=True,exist_ok=True)
    inventory=PROJECT/"experiments/VIPER_DUAL_BASELINE_FULL_DATASET_STRATIFIED_R1/DATASET_SEQUENCE_INVENTORY.csv"
    allseq=list(csv.DictReader(inventory.open(encoding="utf-8-sig")))
    exclude={"004","008","009","030","032","033"}
    windows=[]
    for env in ["Night","Rain","Snow"]:
        eligible=[r for r in allseq if r["split"]=="train" and r["environment"]==env
                  and r["sequence_id"] not in exclude and int(r["rgb_valid"])>=64
                  and int(r["gaps_inside_span"])==0 and float(r["max_K_span_px"])<.001]
        chosen=sorted(eligible,key=lambda r:int(r["sequence_id"]))[0]
        count=int(chosen["rgb_valid"]);start=int(chosen["min_frame"])+(count-64)//2
        seq=chosen["sequence_id"]
        windows.append(dict(window=f"train_{seq}_{start:05d}-{start+63:05d}",split="Train",sequence=seq,environment=env,
                            rgb_start=start,rgb_end=start+63,frames=64,stride=1,source_sequence_frames=count,
                            candidate_development_window_overlap=False,
                            selection="First eligible Train sequence ID per environment after excluding known earlier pilot/development sequences; arithmetic temporal midpoint; no model/GT-motion scores used",
                            historical_baseline_exposure="Not exhaustively excluded; not a blind final test"))
    orders={43:["BASE","A5","SPLAT_JDSA","A5_HI_GRID_JDSA"],
            44:["A5_HI_GRID_JDSA","SPLAT_JDSA","A5","BASE"],
            45:["SPLAT_JDSA","BASE","A5_HI_GRID_JDSA","A5"]}
    schedule=[]
    for window in windows:
        for seed in [43,44,45]:
            for arm in orders[seed]:
                schedule.append(dict(sequence=len(schedule)+1,window=window["window"],environment=window["environment"],
                                     seed=seed,arm=arm,attempt="001",run_id=f'{window["window"]}__{arm}_seed{seed}_001'))
    protocol=dict(task="FROZEN_DEPTH_CANDIDATE_CROSS_WINDOW_VALIDATION",date="2026-11-29",authorization="User approved proceeding with the recommended independent-window validation",
        source_commit="c3414af6047d06bafc1a6645d09f23247f3b2cdc",windows=windows,schedule=schedule,tracking_attempt_budget=36,
        new_rgb_images=192,new_common_prior_forwards=576,arms=orders[43],seeds=[43,44,45],frames=64,stride=1,buffer=96,
        image_hw=[360,640],gamma_depth=.01,precision="Same native autocast and cached-prior protocol as the sealed local pilot",
        allocator=POLICY,allocator_fraction=.8,algorithm_modules="Byte-identical to sealed prior candidates; no new module, tuning, CUDA build or model replacement",
        prior_cache="New shared native/flip Metric3D and FiT3D for each window, reused across all arms/seeds; no GT read by inference",
        scope="Local RTX5060 WSL; separate from remote buffer500 experiments; total frontend effect including native final BA and filler",
        pairs=[["SPLAT_JDSA","BASE"],["A5_HI_GRID_JDSA","A5"]],
        metrics=["global Sim3 ATE","SE3 ATE","ATE / GT path length","RPE1/15 with the same full-trajectory global scale","raw path ratio","segment displacement ratios16/32","keyframe retention","negative disparity and clamps","runtime and allocator usage"],
        aggregation="First paired within each seed/window, then summarize each window; windows—not seeds/pixels/BA calls—are the cross-scene units. Do not average raw ATE alone to claim cross-scene gain",
        screen="No tuning: require complete engineering evidence; report wins/failures per environment; no universal success claim from three windows. Compare shape and scale jointly, with every planned condition retained",
        stop="Any engineering/CUDA/OOM/data-identity failure stops the whole schedule, no automatic retry or skipping. Native initialization failure is recorded as an algorithmic outcome and other arms continue without replacement windows",
        forbidden=["remote connections","production edits","CUDA rebuild","new model weights","new datasets","new seeds","automatic retry","new modules or combinations","replacing unsuccessful windows"],
        online_viewer=False,publication="Complete original ZIP and expanded files to existing public GitHub; verify before local delivered-ZIP deletion")
    put(TASK/"configs/PROTOCOL.json",protocol)
    # Publish the immutable selection before extracting data or seeing predictions.
    with (TASK/"configs/SELECTED_WINDOWS.csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(windows[0]));w.writeheader();w.writerows(windows)
    put(TASK/"reports/SELECTION_RECEIPT.json",dict(time=datetime.datetime.now().astimezone().isoformat(),
        inventory_sha256=sha(inventory),excluded_known_early_sequences=sorted(exclude),
        protocol_sha256=sha(TASK/"configs/PROTOCOL.json"),scores_consulted=False,windows=windows))
    archives=[]
    archive_index=PROJECT/"experiments/VIPER_DUAL_BASELINE_FULL_DATASET_STRATIFIED_R1/DATASET_ARCHIVE_INVENTORY.csv"
    seen=set()
    for r in csv.DictReader(archive_index.open(encoding="utf-8-sig")):
        if r["split"]=="train" and r["role"]=="OFFICIAL_PRIMARY" and r["path"] not in seen:
            seen.add(r["path"]);archives.append(r)
    camera=PROJECT/"audits/VIPER_R0_1_TRAIN_AND_VO_PROTOCOL_AUDIT/02_metadata/train_camera.zip"
    camera_sha=sha(camera)
    staged=[]
    for window in windows:
        ids=list(range(window["rgb_start"],window["rgb_end"]+1));seq=window["sequence"]
        target=TASK/"data"/window["window"];rgb=target/"rgb";rgb.mkdir(parents=True)
        records={}
        for ar in archives:
            if seq not in ar["sequence_ids"].split():continue
            with zipfile.ZipFile(ar["path"]) as z:
                for frame in ids:
                    member=f"train/img/{seq}/{seq}_{frame:05d}.jpg"
                    if member not in z.NameToInfo:continue
                    info=z.getinfo(member);raw=z.read(info)
                    if frame in records:raise RuntimeError("Duplicate selected member")
                    with Image.open(io.BytesIO(raw)) as im:
                        im.load()
                        if im.size!=(1920,1080) or im.mode!="RGB":raise RuntimeError("Original image identity/format mismatch")
                    path=rgb/f"{seq}_{frame:05d}.jpg"
                    with path.open("xb") as f:f.write(raw)
                    records[frame]=dict(rgb_id=frame,camera_id=frame-1,filename=path.name,bytes=len(raw),sha256=sha(path),
                                        zip_member=member,zip_crc32=f"{info.CRC:08x}",source_archive=ar["path"],full_decode_pass=True)
        if set(records)!=set(ids):raise RuntimeError("Missing exact image IDs: "+str(set(ids)-set(records)))
        if len({r["sha256"] for r in records.values()})!=64:raise RuntimeError("Byte-identical frames in selected input; report, never replace")
        with zipfile.ZipFile(camera) as z:
            text=z.read(f"train/camera/{seq}.csv").decode("utf-8-sig")
            rows={int(r["frame"]):r for r in csv.DictReader(io.StringIO(text))}
        poses=[];intrinsics=[];change=np.diag([1.,-1.,-1.,1.])
        for frame in ids:
            row=rows[frame-1]
            view=np.array([[float(row[f"v{i}{j}"]) for j in range(1,5)] for i in range(1,5)])
            proj=np.array([[float(row[f"p{i}{j}"]) for j in range(1,5)] for i in range(1,5)])
            pose=np.linalg.inv(change@view)
            if not np.isfinite(pose).all() or abs(np.linalg.det(pose[:3,:3])-1)>1e-4:raise RuntimeError("Invalid GT rotation")
            poses.append(pose);intrinsics.append([proj[0,0]*960,proj[1,1]*540,959.5,539.5])
        intrinsics=np.asarray(intrinsics)
        deviation=float(abs(intrinsics-intrinsics.mean(0)).max())
        if deviation>.001:raise RuntimeError("Intrinsics span exceeds fixed-input contract")
        k=intrinsics.mean(0)/3;k[2:]=(intrinsics.mean(0)[2:]+.5)/3-.5
        np.savez_compressed(target/"offline_gt.npz",rgb_ids=ids,camera_ids=np.asarray(ids)-1,gt_c2w=np.asarray(poses),raw_intrinsics=intrinsics)
        manifest=dict(**window,K_640x360=k.tolist(),input_size=[360,640],pixel_centres="C: half-pixel scaling, no crop",
                      frame_records=[records[i] for i in ids],GT_for_offline_only=True,intrinsics_max_deviation_px=deviation,
                      camera_archive_sha256=camera_sha,model_depth_units_not_certified_metres=True)
        # Native local runner expects a 'frames' list, never the integer count.
        manifest["frame_count"]=manifest.pop("frames");manifest["frames"]=manifest.pop("frame_records")
        put(target/"INPUT_MANIFEST.json",manifest)
        staged.append(dict(window=window["window"],frames=64,manifest_sha256=sha(target/"INPUT_MANIFEST.json"),gt_sha256=sha(target/"offline_gt.npz"),K=k.tolist(),deviation=deviation))
    # Guard every pre-existing frozen input and all previous repeat evidence.
    protected={}
    for entry in json.loads((PREVIOUS/"resume_20261129_01/reports/PRESERVATION_BEFORE.json").read_text())["files"]:
        path=Path(entry["path"])
        if path.stat().st_size!=entry["bytes"] or sha(path)!=entry["sha256"]:raise RuntimeError("Historical drift: "+str(path))
        protected[str(path)]=entry
    for folder in [PREVIOUS/"candidate/outputs",PREVIOUS/"resume_20261129_01/reports",PREVIOUS/"resume_20261129_01/evaluation"]:
        for p in folder.rglob("*"):
            if p.is_file():protected[str(p)]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    protected[str(camera)]=dict(path=str(camera),bytes=camera.stat().st_size,sha256=camera_sha)
    put(TASK/"reports/PROTECTED_BEFORE.json",dict(count=len(protected),files=list(protected.values())))
    put(TASK/"reports/STAGING_RECEIPT.json",dict(windows=staged,source_commit=protocol["source_commit"],new_download_bytes=0,
        exact_rgb=192,crc_and_full_decode_pass=True,GT_offline_only=True,protected_files=len(protected)))
    print(json.dumps(dict(staged=staged,tracking_budget=36,protected_files=len(protected)),ensure_ascii=False),flush=True)


if __name__=="__main__":main()
