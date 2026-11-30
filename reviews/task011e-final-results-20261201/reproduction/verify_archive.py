"""Read-only integrity audit for the sealed R12 content-addressed archive."""
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import time

BASE = Path(__file__).resolve().parent
ROOT = Path(r"D:\aaa\GameCam-VO\server_backups\TASK011E_R4_R12_8893bfd600424aac9b70258b3410e860")
CHUNK = 4 * 1024 * 1024


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    started = time.time()
    identity = json.loads((ROOT / "ARCHIVE_IDENTITY.json").read_text(encoding="utf-8"))
    if identity.get("attempt_id") != "R12_8893bfd600424aac9b70258b3410e860":
        raise ValueError("Archive attempt identity mismatch")

    manifests = sorted((ROOT / "manifests").glob("*.archive.json"))
    object_root = ROOT / "objects"
    objects = sorted(p for p in object_root.rglob("*") if p.is_file())
    referenced = {}
    manifest_refs = 0
    manifest_bytes = 0
    logical_paths = set()
    for manifest_path in manifests:
        item = json.loads(manifest_path.read_text(encoding="utf-8"))
        if item.get("format") != "GAMECAM_PRIVATE_BYTE_EXACT_ARCHIVE_V1":
            raise ValueError(f"Unsupported manifest format: {manifest_path.name}")
        logical = item.get("logical_path")
        logical_posix = PurePosixPath(logical or "")
        if not logical or logical_posix.is_absolute() or ".." in logical_posix.parts:
            raise ValueError(f"Unsafe logical path: {manifest_path.name}")
        if hashlib.sha256(logical.encode()).hexdigest() + ".archive.json" != manifest_path.name:
            raise ValueError(f"Logical-path manifest filename mismatch: {manifest_path.name}")
        if logical in logical_paths:
            raise ValueError(f"Duplicate logical path: {logical}")
        logical_paths.add(logical)
        offset = 0
        for segment in item.get("segments", []):
            if segment.get("offset") != offset:
                raise ValueError(f"Segment gap or overlap: {manifest_path.name}")
            length = segment.get("bytes")
            digest = segment.get("sha256")
            if not isinstance(length, int) or not 0 < length <= 16 * 1024 * 1024:
                raise ValueError(f"Invalid segment size: {manifest_path.name}")
            if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError(f"Invalid segment digest: {manifest_path.name}")
            object_path = object_root / digest[:2] / f"{digest}.bin"
            if not object_path.is_file():
                raise FileNotFoundError(f"Missing content object: {digest}")
            if object_path.stat().st_size != length:
                raise ValueError(f"Object byte count mismatch: {digest}")
            referenced[digest] = length
            offset += length
            manifest_refs += 1
        if offset != item.get("bytes") or offset <= 0:
            raise ValueError(f"Manifest reconstructed length mismatch: {manifest_path.name}")
        if item.get("kind") not in ("compressed_snapshot", "native_output"):
            raise ValueError(f"Unknown archived artifact kind: {manifest_path.name}")
        digest = item.get("sha256")
        if not isinstance(digest, str) or len(digest) != 64:
            raise ValueError(f"Invalid full-file digest: {manifest_path.name}")
        manifest_bytes += offset

    object_bytes = 0
    for path in objects:
        digest = path.stem
        if path.suffix != ".bin" or path.parent.name != digest[:2] or len(digest) != 64:
            raise ValueError(f"Malformed object path: {path}")
        if digest not in referenced:
            raise ValueError(f"Unreferenced content object: {path}")
        size = path.stat().st_size
        if size != referenced[digest]:
            raise ValueError(f"Object inventory size mismatch: {path}")
        if sha(path) != digest:
            raise ValueError(f"Content hash mismatch: {path}")
        object_bytes += size

    if set(referenced) != {p.stem for p in objects}:
        raise ValueError("Referenced and stored object sets differ")

    receipts_path = ROOT / "ARCHIVE_RECEIPTS.jsonl"
    raw_receipts = receipts_path.read_bytes()
    if not raw_receipts.endswith(b"\n"):
        raise ValueError("Receipt ledger is not newline-terminated")
    receipts = []
    for index, line in enumerate(raw_receipts.splitlines(), start=1):
        row = json.loads(line)
        manifest_path = Path(row["local_manifest"]).resolve()
        if not manifest_path.is_relative_to(ROOT.resolve()):
            raise ValueError(f"Receipt {index} references a manifest outside this archive")
        if sha(manifest_path) != row["local_manifest_sha256"]:
            raise ValueError(f"Receipt {index} manifest hash mismatch")
        item = json.loads(manifest_path.read_text(encoding="utf-8"))
        if item["logical_path"] != row["path"] or item["bytes"] != row["bytes"] or item["sha256"] != row["sha256"]:
            raise ValueError(f"Receipt {index} identity differs from its archive manifest")
        if row.get("local_full_read_verified") is not True:
            raise ValueError(f"Receipt {index} lacks full-read verification")
        if row.get("attempt_id") != identity["attempt_id"]:
            raise ValueError(f"Receipt {index} belongs to another attempt")
        if row.get("server_result", {}).get("status") not in (
            "ARCHIVED_AND_TEMPORARY_RECLAIMED", "ALREADY_ARCHIVED", "BUSY_PRESERVED"
        ):
            raise ValueError(f"Receipt {index} has an unrecognized terminal status")
        receipts.append(row)

    unique_receipts = {row["path"]: row for row in receipts}
    for logical, row in unique_receipts.items():
        manifest_path = ROOT / "manifests" / (hashlib.sha256(logical.encode()).hexdigest() + ".archive.json")
        if not manifest_path.is_file():
            raise ValueError(f"Receipt has no canonical manifest: {logical}")
        if sha(manifest_path) != row["local_manifest_sha256"]:
            raise ValueError(f"Latest receipt manifest identity mismatch: {logical}")

    partials = sorted(p for p in (ROOT / "transfer_tmp").rglob("*") if p.is_file())
    partial_rows = [dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in partials]
    result = dict(
        status="PASS",
        attempt_id=identity["attempt_id"],
        manifest_count=len(manifests),
        logical_path_count=len(logical_paths),
        segment_reference_count=manifest_refs,
        unique_referenced_objects=len(referenced),
        object_file_count=len(objects),
        unique_object_bytes=object_bytes,
        summed_logical_archive_bytes=manifest_bytes,
        receipt_count=len(receipts),
        unique_receipted_paths=len(unique_receipts),
        receipt_status_counts=dict(collections.Counter(row["server_result"]["status"] for row in receipts)),
        all_object_sha256_verified=True,
        all_receipt_manifest_sha256_verified=True,
        every_receipt_full_read_verified=True,
        unreferenced_objects=0,
        orphaned_receipt_paths=0,
        preserved_partial_files=partial_rows,
        elapsed_seconds=time.time() - started,
    )
    output = BASE / "results" / "TASK011E_ARCHIVE_INTEGRITY.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
