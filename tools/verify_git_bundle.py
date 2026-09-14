#!/usr/bin/env python3
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

KIND = "SOS_VERIFIED_GIT_EXECUTION_BUNDLE"
REF_PREFIX = "refs/sos-bundle/"


def run_git(repo, *args):
    cmd = ["git"]
    if repo is not None:
        cmd += ["-C", str(repo)]
    cmd += list(args)
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError("{} failed: {}".format(" ".join(cmd), p.stderr.strip()))
    return p.stdout


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def valid_sha(value):
    return isinstance(value, str) and len(value) == 40 and all(c in "0123456789abcdef" for c in value)


def fail(message):
    raise RuntimeError(message)


def validate(bundle_dir, expected_source_sha=None, expected_root_tree=None):
    bundles = sorted(bundle_dir.glob("SOS_RC_EXECUTION_*.bundle"))
    receipts = sorted(bundle_dir.glob("GIT_BUNDLE_RECEIPT_*.json"))
    sums_path = bundle_dir / "SHA256SUMS_GIT_BUNDLE.txt"
    if len(bundles) != 1 or len(receipts) != 1:
        fail("expected exactly one Git bundle and receipt, got bundle={} receipt={}".format(len(bundles), len(receipts)))
    if not sums_path.is_file() or sums_path.stat().st_size <= 0:
        fail("SHA256SUMS_GIT_BUNDLE.txt missing/empty")

    bundle_path = bundles[0]
    receipt_path = receipts[0]
    receipt_bytes = receipt_path.read_bytes()
    receipt = json.loads(receipt_bytes.decode("utf-8"))
    if receipt.get("schemaVersion") != 1 or receipt.get("kind") != KIND or receipt.get("result") != "PASS":
        fail("Git bundle receipt contract mismatch")
    source_sha = receipt.get("sourceCommit")
    root_tree = receipt.get("rootTree")
    if not valid_sha(source_sha) or not valid_sha(root_tree):
        fail("receipt sourceCommit/rootTree is not a full lowercase SHA")
    if expected_source_sha and source_sha != expected_source_sha:
        fail("source SHA mismatch: {} != {}".format(source_sha, expected_source_sha))
    if expected_root_tree and root_tree != expected_root_tree:
        fail("root tree mismatch: {} != {}".format(root_tree, expected_root_tree))
    expected_ref = REF_PREFIX + source_sha
    if receipt.get("bundleRef") != expected_ref or receipt.get("bundleFile") != bundle_path.name:
        fail("receipt does not bind exact ref/file")

    bundle_sha = sha256_file(bundle_path)
    receipt_sha = sha256_bytes(receipt_bytes)
    if receipt.get("bundleSha256") != bundle_sha:
        fail("bundle SHA-256 mismatch")

    parsed = {}
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            fail("invalid SHA256SUMS_GIT_BUNDLE line: {!r}".format(line))
        parsed[parts[1].strip().lstrip("*")] = parts[0]
    expected_sums = {bundle_path.name: bundle_sha, receipt_path.name: receipt_sha}
    if parsed != expected_sums:
        fail("Git bundle SHA256SUMS set mismatch")

    with tempfile.TemporaryDirectory(prefix="sos-git-bundle-validator-") as td:
        repo = pathlib.Path(td)
        run_git(None, "init", "--quiet", str(repo))
        run_git(repo, "bundle", "verify", str(bundle_path))
        heads = run_git(repo, "bundle", "list-heads", str(bundle_path)).splitlines()
        exact_line = "{} {}".format(source_sha, expected_ref)
        if heads != [exact_line]:
            fail("bundle head mismatch: expected {!r}, got {!r}".format(exact_line, heads))
        run_git(repo, "fetch", "--quiet", str(bundle_path), expected_ref)
        fetched_sha = run_git(repo, "rev-parse", "FETCH_HEAD").strip()
        if fetched_sha != source_sha:
            fail("offline fetch SHA mismatch: {} != {}".format(fetched_sha, source_sha))
        fetched_tree = run_git(repo, "rev-parse", "{}^{{tree}}".format(fetched_sha)).strip()
        if fetched_tree != root_tree:
            fail("offline fetch root tree mismatch: {} != {}".format(fetched_tree, root_tree))

    verification = receipt.get("verification") or {}
    for key in ("sourceResolvedExact", "gitBundleVerifyPass", "singleExpectedHead", "offlineFetchExactSha", "offlineFetchExactRootTree"):
        if verification.get(key) is not True:
            fail("receipt verification bit missing/not true: {}".format(key))

    return {"result": "PASS", "sourceCommit": source_sha, "rootTree": root_tree,
            "bundleSha256": bundle_sha, "receiptSha256": receipt_sha}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle-dir", required=True)
    ap.add_argument("--expected-source-sha")
    ap.add_argument("--expected-root-tree")
    args = ap.parse_args()
    for label, value in (("source SHA", args.expected_source_sha), ("root tree", args.expected_root_tree)):
        if value and not valid_sha(value):
            print("GIT_BUNDLE_VERIFY_FAIL: expected {} must be a lowercase full 40-char SHA".format(label), file=sys.stderr)
            return 2
    try:
        result = validate(pathlib.Path(args.bundle_dir).resolve(), args.expected_source_sha, args.expected_root_tree)
    except Exception as exc:
        print("GIT_BUNDLE_VERIFY_FAIL: {}".format(exc), file=sys.stderr)
        return 2
    print("GIT_BUNDLE_VERIFY_PASS=1")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
