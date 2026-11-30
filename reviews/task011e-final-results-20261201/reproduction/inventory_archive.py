"""Export compact inventory indexes for the verified archive, without mutating it."""
import csv
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = Path(r"D:\aaa\GameCam-VO\server_backups\TASK011E_R4_R12_8893bfd600424aac9b70258b3410e860")
OUT = BASE / "results"


def write(name, rows, columns):
    with (OUT / name).open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    audit = json.loads((OUT / "TASK011E_ARCHIVE_INTEGRITY.json").read_text(encoding="utf-8"))
    if audit.get("status") != "PASS" or not audit.get("all_object_sha256_verified"):
        raise RuntimeError("Run and pass the full archive verifier first")
    manifests = []
    for p in sorted((ROOT / "manifests").glob("*.archive.json")):
        raw = p.read_bytes()
        item = json.loads(raw)
        manifests.append(dict(logical_path=item["logical_path"], bytes=item["bytes"],
                              sha256=item["sha256"], kind=item["kind"],
                              segment_count=len(item["segments"]),
                              manifest_sha256=hashlib.sha256(raw).hexdigest()))
    write("TASK011E_ARCHIVE_MANIFEST_INDEX.csv", manifests,
          ["logical_path", "bytes", "sha256", "kind", "segment_count", "manifest_sha256"])

    objects = []
    for p in sorted((ROOT / "objects").rglob("*.bin")):
        digest = p.stem
        objects.append(dict(object_sha256=digest, bytes=p.stat().st_size,
                            relative_path=p.relative_to(ROOT).as_posix()))
    write("TASK011E_ARCHIVE_OBJECT_INDEX.csv", objects,
          ["object_sha256", "bytes", "relative_path"])

    receipt_rows = []
    for line_number, line in enumerate((ROOT / "ARCHIVE_RECEIPTS.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(line)
        receipt_rows.append(dict(receipt_number=line_number, path=row["path"], bytes=row["bytes"],
                                 sha256=row["sha256"], attempt_id=row["attempt_id"],
                                 local_manifest_name=Path(row["local_manifest"]).name,
                                 local_manifest_sha256=row["local_manifest_sha256"],
                                 local_full_read_verified=row["local_full_read_verified"],
                                 server_result_status=row["server_result"]["status"]))
    write("TASK011E_ARCHIVE_RECEIPT_INDEX.csv", receipt_rows,
          ["receipt_number", "path", "bytes", "sha256", "attempt_id", "local_manifest_name",
           "local_manifest_sha256", "local_full_read_verified", "server_result_status"])
    if len(manifests) != audit["manifest_count"] or len(objects) != audit["object_file_count"] or len(receipt_rows) != audit["receipt_count"]:
        raise RuntimeError("Inventory counts differ from verified archive audit")
    print(json.dumps(dict(status="PASS", manifests=len(manifests), objects=len(objects),
                          receipts=len(receipt_rows)), indent=2))


if __name__ == "__main__":
    main()
