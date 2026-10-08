#!/usr/bin/env python3
"""V101 fail-closed LOCAL SQLite backup, verification and isolated restore drill.

No real source database is modified. No system task, registry, process or service
is touched. No cloud/network API. No pruning/deletions. Standard library only.
Requires explicit --source-db and --output-root; never guesses owner paths.
Snapshots on the same disk do NOT count as independent disaster recovery.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import sys
import tempfile


class SnapshotError(RuntimeError):
    pass


def reject_links(path: Path) -> None:
    """Reject links/junctions in an EXISTING ancestor; do not trust resolve()."""
    p = Path(os.path.abspath(str(path)))
    for parent in (p, *p.parents):
        if parent.exists() and (parent.is_symlink()
                                or getattr(parent, "is_junction", lambda: False)()):
            raise SnapshotError("REPARSE_OR_LINK_BLOCKED")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_database(path: Path) -> None:
    reject_links(path)
    if not path.is_file():
        raise SnapshotError("SQLITE_FILE_MISSING")
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=20)
    try:
        integrity = con.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise SnapshotError("SQLITE_INTEGRITY_FAILURE")
        if con.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise SnapshotError("SQLITE_FOREIGN_KEY_FAILURE")
    finally:
        con.close()


def safe_relative(root: Path, relative: str) -> Path:
    rel = Path(relative)
    if (not relative or rel.is_absolute() or relative.startswith(("/", "\\"))
            or ":" in relative or any(x in ("..", ".") for x in rel.parts)):
        raise SnapshotError("UNSAFE_MANIFEST_PATH")
    dst = root.joinpath(rel)
    reject_links(dst)
    if os.path.commonpath((os.path.abspath(str(root)), os.path.abspath(str(dst)))) != os.path.abspath(str(root)):
        raise SnapshotError("SNAPSHOT_PATH_ESCAPE")
    return dst


def verify(snapshot: Path) -> dict:
    reject_links(snapshot)
    if not snapshot.is_dir():
        raise SnapshotError("SNAPSHOT_MISSING")
    manifest_path = snapshot / "manifest.json"
    reject_links(manifest_path)
    if not manifest_path.is_file() or manifest_path.stat().st_size > 1_000_000:
        raise SnapshotError("MANIFEST_MISSING_OR_OVERSIZED")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise SnapshotError("MANIFEST_INVALID") from e
    if (manifest.get("schema") != "V101_SNAPSHOT_V1"
            or manifest.get("status") != "COMPLETE"):
        raise SnapshotError("SNAPSHOT_NOT_COMPLETE")
    files = manifest.get("files")
    if not isinstance(files, list) or len(files) != 1:
        raise SnapshotError("UNEXPECTED_FILE_LIST")
    item = files[0]
    if item.get("relative_path") != "dani.db":
        raise SnapshotError("UNEXPECTED_SQLITE_PATH")
    target = safe_relative(snapshot, item["relative_path"])
    if not target.is_file():
        raise SnapshotError("BACKUP_FILE_MISSING")
    if not isinstance(item.get("bytes"), int) or item["bytes"] != target.stat().st_size:
        raise SnapshotError("BACKUP_SIZE_MISMATCH")
    expected = str(item.get("sha256", ""))
    if len(expected) != 64 or sha256(target) != expected:
        raise SnapshotError("BACKUP_SHA256_MISMATCH")
    check_database(target)
    return {"status": "SNAPSHOT_VERIFIED", "file_count": 1,
            "bytes": item["bytes"], "sha256": expected,
            "restore_drill": "NOT_RUN", "snapshot": str(snapshot)}


def create(source_db: Path, output_root: Path) -> dict:
    reject_links(source_db)
    reject_links(output_root)
    if not source_db.is_file():
        raise SnapshotError("SOURCE_SQLITE_MISSING")
    if source_db.stat().st_size == 0:
        raise SnapshotError("SOURCE_SQLITE_EMPTY")
    if source_db.parent.absolute() == output_root.absolute():
        raise SnapshotError("BACKUP_ROOT_EQUALS_SOURCE_DIRECTORY")
    # Read-only opening of the *live* source and online SQLite backup preserve WAL.
    source = sqlite3.connect(source_db.resolve().as_uri() + "?mode=ro",
                             uri=True, timeout=20)
    try:
        if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SnapshotError("SOURCE_SQLITE_INTEGRITY_FAILURE")
        output_root.mkdir(parents=True, exist_ok=True)
        reject_links(output_root)
        staging = Path(tempfile.mkdtemp(prefix="V101_INCOMPLETE_", dir=output_root))
        target = staging / "dani.db"
        dest = sqlite3.connect(str(target), timeout=20)
        try:
            source.backup(dest, pages=256, sleep=0.1)
            dest.commit()
        finally:
            dest.close()
        check_database(target)
        data = target.stat().st_size
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        final = output_root / ("V101_" + stamp + "_" + secrets.token_hex(8))
        if final.exists():
            raise SnapshotError("SNAPSHOT_DEST_ALREADY_EXISTS")
        manifest = {
            "schema": "V101_SNAPSHOT_V1", "status": "COMPLETE",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "kind": "SQLITE_ONLINE_BACKUP", "source_recorded": str(source_db),
            "source_mode": "READ_ONLY", "restoration": "ISOLATED_TEST_REQUIRED",
            "independent_media_proven": False,
            "files": [{"relative_path": "dani.db", "bytes": data,
                       "sha256": sha256(target)}],
        }
        with (staging / "manifest.json").open("x", encoding="utf-8") as fp:
            json.dump(manifest, fp, ensure_ascii=False, indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        staging.rename(final)
        result = verify(final)
        result["status"] = "SNAPSHOT_CREATED_AND_VERIFIED"
        return result
    finally:
        source.close()


def restore_drill(snapshot: Path, output_root: Path) -> dict:
    source = verify(snapshot)
    reject_links(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    reject_links(output_root)
    staging = Path(tempfile.mkdtemp(prefix="V101_RESTORE_DRILL_", dir=output_root))
    restored_db = staging / "dani.db"
    shutil.copyfile(snapshot / "dani.db", restored_db)
    if sha256(restored_db) != source["sha256"]:
        raise SnapshotError("RESTORE_COPY_HASH_MISMATCH")
    check_database(restored_db)
    return {"status": "ISOLATED_RESTORE_DRILL_PASS", "snapshot": str(snapshot),
            "restored_to": str(staging), "sha256": source["sha256"],
            "live_db_overwritten": False, "task_settings_changed": False}


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="action", required=True)
    create_p = sub.add_parser("create")
    create_p.add_argument("--source-db", type=Path, required=True)
    create_p.add_argument("--output-root", type=Path, required=True)
    verify_p = sub.add_parser("verify")
    verify_p.add_argument("--snapshot", type=Path, required=True)
    drill_p = sub.add_parser("restore-drill")
    drill_p.add_argument("--snapshot", type=Path, required=True)
    drill_p.add_argument("--output-root", type=Path, required=True)
    a = ap.parse_args()
    try:
        if a.action == "create":
            result = create(a.source_db, a.output_root)
        elif a.action == "verify":
            result = verify(a.snapshot)
        else:
            result = restore_drill(a.snapshot, a.output_root)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (SnapshotError, sqlite3.Error, OSError, ValueError) as e:
        print(json.dumps({"status": "FAIL_CLOSED", "reason": str(e)},
                         ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
