#!/usr/bin/env python3
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

KIND = "SOS_VERIFIED_GIT_EXECUTION_BUNDLE"
REF_PREFIX = "refs/sos-bundle/"


def run_git(repo, *args, binary=False):
    cmd = ["git"]
    if repo is not None:
        cmd += ["-C", str(repo)]
    cmd += list(args)
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=not binary, check=False)
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace") if binary else p.stderr
        raise RuntimeError("{} failed: {}".format(" ".join(cmd), err.strip()))
    return p.stdout


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_sha(value):
    return isinstance(value, str) and len(value) == 40 and all(c in "0123456789abcdef" for c in value)


def export_bundle(repo, source_sha, out_dir):
    resolved = run_git(repo, "rev-parse", "{}^{{commit}}".format(source_sha)).strip()
    if resolved != source_sha:
        raise RuntimeError("source SHA mismatch: requested={} resolved={}".format(source_sha, resolved))
    root_tree = run_git(repo, "rev-parse", "{}^{{tree}}".format(source_sha)).strip()
    bundle_ref = REF_PREFIX + source_sha
    existing = subprocess.run(["git", "-C", str(repo), "show-ref", "--verify", "--hash", bundle_ref],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False)
    created_ref = False
    if existing.returncode == 0:
        if existing.stdout.strip() != source_sha:
            raise RuntimeError("temporary bundle ref already exists at a different SHA")
    else:
        run_git(repo, "update-ref", bundle_ref, source_sha)
        created_ref = True

    out_dir.mkdir(parents=True, exist_ok=True)
    short = source_sha[:12]
    bundle_path = out_dir / "SOS_RC_EXECUTION_{}.bundle".format(short)
    temp_path = out_dir / (bundle_path.name + ".tmp")
    receipt_path = out_dir / "GIT_BUNDLE_RECEIPT_{}.json".format(short)
    sums_path = out_dir / "SHA256SUMS_GIT_BUNDLE.txt"
    for path in (temp_path, bundle_path, receipt_path, sums_path):
        if path.exists():
            path.unlink()

    try:
        run_git(repo, "bundle", "create", str(temp_path), bundle_ref)
        run_git(repo, "bundle", "verify", str(temp_path))
        heads = run_git(repo, "bundle", "list-heads", str(temp_path)).splitlines()
        exact_line = "{} {}".format(source_sha, bundle_ref)
        if heads != [exact_line]:
            raise RuntimeError("bundle heads mismatch: expected {!r}, got {!r}".format(exact_line, heads))

        with tempfile.TemporaryDirectory(prefix="sos-bundle-verify-") as td:
            td_path = pathlib.Path(td)
            run_git(None, "init", "--quiet", str(td_path))
            fetched = run_git(td_path, "fetch", "--quiet", str(temp_path), bundle_ref).strip()
            fetched_sha = run_git(td_path, "rev-parse", "FETCH_HEAD").strip()
            if fetched_sha != source_sha:
                raise RuntimeError("bundle fetch SHA mismatch: {} != {}".format(fetched_sha, source_sha))
            fetched_tree = run_git(td_path, "rev-parse", "{}^{{tree}}".format(fetched_sha)).strip()
            if fetched_tree != root_tree:
                raise RuntimeError("bundle root tree mismatch: {} != {}".format(fetched_tree, root_tree))

        temp_path.replace(bundle_path)
    finally:
        if temp_path.exists():
            temp_path.unlink()
        if created_ref:
            subprocess.run(["git", "-C", str(repo), "update-ref", "-d", bundle_ref],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

    bundle_sha = sha256_file(bundle_path)
    receipt = {
        "schemaVersion": 1,
        "kind": KIND,
        "result": "PASS",
        "repository": "michaels7482-commits/11",
        "sourceCommit": source_sha,
        "rootTree": root_tree,
        "bundleRef": bundle_ref,
        "bundleFile": bundle_path.name,
        "bundleSha256": bundle_sha,
        "verification": {
            "sourceResolvedExact": True,
            "gitBundleVerifyPass": True,
            "singleExpectedHead": True,
            "offlineFetchExactSha": True,
            "offlineFetchExactRootTree": True,
        },
    }
    receipt_bytes = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode("utf-8")
    receipt_path.write_bytes(receipt_bytes)
    receipt_sha = hashlib.sha256(receipt_bytes).hexdigest()
    sums_path.write_bytes(("{}  {}\n{}  {}\n".format(
        bundle_sha, bundle_path.name, receipt_sha, receipt_path.name)).encode("utf-8"))

    print("GIT_BUNDLE_PASS=1")
    print("SOURCE_SHA={}".format(source_sha))
    print("ROOT_TREE={}".format(root_tree))
    print("BUNDLE={}".format(bundle_path))
    print("BUNDLE_SHA256={}".format(bundle_sha))
    print("RECEIPT={}".format(receipt_path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    if not validate_sha(args.source_sha):
        print("GIT_BUNDLE_FAIL: --source-sha must be a lowercase full 40-char Git SHA", file=sys.stderr)
        return 2
    try:
        repo = pathlib.Path(args.repo).resolve()
        export_bundle(repo, args.source_sha, pathlib.Path(args.output_dir).resolve())
    except Exception as exc:
        print("GIT_BUNDLE_FAIL: {}".format(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
