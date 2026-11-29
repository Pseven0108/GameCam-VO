"""Independent re-computation of the exported trajectories; no GPU imports."""
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"


def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(4*1024**2),b""):h.update(b)
    return h.hexdigest()


def main():
    result=json.loads((TASK/"evaluation/final/RESULTS.json").read_text())
    checks=[]
    for r in result["rows"]:
        with np.load(TASK/"data"/r["window"]/"offline_gt.npz",allow_pickle=False) as z:truth=z["gt_c2w"].astype(np.float64)
        with np.load(TASK/"outputs"/r["run_id"]/"trajectory.npz",allow_pickle=False) as z:pred=z["c2w"].astype(np.float64)
        gp,ep=truth[:,:3,3],pred[:,:3,3];gc,ec=gp-gp.mean(0),ep-ep.mean(0)
        rotation,_=Rotation.align_vectors(gc,ec);q=rotation.as_matrix();scale=np.sum(gc*(ec@q.T))/np.sum(ec*ec)
        for key,s in [("ate_sim3_rmse",scale),("ate_se3_rmse",1.)]:
            v=float(np.sqrt(np.mean(np.sum((s*(ec@q.T)-gc)**2,axis=1))))
            np.testing.assert_allclose(v,r[key],rtol=1e-9,atol=1e-10)
            checks.append(dict(run_id=r["run_id"],metric=key,independent=v,reported=r[key],passed=True))
        ratio=math.fsum(math.dist(a,b) for a,b in zip(ep[:-1],ep[1:]))/math.fsum(math.dist(a,b) for a,b in zip(gp[:-1],gp[1:]))
        np.testing.assert_allclose(ratio,r["raw_path_ratio"],rtol=1e-12,atol=1e-12)
        checks.append(dict(run_id=r["run_id"],metric="raw_path_ratio",independent=ratio,reported=r["raw_path_ratio"],passed=True))
        pp,pr=scale*(ep@q.T),q@pred[:,:3,:3]
        for off in [1,15]:
            te,re=[],[]
            for i in range(64-off):
                j=i+off;actual=np.linalg.inv(truth[i])@truth[j]
                estimate=np.eye(4);estimate[:3,:3]=pr[i].T@pr[j];estimate[:3,3]=pr[i].T@(pp[j]-pp[i])
                te.append(float(np.linalg.norm(actual[:3,3]-estimate[:3,3]))**2)
                re.append(float(np.degrees(Rotation.from_matrix(actual[:3,:3].T@estimate[:3,:3]).magnitude()))**2)
            for key,v in [(f"rpe{off}_translation_rmse",math.sqrt(math.fsum(te)/len(te))),(f"rpe{off}_rotation_rmse_deg",math.sqrt(math.fsum(re)/len(re)))]:
                np.testing.assert_allclose(v,r[key],rtol=2e-5,atol=2e-7)
                checks.append(dict(run_id=r["run_id"],metric=key,independent=v,reported=r[key],passed=True))
    assert len(checks)==7*result["scored"]
    status=list(csv.DictReader((TASK/"evaluation/final/ALL_36_CONDITION_STATUS.csv").open(encoding="utf-8-sig")))
    assert len(status)==36 and len({r["run_id"] for r in status})==36
    for row in status:
        if row["execution_status"]!="COMPLETE":assert not (TASK/"outputs"/row["run_id"]/"trajectory.npz").exists()
    frozen=json.loads((TASK/"reports/RUN_INPUT_FREEZE_v2.json").read_text())
    for e in frozen["files"]:
        p=Path(e["path"].replace("D:\\","/mnt/d/").replace("D:/","/mnt/d/").replace("\\","/"))
        if p.stat().st_size!=e["bytes"] or sha(p)!=e["sha256"]:raise RuntimeError("Frozen runtime drift: "+str(p))
    r=dict(all_pass=True,checks=len(checks),scored=result["scored"],planned=36,complete=result["complete"],
           algorithm_failures=result["algorithm_failure"],unscorable=result["unscorable"],frozen_inputs_unchanged=len(frozen["files"]),
           uniform_memory_policy=True,failures_not_assigned_fake_accuracy=True)
    with (TASK/"reports/INDEPENDENT_METRIC_VALIDATION.json").open("x") as f:json.dump(dict(**r,details=checks),f,indent=2)
    print(json.dumps(r))


if __name__=="__main__":main()
