#!/usr/bin/env python3
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

KIND = "SOS_EXACT_GIT_SNAPSHOT_CAPSULE"
ALLOWED_TYPES = {"commit", "tree", "blob"}
MAX_OBJECTS = 10000
MAX_OBJECT_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024


def fail(msg):
    raise RuntimeError(msg)


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd=None, data=None, binary=False, check=True):
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=(not binary and data is None), check=False)
    if check and p.returncode != 0:
        stderr = p.stderr.decode("utf-8", "replace") if isinstance(p.stderr, bytes) else p.stderr
        fail("command failed [{}]: {}".format(" ".join(map(str, cmd)), (stderr or "").strip()))
    return p


def safe_member(name):
    normalized = name.replace("\\", "/")
    pp = pathlib.PurePosixPath(normalized)
    return bool(pp.parts) and not pp.is_absolute() and ".." not in pp.parts


def read_capsule(capsule):
    capsule = capsule.resolve()
    if not capsule.is_file() or capsule.stat().st_size <= 0:
        fail("capsule missing/empty: {}".format(capsule))
    archive_sha = sha256_file(capsule)
    with zipfile.ZipFile(str(capsule), "r") as zf:
        infos = zf.infolist()
        if not infos or len(infos) > MAX_OBJECTS + 10:
            fail("unexpected ZIP member count: {}".format(len(infos)))
        total = 0
        names = set()
        for info in infos:
            if not safe_member(info.filename):
                fail("unsafe ZIP path: {}".format(info.filename))
            if info.filename in names:
                fail("duplicate ZIP member: {}".format(info.filename))
            names.add(info.filename)
            if info.file_size < 0 or info.file_size > MAX_OBJECT_BYTES:
                fail("ZIP member too large: {}".format(info.filename))
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                fail("capsule exceeds uncompressed safety limit")
        if "CAPSULE_MANIFEST.json" not in names:
            fail("CAPSULE_MANIFEST.json missing")
        bad = zf.testzip()
        if bad:
            fail("ZIP CRC failure: {}".format(bad))
        manifest_bytes = zf.read("CAPSULE_MANIFEST.json")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        objects = manifest.get("objects") or []
        if manifest.get("schemaVersion") != 1 or manifest.get("kind") != KIND or manifest.get("result") != "PASS":
            fail("capsule manifest contract mismatch")
        if len(objects) <= 0 or len(objects) > MAX_OBJECTS:
            fail("invalid object count in manifest")
        if manifest.get("objectCount") != len(objects):
            fail("manifest objectCount mismatch")
        expected_names = {"CAPSULE_MANIFEST.json"}
        payload = []
        seen = set()
        for item in objects:
            sha = item.get("sha")
            typ = item.get("type")
            size = item.get("size")
            if not valid_sha(sha) or typ not in ALLOWED_TYPES or not isinstance(size, int) or size < 0:
                fail("invalid object manifest entry")
            identity = (sha, typ)
            if identity in seen:
                fail("duplicate object identity in manifest: {} {}".format(typ, sha))
            seen.add(identity)
            name = "objects/{}/{}".format(typ, sha)
            expected_names.add(name)
            if name not in names:
                fail("capsule object missing: {}".format(name))
            data = zf.read(name)
            if len(data) != size:
                fail("object byte size mismatch: {}".format(sha))
            payload.append((sha, typ, data))
        extra = names - expected_names
        if extra:
            fail("unexpected capsule members: {}".format(sorted(extra)))
    return archive_sha, manifest, payload


def reachable_snapshot_objects(repo, source_sha, root_tree):
    reachable = {(source_sha, "commit"), (root_tree, "tree")}
    raw = run(["git", "-C", str(repo), "ls-tree", "-r", "-t", "-z", source_sha], binary=True).stdout
    blob_count = 0
    for record in raw.split(b"\0"):
        if not record:
            continue
        meta, _path = record.split(b"\t", 1)
        mode_b, typ_b, sha_b = meta.split(b" ", 2)
        mode = mode_b.decode("ascii")
        typ = typ_b.decode("ascii")
        sha = sha_b.decode("ascii")
        if typ == "commit" or mode == "160000":
            fail("restored snapshot unexpectedly contains a gitlink/submodule")
        if typ not in ("tree", "blob") or not valid_sha(sha):
            fail("unexpected restored tree entry")
        reachable.add((sha, typ))
        if typ == "blob":
            blob_count += 1
    return reachable, blob_count


def materialize(capsule, destination, expected_sha=None, expected_tree=None):
    archive_sha, manifest, objects = read_capsule(capsule)
    source_sha = manifest.get("sourceCommit")
    root_tree = manifest.get("rootTree")
    if not valid_sha(source_sha) or not valid_sha(root_tree):
        fail("manifest sourceCommit/rootTree invalid")
    if expected_sha and source_sha != expected_sha:
        fail("source SHA mismatch: {} != {}".format(source_sha, expected_sha))
    if expected_tree and root_tree != expected_tree:
        fail("root tree mismatch: {} != {}".format(root_tree, expected_tree))
    if manifest.get("ancestorsIncluded") is not False:
        fail("capsule must explicitly exclude ancestors")
    commit_objects = [(sha, typ) for sha, typ, _data in objects if typ == "commit"]
    if commit_objects != [(source_sha, "commit")]:
        fail("capsule must contain exactly one commit object: the source commit")

    destination = destination.resolve()
    if destination.exists():
        shutil.rmtree(str(destination))
    destination.mkdir(parents=True)
    run(["git", "init", "--quiet", str(destination)])
    actual = set()
    for sha, typ, data in objects:
        p = run(["git", "-C", str(destination), "hash-object", "-t", typ, "-w", "--stdin"],
                data=data, binary=True)
        got = p.stdout.decode("ascii").strip()
        if got != sha:
            fail("object identity mismatch: expected {} got {}".format(sha, got))
        actual.add((sha, typ))
    expected = {(sha, typ) for sha, typ, _data in objects}
    if actual != expected:
        fail("materialized object set mismatch")

    run(["git", "-C", str(destination), "update-ref", "refs/heads/exact", source_sha])
    run(["git", "-C", str(destination), "symbolic-ref", "HEAD", "refs/heads/exact"])
    run(["git", "-C", str(destination), "reset", "--hard", "--quiet", source_sha])
    head = run(["git", "-C", str(destination), "rev-parse", "HEAD"]).stdout.strip()
    tree = run(["git", "-C", str(destination), "rev-parse", "HEAD^{tree}"]).stdout.strip()
    status = run(["git", "-C", str(destination), "status", "--porcelain=v1", "--untracked-files=all"]).stdout.strip()
    if head != source_sha:
        fail("restored HEAD mismatch")
    if tree != root_tree:
        fail("restored root tree mismatch")
    if status:
        fail("restored worktree is dirty: {}".format(status[:500]))

    reachable, blob_count = reachable_snapshot_objects(destination, source_sha, root_tree)
    if reachable != expected:
        extra = sorted(expected - reachable)
        missing = sorted(reachable - expected)
        fail("capsule object closure mismatch: extra={} missing={}".format(extra[:8], missing[:8]))
    if blob_count != manifest.get("trackedFileCount"):
        fail("manifest trackedFileCount does not match snapshot blob count")

    commit_raw = run(["git", "-C", str(destination), "cat-file", "commit", source_sha]).stdout
    parents = []
    for line in commit_raw.splitlines():
        if line.startswith("parent "):
            parent = line.split(None, 1)[1].strip()
            if valid_sha(parent):
                parents.append(parent)
    manifest_parents = manifest.get("excludedParentCommits") or []
    if parents != manifest_parents:
        fail("excluded parent list mismatch")
    for parent in parents:
        p = run(["git", "-C", str(destination), "cat-file", "-e", parent + "^{commit}"], check=False)
        if p.returncode == 0:
            fail("ancestor object unexpectedly present: {}".format(parent))

    tracked = run(["git", "-C", str(destination), "ls-files", "-z"], binary=True).stdout.split(b"\0")
    tracked = [x for x in tracked if x]
    if len(tracked) != manifest.get("trackedFileCount"):
        fail("tracked file count mismatch")

    return {
        "schemaVersion": 1,
        "kind": "SOS_EXACT_GIT_CAPSULE_RESTORE_RECEIPT",
        "result": "PASS",
        "sourceCommit": source_sha,
        "rootTree": root_tree,
        "capsuleSha256": archive_sha,
        "objectCount": len(objects),
        "trackedFileCount": len(tracked),
        "ancestorsIncluded": False,
        "excludedParentCommits": parents,
        "objectClosureExact": True,
        "headExact": True,
        "rootTreeExact": True,
        "worktreeClean": True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capsule", required=True)
    ap.add_argument("--restore-to")
    ap.add_argument("--expected-source-sha")
    ap.add_argument("--expected-root-tree")
    ap.add_argument("--receipt")
    args = ap.parse_args()
    for value in (args.expected_source_sha, args.expected_root_tree):
        if value and not valid_sha(value):
            print("EXACT_GIT_CAPSULE_RESTORE_FAIL: expected SHA values must be lowercase full 40-char SHA", file=sys.stderr)
            return 2
    temp = None
    try:
        if args.restore_to:
            dest = pathlib.Path(args.restore_to)
        else:
            temp = tempfile.TemporaryDirectory(prefix="sos-exact-git-capsule-")
            dest = pathlib.Path(temp.name) / "repo"
        receipt = materialize(pathlib.Path(args.capsule), dest, args.expected_source_sha, args.expected_root_tree)
        if args.receipt:
            pathlib.Path(args.receipt).write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print("EXACT_GIT_CAPSULE_RESTORE_PASS=1")
        print(json.dumps(receipt, sort_keys=True))
        if args.restore_to:
            print("RESTORED_REPO={}".format(dest.resolve()))
    except Exception as exc:
        print("EXACT_GIT_CAPSULE_RESTORE_FAIL: {}".format(exc), file=sys.stderr)
        return 2
    finally:
        if temp is not None:
            temp.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
