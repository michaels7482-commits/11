#!/usr/bin/env python3
"""
Fail-closed materializer/verifier for an SOS exact-RC transport capsule.

This utility intentionally has no network dependencies. It verifies the capsule
index/chunks, reconstructs exact file bytes and modes, proves every Git blob,
proves the complete Git tree and raw commit object, and leaves a clean Git
worktree at the exact immutable RC SHA.

It is controller tooling only; it does not modify product bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any


def die(message: str) -> "NoReturn":
    raise SystemExit("SOS CAPSULE FAIL: " + message)


def git_object_sha(kind: str, data: bytes) -> str:
    header = f"{kind} {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def run_git(repo: Path, *args: str, input_bytes: bytes | None = None) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", "replace").strip()
        die(f"git {' '.join(args)} failed: {stderr}")
    return proc.stdout.decode("utf-8", "replace").strip()


def safe_relative_path(raw: str) -> Path:
    p = Path(raw)
    if p.is_absolute() or not raw or "\x00" in raw:
        die(f"unsafe path: {raw!r}")
    if any(part in ("", ".", "..") for part in p.parts):
        die(f"unsafe path components: {raw!r}")
    # Capsule paths are repository-relative POSIX paths.
    if "\\" in raw:
        die(f"backslash path rejected: {raw!r}")
    return p


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        die(f"cannot parse {path}: {exc}")


def verify_and_collect(capsule_dir: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    index_path = capsule_dir / "index.json"
    if not index_path.is_file():
        die(f"missing index: {index_path}")
    index = load_json(index_path)

    if index.get("schemaVersion") != 1 or index.get("kind") != "SOS_EXACT_RC_CAPSULE_INDEX":
        die("unsupported capsule index schema/kind")

    target = index.get("target")
    if not isinstance(target, dict):
        die("index.target missing")

    target_sha = str(target.get("sha", ""))
    target_tree = str(target.get("tree", ""))
    raw_commit = target.get("rawCommitContent")
    if len(target_sha) != 40 or len(target_tree) != 40 or not isinstance(raw_commit, str):
        die("invalid target SHA/tree/rawCommitContent")

    if git_object_sha("commit", raw_commit.encode("utf-8")) != target_sha:
        die("raw commit bytes do not hash to target SHA")

    chunks = index.get("chunks")
    if not isinstance(chunks, list) or len(chunks) != int(index.get("chunkCount", -1)):
        die("chunk list/count mismatch")

    entries: list[dict[str, Any]] = []
    expected_start = 0
    for n, meta in enumerate(chunks):
        if not isinstance(meta, dict):
            die(f"chunk metadata {n} is not an object")
        rel = safe_relative_path(str(meta.get("path", "")))
        # Index paths include the repository prefix; files live beside index.json.
        chunk_path = capsule_dir / rel.name
        if not chunk_path.is_file():
            die(f"missing chunk file: {chunk_path}")

        raw = chunk_path.read_bytes()
        actual_chunk_sha = git_object_sha("blob", raw)
        expected_chunk_sha = str(meta.get("blobSha", ""))
        if actual_chunk_sha != expected_chunk_sha:
            die(f"{chunk_path.name}: blob SHA mismatch {actual_chunk_sha} != {expected_chunk_sha}")

        chunk = load_json(chunk_path)
        if chunk.get("schemaVersion") != 1 or chunk.get("kind") != "SOS_EXACT_RC_CAPSULE_CHUNK":
            die(f"{chunk_path.name}: schema/kind mismatch")
        if int(chunk.get("chunk", -1)) != n:
            die(f"{chunk_path.name}: chunk ordinal mismatch")
        if int(chunk.get("start", -1)) != expected_start or int(meta.get("start", -1)) != expected_start:
            die(f"{chunk_path.name}: start offset mismatch")
        chunk_entries = chunk.get("entries")
        if not isinstance(chunk_entries, list):
            die(f"{chunk_path.name}: entries missing")
        expected_count = int(meta.get("count", -1))
        if int(chunk.get("count", -1)) != expected_count or len(chunk_entries) != expected_count:
            die(f"{chunk_path.name}: entry count mismatch")
        if chunk.get("targetSha") != target_sha or chunk.get("targetTree") != target_tree:
            die(f"{chunk_path.name}: target identity mismatch")
        entries.extend(chunk_entries)
        expected_start += expected_count

    if len(entries) != int(index.get("blobCount", -1)):
        die(f"total entry count mismatch: {len(entries)} != {index.get('blobCount')}")

    seen: set[str] = set()
    source_bytes = 0
    for entry in entries:
        if not isinstance(entry, dict):
            die("non-object entry")
        raw_path = str(entry.get("path", ""))
        safe_relative_path(raw_path)
        if raw_path in seen:
            die(f"duplicate path: {raw_path}")
        seen.add(raw_path)

        mode = str(entry.get("mode", ""))
        if mode not in {"100644", "100755"}:
            die(f"{raw_path}: unsupported mode {mode}")

        content = entry.get("content")
        if not isinstance(content, str):
            die(f"{raw_path}: non-text content unsupported by this capsule")
        data = content.encode("utf-8")
        declared_size = int(entry.get("size", -1))
        if len(data) != declared_size:
            die(f"{raw_path}: size mismatch {len(data)} != {declared_size}")
        source_bytes += len(data)

        expected_blob = str(entry.get("blobSha", ""))
        actual_blob = git_object_sha("blob", data)
        if actual_blob != expected_blob:
            die(f"{raw_path}: Git blob mismatch {actual_blob} != {expected_blob}")

    if source_bytes != int(index.get("sourceBytes", -1)):
        die(f"source byte total mismatch: {source_bytes} != {index.get('sourceBytes')}")

    return index, entries


def materialize(index: dict[str, Any], entries: list[dict[str, Any]], dest: Path) -> None:
    target = index["target"]
    target_sha = str(target["sha"])
    target_tree = str(target["tree"])
    raw_commit = str(target["rawCommitContent"]).encode("utf-8")

    if dest.exists():
        if not dest.is_dir():
            die(f"destination is not a directory: {dest}")
        if any(dest.iterdir()):
            die(f"destination must be empty: {dest}")
    else:
        dest.mkdir(parents=True)

    for entry in entries:
        rel = safe_relative_path(str(entry["path"]))
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        data = str(entry["content"]).encode("utf-8")
        out.write_bytes(data)
        os.chmod(out, 0o755 if str(entry["mode"]) == "100755" else 0o644)

        # Independent file-byte proof before Git index/tree construction.
        actual = git_object_sha("blob", out.read_bytes())
        if actual != str(entry["blobSha"]):
            die(f"{rel}: post-write blob SHA mismatch")

    run_git(dest, "init", "-q")
    run_git(dest, "config", "core.autocrlf", "false")
    run_git(dest, "config", "core.filemode", "true")
    run_git(dest, "add", "-A")

    # Recheck Git's own object calculation for every extracted file.
    for entry in entries:
        rel = str(entry["path"])
        actual = run_git(dest, "hash-object", "--", rel)
        if actual != str(entry["blobSha"]):
            die(f"{rel}: git hash-object mismatch {actual} != {entry['blobSha']}")

    actual_tree = run_git(dest, "write-tree")
    if actual_tree != target_tree:
        die(f"tree mismatch {actual_tree} != {target_tree}")

    written_commit = run_git(dest, "hash-object", "-t", "commit", "-w", "--stdin", input_bytes=raw_commit)
    if written_commit != target_sha:
        die(f"commit mismatch {written_commit} != {target_sha}")

    # Point HEAD at the proven commit without requiring the historical parent object.
    run_git(dest, "update-ref", "refs/heads/exact-rc", target_sha)
    run_git(dest, "symbolic-ref", "HEAD", "refs/heads/exact-rc")

    head = run_git(dest, "rev-parse", "HEAD")
    tree = run_git(dest, "rev-parse", "HEAD^{tree}")
    if head != target_sha or tree != target_tree:
        die("HEAD/tree read-back mismatch")

    status = run_git(dest, "status", "--porcelain=v1", "--untracked-files=all")
    if status:
        die("materialized worktree/index is not clean: " + status.replace("\n", " | "))

    print(f"SOS_CAPSULE_PASS source_sha={target_sha}")
    print(f"source_tree={target_tree}")
    print(f"files={len(entries)}")
    print(f"source_bytes={index['sourceBytes']}")
    print("worktree_clean=1")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--capsule-dir",
        default=str(Path(__file__).resolve().parent / "sos_rc_82e39d0"),
        help="directory containing index.json and chunk_*.json",
    )
    parser.add_argument(
        "--dest",
        help="empty destination directory to materialize exact RC; omit for verification-only",
    )
    args = parser.parse_args()

    capsule_dir = Path(args.capsule_dir).resolve()
    index, entries = verify_and_collect(capsule_dir)

    target = index["target"]
    print(
        "SOS_CAPSULE_STATIC_PASS "
        f"source_sha={target['sha']} tree={target['tree']} "
        f"chunks={index['chunkCount']} files={len(entries)} bytes={index['sourceBytes']}"
    )

    if args.dest:
        materialize(index, entries, Path(args.dest).resolve())


if __name__ == "__main__":
    main()
