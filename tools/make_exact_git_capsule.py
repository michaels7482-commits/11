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
RESTORER_NAME = "RESTORE_EXACT_GIT_CAPSULE.py"


def fail(msg):
    raise RuntimeError(msg)


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def run(repo, *args, binary=False):
    cmd = ["git"]
    if repo is not None:
        cmd += ["-C", str(repo)]
    cmd += list(args)
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=not binary, check=False)
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace") if binary else p.stderr
        fail("{} failed: {}".format(" ".join(cmd), (err or "").strip()))
    return p.stdout


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_object(repo, typ, sha):
    actual = run(repo, "cat-file", "-t", sha).strip()
    if actual != typ:
        fail("object type mismatch for {}: {} != {}".format(sha, actual, typ))
    return run(repo, "cat-file", typ, sha, binary=True)


def parse_snapshot_objects(repo, source_sha):
    source_sha = run(repo, "rev-parse", "{}^{{commit}}".format(source_sha)).strip()
    root_tree = run(repo, "rev-parse", "{}^{{tree}}".format(source_sha)).strip()
    items = {(source_sha, "commit"), (root_tree, "tree")}
    raw = run(repo, "ls-tree", "-r", "-t", "-z", source_sha, binary=True)
    tracked_files = 0
    for record in raw.split(b"\0"):
        if not record:
            continue
        meta, _path = record.split(b"\t", 1)
        mode_b, typ_b, sha_b = meta.split(b" ", 2)
        typ = typ_b.decode("ascii")
        sha = sha_b.decode("ascii")
        mode = mode_b.decode("ascii")
        if typ == "commit" or mode == "160000":
            fail("submodule/gitlink entries are not supported in exact snapshot capsule")
        if typ not in ("tree", "blob") or not valid_sha(sha):
            fail("unexpected Git tree entry type/SHA")
        items.add((sha, typ))
        if typ == "blob":
            tracked_files += 1
    commit_raw = raw_object(repo, "commit", source_sha).decode("utf-8", "surrogateescape")
    parents = []
    for line in commit_raw.splitlines():
        if line.startswith("parent "):
            parent = line.split(None, 1)[1].strip()
            if not valid_sha(parent):
                fail("invalid parent SHA in source commit")
            parents.append(parent)
    return source_sha, root_tree, sorted(items, key=lambda x: (x[1], x[0])), parents, tracked_files


def deterministic_zip(path, manifest_bytes, objects):
    with zipfile.ZipFile(str(path), "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        info = zipfile.ZipInfo("CAPSULE_MANIFEST.json", date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        info.create_system = 3
        zf.writestr(info, manifest_bytes)
        for sha, typ, data in objects:
            info = zipfile.ZipInfo("objects/{}/{}".format(typ, sha), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            zf.writestr(info, data)
    with zipfile.ZipFile(str(path), "r") as zf:
        bad = zf.testzip()
        if bad:
            fail("capsule ZIP CRC failure: {}".format(bad))


def make(repo, source_sha, output_dir, restorer):
    repo = repo.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    source_sha, root_tree, identities, parents, tracked_files = parse_snapshot_objects(repo, source_sha)

    payload = []
    manifest_objects = []
    for sha, typ in identities:
        data = raw_object(repo, typ, sha)
        payload.append((sha, typ, data))
        manifest_objects.append({"sha": sha, "type": typ, "size": len(data)})

    manifest = {
        "schemaVersion": 1,
        "kind": KIND,
        "result": "PASS",
        "repository": "michaels7482-commits/11",
        "sourceCommit": source_sha,
        "rootTree": root_tree,
        "ancestorsIncluded": False,
        "excludedParentCommits": parents,
        "objectCount": len(payload),
        "trackedFileCount": tracked_files,
        "objects": manifest_objects,
        "securityBoundary": "CURRENT_COMMIT_AND_CURRENT_TREE_OBJECTS_ONLY_NO_ANCESTOR_OBJECTS",
    }
    manifest_bytes = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8")
    short = source_sha[:12]
    capsule = output_dir / "SOS_RC_EXACT_GIT_CAPSULE_{}.zip".format(short)
    receipt = output_dir / "EXACT_GIT_CAPSULE_RECEIPT_{}.json".format(short)
    sums = output_dir / "SHA256SUMS_EXACT_GIT_CAPSULE.txt"
    restore_copy = output_dir / RESTORER_NAME
    for p in (capsule, receipt, sums, restore_copy):
        if p.exists():
            p.unlink()
    deterministic_zip(capsule, manifest_bytes, payload)
    shutil.copyfile(str(restorer), str(restore_copy))

    with tempfile.TemporaryDirectory(prefix="sos-capsule-selfcheck-") as td:
        check_receipt = pathlib.Path(td) / "restore.json"
        p = subprocess.run([
            sys.executable, str(restorer), "--capsule", str(capsule),
            "--expected-source-sha", source_sha, "--expected-root-tree", root_tree,
            "--receipt", str(check_receipt),
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        if p.returncode != 0:
            fail("fresh restore self-check failed: {} {}".format(p.stdout.strip(), p.stderr.strip()))
        restored = json.loads(check_receipt.read_text(encoding="utf-8"))
        if restored.get("result") != "PASS" or restored.get("ancestorsIncluded") is not False:
            fail("fresh restore receipt contract mismatch")

    capsule_sha = sha256_file(capsule)
    restorer_sha = sha256_file(restore_copy)
    receipt_data = {
        "schemaVersion": 1,
        "kind": "SOS_EXACT_GIT_CAPSULE_CREATION_RECEIPT",
        "result": "PASS",
        "sourceCommit": source_sha,
        "rootTree": root_tree,
        "capsuleFile": capsule.name,
        "capsuleSha256": capsule_sha,
        "restorerFile": restore_copy.name,
        "restorerSha256": restorer_sha,
        "objectCount": len(payload),
        "trackedFileCount": tracked_files,
        "ancestorsIncluded": False,
        "excludedParentCommits": parents,
        "freshRestoreSelfCheck": "PASS",
    }
    receipt_bytes = (json.dumps(receipt_data, sort_keys=True, indent=2) + "\n").encode("utf-8")
    receipt.write_bytes(receipt_bytes)
    receipt_sha = hashlib.sha256(receipt_bytes).hexdigest()
    sums.write_text(
        "{}  {}\n{}  {}\n{}  {}\n".format(
            capsule_sha, capsule.name, receipt_sha, receipt.name, restorer_sha, restore_copy.name),
        encoding="utf-8")
    print("EXACT_GIT_CAPSULE_PASS=1")
    print("SOURCE_SHA={}".format(source_sha))
    print("ROOT_TREE={}".format(root_tree))
    print("ANCESTORS_INCLUDED=0")
    print("OBJECT_COUNT={}".format(len(payload)))
    print("TRACKED_FILE_COUNT={}".format(tracked_files))
    print("CAPSULE={}".format(capsule))
    print("CAPSULE_SHA256={}".format(capsule_sha))
    print("RESTORER={}".format(restore_copy))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--restorer", default=str(pathlib.Path(__file__).resolve().with_name("restore_exact_git_capsule.py")))
    args = ap.parse_args()
    if not valid_sha(args.source_sha):
        print("EXACT_GIT_CAPSULE_FAIL: --source-sha must be lowercase full 40-char SHA", file=sys.stderr)
        return 2
    try:
        restorer = pathlib.Path(args.restorer).resolve()
        if not restorer.is_file():
            fail("restorer tool missing: {}".format(restorer))
        make(pathlib.Path(args.repo), args.source_sha, pathlib.Path(args.output_dir), restorer)
    except Exception as exc:
        print("EXACT_GIT_CAPSULE_FAIL: {}".format(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
