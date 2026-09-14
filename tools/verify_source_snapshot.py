#!/usr/bin/env python3
import argparse
import hashlib
import json
import pathlib
import sys
import zipfile


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha(data):
    h = hashlib.sha1()
    h.update("blob {}\0".format(len(data)).encode("ascii"))
    h.update(data)
    return h.hexdigest()


def fail(message):
    raise RuntimeError(message)


def validate(bundle_dir, expected_source_sha):
    receipts = sorted(bundle_dir.glob("SOURCE_SNAPSHOT_RECEIPT_*.json"))
    manifests = sorted(bundle_dir.glob("SOURCE_SNAPSHOT_MANIFEST_*.json"))
    zips = sorted(bundle_dir.glob("SOS_BUILD_SOURCE_*.zip"))
    sums = bundle_dir / "SHA256SUMS_SOURCE.txt"
    if len(receipts) != 1 or len(manifests) != 1 or len(zips) != 1:
        fail("expected exactly one receipt/manifest/zip, got receipt={} manifest={} zip={}".format(
            len(receipts), len(manifests), len(zips)))
    if not sums.is_file() or sums.stat().st_size <= 0:
        fail("SHA256SUMS_SOURCE.txt missing/empty")

    receipt_path = receipts[0]
    manifest_path = manifests[0]
    zip_path = zips[0]
    receipt_bytes = receipt_path.read_bytes()
    manifest_bytes = manifest_path.read_bytes()
    receipt = json.loads(receipt_bytes.decode("utf-8"))
    manifest = json.loads(manifest_bytes.decode("utf-8"))

    if receipt.get("schemaVersion") != 1 or receipt.get("kind") != "SOS_SOURCE_SNAPSHOT_RECEIPT" or receipt.get("result") != "PASS":
        fail("receipt contract mismatch")
    if manifest.get("schemaVersion") != 1 or manifest.get("kind") != "SOS_VERIFIED_BUILD_SOURCE_SNAPSHOT":
        fail("manifest contract mismatch")
    source_sha = manifest.get("sourceCommit")
    if not isinstance(source_sha, str) or len(source_sha) != 40 or any(c not in "0123456789abcdef" for c in source_sha):
        fail("manifest sourceCommit is not a full lowercase Git SHA")
    if expected_source_sha and source_sha != expected_source_sha:
        fail("source SHA mismatch: {} != {}".format(source_sha, expected_source_sha))
    if receipt.get("sourceCommit") != source_sha:
        fail("receipt/manifest sourceCommit mismatch")
    if receipt.get("rootTree") != manifest.get("rootTree"):
        fail("receipt/manifest rootTree mismatch")
    if receipt.get("manifestFile") != manifest_path.name or receipt.get("zipFile") != zip_path.name:
        fail("receipt filenames do not bind to actual bundle files")

    manifest_sha = sha256_bytes(manifest_bytes)
    zip_sha = sha256_file(zip_path)
    receipt_sha = sha256_bytes(receipt_bytes)
    if receipt.get("manifestSha256") != manifest_sha:
        fail("manifest SHA-256 mismatch")
    if receipt.get("zipSha256") != zip_sha:
        fail("ZIP SHA-256 mismatch")

    sum_lines = [line.strip() for line in sums.read_text(encoding="utf-8").splitlines() if line.strip()]
    expected_sums = {
        zip_path.name: zip_sha,
        manifest_path.name: manifest_sha,
        receipt_path.name: receipt_sha,
    }
    parsed = {}
    for line in sum_lines:
        parts = line.split(None, 1)
        if len(parts) != 2:
            fail("invalid SHA256SUMS line: {!r}".format(line))
        digest, name = parts[0], parts[1].strip().lstrip("*")
        parsed[name] = digest
    if parsed != expected_sums:
        fail("SHA256SUMS set mismatch: parsed={} expected={}".format(sorted(parsed), sorted(expected_sums)))

    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        fail("manifest files list missing/empty")
    expected_members = [entry["path"] for entry in files] + ["_SOS_SOURCE_MANIFEST.json"]
    if len(expected_members) != len(set(expected_members)):
        fail("duplicate member path in manifest")
    with zipfile.ZipFile(str(zip_path), "r") as zf:
        if zf.testzip() is not None:
            fail("ZIP CRC check failed")
        if zf.namelist() != expected_members:
            fail("ZIP member order/set does not match manifest")
        if zf.read("_SOS_SOURCE_MANIFEST.json") != manifest_bytes:
            fail("embedded manifest differs from sidecar manifest")
        for entry in files:
            path = entry.get("path")
            blob_sha = entry.get("blobSha")
            size = entry.get("size")
            if not isinstance(path, str) or not isinstance(blob_sha, str) or not isinstance(size, int):
                fail("invalid manifest file entry")
            data = zf.read(path)
            if len(data) != size:
                fail("size mismatch: {}".format(path))
            actual_blob = git_blob_sha(data)
            if actual_blob != blob_sha:
                fail("Git blob mismatch: {} {} != {}".format(path, actual_blob, blob_sha))

    if receipt.get("fileCount") != len(files):
        fail("receipt fileCount mismatch")
    verification = receipt.get("verification") or {}
    for key in ("sourceResolvedExact", "gitBlobVerifiedBeforeWrite", "zipReadBackVerified", "memberSetExact", "embeddedManifestExact"):
        if verification.get(key) is not True:
            fail("receipt verification bit missing/not true: {}".format(key))

    return {
        "result": "PASS",
        "sourceCommit": source_sha,
        "rootTree": manifest.get("rootTree"),
        "fileCount": len(files),
        "zipSha256": zip_sha,
        "manifestSha256": manifest_sha,
        "receiptSha256": receipt_sha,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle-dir", required=True)
    ap.add_argument("--expected-source-sha")
    args = ap.parse_args()
    if args.expected_source_sha:
        s = args.expected_source_sha
        if len(s) != 40 or any(c not in "0123456789abcdef" for c in s):
            print("SOURCE_SNAPSHOT_VERIFY_FAIL: --expected-source-sha must be a lowercase full 40-char Git SHA", file=sys.stderr)
            return 2
    try:
        result = validate(pathlib.Path(args.bundle_dir).resolve(), args.expected_source_sha)
    except Exception as exc:
        print("SOURCE_SNAPSHOT_VERIFY_FAIL: {}".format(exc), file=sys.stderr)
        return 2
    print("SOURCE_SNAPSHOT_VERIFY_PASS=1")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
