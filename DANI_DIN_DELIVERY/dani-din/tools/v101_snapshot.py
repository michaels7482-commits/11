#!/usr/bin/env python3
"""V101 fail-closed LOCAL SQLite backup, verification and isolated restore drill.

No real source database is modified. No system task, registry, process or service
is touched. No cloud/network API. No pruning/deletions. Standard library only.
Requires explicit --source-db and --output-root; never guesses owner paths.
Snapshots on the same disk do NOT count as independent disaster recovery.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path


class SnapshotError(RuntimeError):
    pass


GIT_SHA = re.compile(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?")
OWNER_SID = re.compile(r"S-1-(?:[0-9]+-)+[0-9]+", re.IGNORECASE)


def canonical_json(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def read_auth_key(path: Path) -> bytes:
    reject_links(path)
    if not path.is_file() or path.stat().st_size > 4096:
        raise SnapshotError("RECOVERY_KEY_MISSING_OR_OVERSIZED")
    key = path.read_bytes().strip()
    if len(key) < 32:
        raise SnapshotError("RECOVERY_KEY_INVALID")
    return key


def sign_manifest(manifest: dict, auth_key: bytes) -> None:
    manifest["auth"] = {
        "version": 1,
        "algorithm": "HMAC-SHA256",
        "key_id": hashlib.sha256(auth_key).hexdigest()[:24],
        "signature": hmac.new(auth_key, canonical_json(manifest).encode("utf-8"),
                              hashlib.sha256).hexdigest(),
    }


def verify_manifest_auth(manifest: dict, auth_key: bytes) -> None:
    auth = manifest.get("auth")
    if (not isinstance(auth, dict) or auth.get("version") != 1
            or auth.get("algorithm") != "HMAC-SHA256"):
        raise SnapshotError("MANIFEST_AUTH_INVALID")
    key_id = hashlib.sha256(auth_key).hexdigest()[:24]
    if not isinstance(auth.get("key_id"), str) or not hmac.compare_digest(
            auth["key_id"], key_id):
        raise SnapshotError("RECOVERY_IDENTITY_MISMATCH")
    signature = auth.get("signature")
    body = {key: value for key, value in manifest.items() if key != "auth"}
    expected = hmac.new(auth_key, canonical_json(body).encode("utf-8"),
                        hashlib.sha256).hexdigest()
    if not isinstance(signature, str) or not hmac.compare_digest(signature, expected):
        raise SnapshotError("MANIFEST_SIGNATURE_MISMATCH")


def validate_identity(device_id: str, owner_sid: str, source_git_sha: str) -> dict:
    device = device_id.strip()
    sid = owner_sid.strip()
    git_sha = source_git_sha.strip().lower()
    if not device or len(device) > 255 or any(ord(char) < 32 for char in device):
        raise SnapshotError("DEVICE_ID_INVALID")
    if not OWNER_SID.fullmatch(sid):
        raise SnapshotError("OWNER_SID_INVALID")
    if not GIT_SHA.fullmatch(git_sha):
        raise SnapshotError("SOURCE_GIT_SHA_INVALID")
    return {"device_id": device, "owner_sid": sid, "source_git_sha": git_sha}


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


def _check_expected_identity(expected_identity: dict) -> dict:
    """Require caller-supplied target identity; never infer it from the manifest."""
    keys = {"device_id", "owner_sid", "source_git_sha"}
    if (not isinstance(expected_identity, dict)
            or set(expected_identity) != keys
            or not all(isinstance(expected_identity[k], str) for k in keys)):
        raise SnapshotError("EXPECTED_TARGET_IDENTITY_REQUIRED")
    return validate_identity(**expected_identity)


def verify(snapshot: Path, auth_key: bytes, *, expected_identity: dict) -> dict:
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
    if not isinstance(manifest, dict):
        raise SnapshotError("MANIFEST_INVALID")
    if (manifest.get("schema") != "V101_SNAPSHOT_V2"
            or manifest.get("status") != "COMPLETE"):
        raise SnapshotError("SNAPSHOT_NOT_COMPLETE")
    verify_manifest_auth(manifest, auth_key)
    provenance = manifest.get("provenance")
    if not isinstance(provenance, dict):
        raise SnapshotError("PROVENANCE_MISSING")
    validated = validate_identity(
        str(provenance.get("device_id", "")),
        str(provenance.get("owner_sid", "")),
        str(provenance.get("source_git_sha", "")),
    )
    if validated != provenance:
        raise SnapshotError("PROVENANCE_NOT_CANONICAL")
    if validated != _check_expected_identity(expected_identity):
        raise SnapshotError("SNAPSHOT_TARGET_IDENTITY_MISMATCH")
    files = manifest.get("files")
    if (not isinstance(files, list) or len(files) != 2
            or not all(isinstance(item, dict) for item in files)):
        raise SnapshotError("UNEXPECTED_FILE_LIST")
    allowed = {"dani.db", "README_RESTORE_HE.txt"}
    relative_paths = [item.get("relative_path") for item in files]
    if (not all(isinstance(path, str) for path in relative_paths)
            or len(set(relative_paths)) != len(relative_paths)
            or set(relative_paths) != allowed):
        raise SnapshotError("UNEXPECTED_FILE_LIST")
    verified = {}
    for item in files:
        relative = item.get("relative_path")
        if not isinstance(relative, str):
            raise SnapshotError("UNSAFE_MANIFEST_PATH")
        target = safe_relative(snapshot, relative)
        if not target.is_file():
            raise SnapshotError("BACKUP_FILE_MISSING")
        if not isinstance(item.get("bytes"), int) or item["bytes"] != target.stat().st_size:
            raise SnapshotError("BACKUP_SIZE_MISMATCH")
        expected = str(item.get("sha256", ""))
        if len(expected) != 64 or sha256(target) != expected:
            raise SnapshotError("BACKUP_SHA256_MISMATCH")
        verified[relative] = expected
    target = snapshot / "dani.db"
    check_database(target)
    return {"status": "SNAPSHOT_VERIFIED", "file_count": len(files),
            "bytes": target.stat().st_size, "sha256": verified["dani.db"],
            "restore_drill": "NOT_RUN", "snapshot": str(snapshot)}


def create(source_db: Path, output_root: Path, *, device_id: str,
           owner_sid: str, source_git_sha: str, auth_key: bytes) -> dict:
    provenance = validate_identity(device_id, owner_sid, source_git_sha)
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
        restore_readme = staging / "README_RESTORE_HE.txt"
        restore_readme.write_text(
            "גיבוי V101 מאומת. אין להחליף מסד פעיל ישירות. "
            "יש להריץ restore-drill לתיקייה מבודדת ולאמת את המניפסט תחילה.\n",
            encoding="utf-8",
        )
        with target.open("rb+") as fp:
            os.fsync(fp.fileno())
        with restore_readme.open("rb+") as fp:
            os.fsync(fp.fileno())
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        final = output_root / ("V101_" + stamp + "_" + secrets.token_hex(8))
        if final.exists():
            raise SnapshotError("SNAPSHOT_DEST_ALREADY_EXISTS")
        manifest = {
            "schema": "V101_SNAPSHOT_V2", "status": "COMPLETE",
            "created_utc": datetime.now(UTC).isoformat(),
            "kind": "SQLITE_ONLINE_BACKUP", "source_recorded": str(source_db),
            "source_mode": "READ_ONLY", "restoration": "ISOLATED_TEST_REQUIRED",
            "independent_media_proven": False,
            "provenance": provenance,
            "files": [
                {"relative_path": path.name, "bytes": path.stat().st_size,
                 "sha256": sha256(path)}
                for path in (target, restore_readme)
            ],
        }
        sign_manifest(manifest, auth_key)
        with (staging / "manifest.json").open("x", encoding="utf-8") as fp:
            json.dump(manifest, fp, ensure_ascii=False, indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        staging.rename(final)
        result = verify(final, auth_key, expected_identity=provenance)
        result["status"] = "SNAPSHOT_CREATED_AND_VERIFIED"
        return result
    finally:
        source.close()


def restore_drill(snapshot: Path, output_root: Path, auth_key: bytes,
                  *, expected_identity: dict) -> dict:
    source = verify(snapshot, auth_key, expected_identity=expected_identity)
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
    create_p.add_argument("--device-id", required=True)
    create_p.add_argument("--owner-sid", required=True)
    create_p.add_argument("--source-git-sha", required=True)
    create_p.add_argument("--auth-key-file", type=Path, required=True)
    verify_p = sub.add_parser("verify")
    verify_p.add_argument("--snapshot", type=Path, required=True)
    verify_p.add_argument("--auth-key-file", type=Path, required=True)
    for parser in (verify_p, drill_p):
        parser.add_argument("--device-id", required=True)
        parser.add_argument("--owner-sid", required=True)
        parser.add_argument("--source-git-sha", required=True)
    drill_p = sub.add_parser("restore-drill")
    drill_p.add_argument("--snapshot", type=Path, required=True)
    drill_p.add_argument("--output-root", type=Path, required=True)
    drill_p.add_argument("--auth-key-file", type=Path, required=True)
    a = ap.parse_args()
    try:
        auth_key = read_auth_key(a.auth_key_file)
        if a.action == "create":
            result = create(a.source_db, a.output_root, device_id=a.device_id,
                            owner_sid=a.owner_sid,
                            source_git_sha=a.source_git_sha, auth_key=auth_key)
        elif a.action == "verify":
            result = verify(a.snapshot, auth_key, expected_identity={
                "device_id": a.device_id, "owner_sid": a.owner_sid,
                "source_git_sha": a.source_git_sha})
        else:
            result = restore_drill(a.snapshot, a.output_root, auth_key,
                                   expected_identity={
                                       "device_id": a.device_id,
                                       "owner_sid": a.owner_sid,
                                       "source_git_sha": a.source_git_sha})
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (SnapshotError, sqlite3.Error, OSError, ValueError) as e:
        print(json.dumps({"status": "FAIL_CLOSED", "reason": str(e)},
                         ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
