#!/usr/bin/env python3
"""
Fail-closed materializer/verifier for an SOS exact-RC transport capsule.

This utility intentionally has no network dependencies. It verifies the capsule
index/chunks, reconstructs exact file bytes and modes, proves every Git blob,
proves the complete Git tree and raw commit object, and leaves a clean Git
worktree at the exact immutable RC SHA.

It is controller tooling only; it does not modify product bytes.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from typing import Any, Dict, List, NoReturn, Optional, Set, Tuple


def die(message: str) -> NoReturn:
    raise SystemExit("SOS CAPSULE FAIL: " + message)


def git_object_sha(kind: str, data: bytes) -> str:
    header = ("{} {}\0".format(kind, len(data))).encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def run_git(repo: Path, *args: str, **kwargs: Any) -> str:
    input_bytes = kwargs.get("input_bytes")
    if input_bytes is not None and not isinstance(input_bytes, bytes):
        die("run_git input_bytes must be bytes")
    proc = subprocess.run(
        ["git", "-C", str(repo)] + list(args),
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", "replace").strip()
        die("git {} failed: {}".format(" ".join(args), stderr))
    return proc.stdout.decode("utf-8", "replace").strip()


def safe_relative_path(raw: str) -> Path:
    p = Path(raw)
    if p.is_absolute() or not raw or "\x00" in raw:
        die("unsafe path: {!r}".format(raw))
    if any(part in ("", ".", "..") for part in p.parts):
        die("unsafe path components: {!r}".format(raw))
    if "\\" in raw:
        die("backslash path rejected: {!r}".format(raw))
    return p


def load_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        die("cannot parse {}: {}".format(path, exc))


def verify_and_collect(capsule_dir: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    index_path = capsule_dir / "index.json"
    if not index_path.is_file():
        die("missing index: {}".format(index_path))
    index = load_json(index_path)

    if index.get("schemaVersion") != 1 or index.get("kind") != "SOS_EXACT_RC_CAPSULE_INDEX":
        die("unsupported capsule index schema/kind")

    target = index.get("target")
    if not isinstance(target, dict):
        die("index.target missing")

    target_sha = str(target.get("sha", ""))
    target_tree = str(target.get("tree", ""))
    target_ref = str(target.get("ref", ""))
    raw_commit = target.get("rawCommitContent")
    if len(target_sha) != 40 or len(target_tree) != 40 or not isinstance(raw_commit, str):
        die("invalid target SHA/tree/rawCommitContent")
    if (
        not target_ref.startswith("build/sos-rc-")
        or not target_ref.endswith("-" + target_sha)
        or target_ref.startswith("/")
        or ".." in target_ref
        or "\\" in target_ref
    ):
        die("invalid/non-canonical frozen target ref: {!r}".format(target_ref))

    if git_object_sha("commit", raw_commit.encode("utf-8")) != target_sha:
        die("raw commit bytes do not hash to target SHA")

    chunks = index.get("chunks")
    if not isinstance(chunks, list) or len(chunks) != int(index.get("chunkCount", -1)):
        die("chunk list/count mismatch")

    entries = []  # type: List[Dict[str, Any]]
    expected_start = 0
    for n, meta in enumerate(chunks):
        if not isinstance(meta, dict):
            die("chunk metadata {} is not an object".format(n))
        rel = safe_relative_path(str(meta.get("path", "")))
        chunk_path = capsule_dir / rel.name
        if not chunk_path.is_file():
            die("missing chunk file: {}".format(chunk_path))

        raw = chunk_path.read_bytes()
        actual_chunk_sha = git_object_sha("blob", raw)
        expected_chunk_sha = str(meta.get("blobSha", ""))
        if actual_chunk_sha != expected_chunk_sha:
            die(
                "{}: blob SHA mismatch {} != {}".format(
                    chunk_path.name, actual_chunk_sha, expected_chunk_sha
                )
            )

        chunk = load_json(chunk_path)
        if chunk.get("schemaVersion") != 1 or chunk.get("kind") != "SOS_EXACT_RC_CAPSULE_CHUNK":
            die("{}: schema/kind mismatch".format(chunk_path.name))
        if int(chunk.get("chunk", -1)) != n:
            die("{}: chunk ordinal mismatch".format(chunk_path.name))
        if int(chunk.get("start", -1)) != expected_start or int(meta.get("start", -1)) != expected_start:
            die("{}: start offset mismatch".format(chunk_path.name))

        chunk_entries = chunk.get("entries")
        if not isinstance(chunk_entries, list):
            die("{}: entries missing".format(chunk_path.name))
        expected_count = int(meta.get("count", -1))
        if int(chunk.get("count", -1)) != expected_count or len(chunk_entries) != expected_count:
            die("{}: entry count mismatch".format(chunk_path.name))
        if chunk.get("targetSha") != target_sha or chunk.get("targetTree") != target_tree:
            die("{}: target identity mismatch".format(chunk_path.name))

        entries.extend(chunk_entries)
        expected_start += expected_count

    if len(entries) != int(index.get("blobCount", -1)):
        die(
            "total entry count mismatch: {} != {}".format(
                len(entries), index.get("blobCount")
            )
        )

    seen = set()  # type: Set[str]
    source_bytes = 0
    for entry in entries:
        if not isinstance(entry, dict):
            die("non-object entry")
        raw_path = str(entry.get("path", ""))
        safe_relative_path(raw_path)
        if raw_path in seen:
            die("duplicate path: {}".format(raw_path))
        seen.add(raw_path)

        mode = str(entry.get("mode", ""))
        if mode not in ("100644", "100755"):
            die("{}: unsupported mode {}".format(raw_path, mode))

        content = entry.get("content")
        if not isinstance(content, str):
            die("{}: non-text content unsupported by this capsule".format(raw_path))
        data = content.encode("utf-8")
        declared_size = int(entry.get("size", -1))
        if len(data) != declared_size:
            die("{}: size mismatch {} != {}".format(raw_path, len(data), declared_size))
        source_bytes += len(data)

        expected_blob = str(entry.get("blobSha", ""))
        actual_blob = git_object_sha("blob", data)
        if actual_blob != expected_blob:
            die(
                "{}: Git blob mismatch {} != {}".format(
                    raw_path, actual_blob, expected_blob
                )
            )

    if source_bytes != int(index.get("sourceBytes", -1)):
        die(
            "source byte total mismatch: {} != {}".format(
                source_bytes, index.get("sourceBytes")
            )
        )

    return index, entries


def materialize(index: Dict[str, Any], entries: List[Dict[str, Any]], dest: Path) -> None:
    target = index["target"]
    target_sha = str(target["sha"])
    target_tree = str(target["tree"])
    target_ref = str(target["ref"])
    raw_commit = str(target["rawCommitContent"]).encode("utf-8")

    if dest.exists():
        if not dest.is_dir():
            die("destination is not a directory: {}".format(dest))
        if any(dest.iterdir()):
            die("destination must be empty: {}".format(dest))
    else:
        dest.mkdir(parents=True)

    for entry in entries:
        rel = safe_relative_path(str(entry["path"]))
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        data = str(entry["content"]).encode("utf-8")
        out.write_bytes(data)
        os.chmod(out, 0o755 if str(entry["mode"]) == "100755" else 0o644)

        actual = git_object_sha("blob", out.read_bytes())
        if actual != str(entry["blobSha"]):
            die("{}: post-write blob SHA mismatch".format(rel))

    run_git(dest, "init", "-q")
    run_git(dest, "config", "core.autocrlf", "false")
    run_git(dest, "config", "core.filemode", "true")

    # Do NOT use git add here. The frozen tree intentionally contains a small
    # set of historical CRLF .cmd blobs while .gitattributes says text=auto.
    # A normal add can run clean filters/line-ending normalization and silently
    # stage different blob bytes. Write each already-proven raw blob directly
    # and bind that exact object+mode+path into the index instead.
    for entry in entries:
        rel = str(entry["path"])
        data = str(entry["content"]).encode("utf-8")
        expected_blob = str(entry["blobSha"])
        written_blob = run_git(
            dest, "hash-object", "-w", "--stdin", input_bytes=data
        )
        if written_blob != expected_blob:
            die(
                "{}: written raw blob mismatch {} != {}".format(
                    rel, written_blob, expected_blob
                )
            )
        cacheinfo = "{},{},{}".format(entry["mode"], written_blob, rel)
        run_git(dest, "update-index", "--add", "--cacheinfo", cacheinfo)

    actual_tree = run_git(dest, "write-tree")
    if actual_tree != target_tree:
        die("tree mismatch {} != {}".format(actual_tree, target_tree))

    written_commit = run_git(
        dest, "hash-object", "-t", "commit", "-w", "--stdin", input_bytes=raw_commit
    )
    if written_commit != target_sha:
        die("commit mismatch {} != {}".format(written_commit, target_sha))

    # The canonical provider assertion binds frozen P4 to the immutable RC ref
    # name itself. Reconstruct that exact local ref rather than a helper branch
    # such as "exact-rc"; otherwise assert_provider_checkout.sh correctly fails
    # before Gradle even when the source tree bytes are perfect.
    local_ref = "refs/heads/" + target_ref
    run_git(dest, "update-ref", local_ref, target_sha)
    run_git(dest, "symbolic-ref", "HEAD", local_ref)

    head = run_git(dest, "rev-parse", "HEAD")
    tree = run_git(dest, "rev-parse", "HEAD^{tree}")
    actual_ref = run_git(dest, "symbolic-ref", "--quiet", "--short", "HEAD")
    if head != target_sha or tree != target_tree or actual_ref != target_ref:
        die(
            "HEAD/tree/ref read-back mismatch: head={} tree={} ref={}".format(
                head, tree, actual_ref
            )
        )

    status = run_git(dest, "status", "--porcelain=v1", "--untracked-files=all")
    if status:
        die("materialized worktree/index is not clean: " + status.replace("\n", " | "))

    print("SOS_CAPSULE_PASS source_sha={}".format(target_sha))
    print("source_tree={}".format(target_tree))
    print("source_ref={}".format(target_ref))
    print("files={}".format(len(entries)))
    print("source_bytes={}".format(index["sourceBytes"]))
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
        "SOS_CAPSULE_STATIC_PASS source_sha={} tree={} chunks={} files={} bytes={}".format(
            target["sha"],
            target["tree"],
            index["chunkCount"],
            len(entries),
            index["sourceBytes"],
        )
    )

    if args.dest:
        materialize(index, entries, Path(args.dest).resolve())


if __name__ == "__main__":
    main()
