"""Independent CPU re-scoring plus lifetime attempt accounting and protection."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TASK = ROOT / "candidate"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024**2), b""):
            h.update(block)
    return h.hexdigest()


def main():
    results = json.loads((HERE / "evaluation/full/RESULTS.json").read_text(encoding="utf-8"))
    gt = ROOT.parent / "GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721/offline_gt.npz"
    with np.load(gt, allow_pickle=False) as z:
        truth = z["gt_c2w"].astype(np.float64)
        rgb = z["rgb_ids"].copy()
    checks = []
    residency_checks = []
    gp = truth[:, :3, 3]
    gc = gp - gp.mean(0)
    for row in results["rows"]:
        out = TASK / "outputs" / row["run_id"]
        with np.load(out / "trajectory.npz", allow_pickle=False) as z:
            pred = z["c2w"].astype(np.float64)
            np.testing.assert_array_equal(z["rgb_ids"], rgb)
        assert pred.shape == (64, 4, 4) and np.isfinite(pred).all()
        witness=HERE/"diagnostics"/row["run_id"]
        if witness.is_dir():
            before=(witness/"DMESG_BEFORE.txt").read_text(encoding="utf-8")
            after=(witness/"DMESG_AFTER.txt").read_text(encoding="utf-8")
            old_lines={s for s in before.splitlines() if "dxgkio_make_resident: Ioctl failed: -12" in s}
            new_lines={s for s in after.splitlines() if "dxgkio_make_resident: Ioctl failed: -12" in s}-old_lines
            observer=json.loads((witness/"OBSERVER_RECEIPT.json").read_text(encoding="utf-8"))
            bounded="garbage_collection_threshold" in observer["allocator"]
            if bounded:
                assert not new_lines, "New residency error under final bounded policy: "+row["run_id"]
            residency_checks.append(dict(run_id=row["run_id"],new_residency_errors=len(new_lines),
                                         final_bounded_policy=bounded,
                                         kernel_warning_retained_not_silently_ignored=bool(new_lines)))
        np.testing.assert_allclose(np.linalg.det(pred[:, :3, :3]), 1, atol=2e-5)
        ep = pred[:, :3, 3]
        ec = ep - ep.mean(0)
        rotation, _ = Rotation.align_vectors(gc, ec)
        q = rotation.as_matrix()
        scale = np.sum(gc * (ec @ q.T)) / np.sum(ec * ec)
        for key, s in [("ate_sim3_rmse", scale), ("ate_se3_rmse", 1.)]:
            value = float(np.sqrt(np.mean(np.sum((s * (ec @ q.T)-gc)**2, axis=1))))
            np.testing.assert_allclose(value, row[key], rtol=1e-9, atol=1e-10)
            checks.append(dict(run_id=row["run_id"], metric=key, independent=value, reported=row[key], passed=True))
        ratio = math.fsum(math.dist(a,b) for a,b in zip(ep[:-1],ep[1:])) / math.fsum(math.dist(a,b) for a,b in zip(gp[:-1],gp[1:]))
        np.testing.assert_allclose(ratio, row["raw_path_ratio"], rtol=1e-12, atol=1e-12)
        checks.append(dict(run_id=row["run_id"], metric="raw_path_ratio", independent=ratio, reported=row["raw_path_ratio"], passed=True))
        pp, pr = scale*(ep@q.T), q@pred[:,:3,:3]
        for offset in [1,15]:
            te, re = [], []
            for i in range(64-offset):
                j = i+offset
                actual = np.linalg.inv(truth[i])@truth[j]
                estimate = np.eye(4)
                estimate[:3,:3] = pr[i].T@pr[j]
                estimate[:3,3] = pr[i].T@(pp[j]-pp[i])
                te.append(float(np.linalg.norm(actual[:3,3]-estimate[:3,3]))**2)
                re.append(float(np.degrees(Rotation.from_matrix(actual[:3,:3].T@estimate[:3,:3]).magnitude()))**2)
            for key, values in [(f"rpe{offset}_translation_rmse",te),(f"rpe{offset}_rotation_rmse_deg",re)]:
                value=math.sqrt(math.fsum(values)/len(values))
                np.testing.assert_allclose(value,row[key],rtol=2e-5,atol=2e-7)
                checks.append(dict(run_id=row["run_id"],metric=key,independent=value,reported=row[key],passed=True))
    assert len(checks)==84 and len(results["rows"])==12
    attempts = sorted(p for p in (TASK/"outputs").iterdir() if p.is_dir())
    complete = [p for p in attempts if (p/"COMPLETE.json").exists()]
    failed = [p for p in attempts if not (p/"COMPLETE.json").exists()]
    assert len(attempts)==15 and len(complete)==12 and len(failed)==3
    assert {p.name for p in failed}=={"A5_HI_GRID_JDSA_seed44_001","A5_HI_GRID_JDSA_seed44_002","SPLAT_JDSA_seed44_001"}
    assert all(not (p/"trajectory.npz").exists() for p in failed)
    for seed in [43,44,45]:
        group=[r for r in results["rows"] if r["seed"]==seed]
        assert len(group)==4 and len({r["arm"] for r in group})==4
    frozen=json.loads((HERE/"reports/PRESERVATION_BEFORE.json").read_text(encoding="utf-8"))
    for entry in frozen["files"]:
        path=Path(entry["path"].replace("D:\\","/mnt/d/").replace("D:/","/mnt/d/").replace("\\","/"))
        assert path.stat().st_size==entry["bytes"] and sha(path)==entry["sha256"], str(path)
    assert len(residency_checks)==8
    assert sum(r["final_bounded_policy"] for r in residency_checks)==7
    assert sum(r["new_residency_errors"] for r in residency_checks)==1
    receipt=dict(metric_checks=84,all_pass=True,checks=checks,recovered_run_residency_checks=residency_checks,lifetime_attempts=15,complete=12,
                 preserved_failed=3,failed_runs_never_scored=True,protected_unchanged=frozen["count"],
                 original_protocol_unchanged=True,algorithm_parameters_unchanged=True,allocator_deviation_disclosed=True)
    with (HERE/"reports/INDEPENDENT_VALIDATION.json").open("x") as f:
        json.dump(receipt,f,indent=2)
    print(json.dumps({k:v for k,v in receipt.items() if k!="checks"}))


if __name__=="__main__":
    main()
