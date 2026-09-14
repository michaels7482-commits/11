#!/usr/bin/env python3
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import zipfile

SCOPE = ["build.gradle", "settings.gradle", "gradle.properties", "app/build.gradle", "app/src"]
SCHEMA_VERSION = 1
KIND = "SOS_VERIFIED_BUILD_SOURCE_SNAPSHOT"
FIXED_ZIP_DT = (1980, 1, 1, 0, 0, 0)


def run_git(*args, binary=False):
    p = subprocess.run(["git", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=not binary, check=False)
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace") if binary else p.stderr
        raise RuntimeError("git {} failed: {}".format(" ".join(args), err.strip()))
    return p.stdout


def git_blob_sha(data):
    h = hashlib.sha1()
    h.update("blob {}\0".format(len(data)).encode("ascii"))
    h.update(data)
    return h.hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_tree(source_sha):
    raw = run_git("ls-tree", "-r", "-z", "-l", source_sha, "--", *SCOPE, binary=True)
    entries = []
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, path_b = rec.split(b"\t", 1)
        parts = meta.split()
        if len(parts) != 4:
            raise RuntimeError("unexpected ls-tree record: {!r}".format(rec))
        mode_b, typ_b, sha_b, size_b = parts
        if typ_b != b"blob":
            continue
        entries.append({
            "path": path_b.decode("utf-8"),
            "mode": mode_b.decode("ascii"),
            "blobSha": sha_b.decode("ascii"),
            "size": int(size_b),
        })
    entries.sort(key=lambda x: x["path"])
    return entries


def ensure_expected_scope(entries):
    paths = {e["path"] for e in entries}
    required = {"build.gradle", "settings.gradle", "gradle.properties", "app/build.gradle"}
    missing = sorted(required - paths)
    if missing:
        raise RuntimeError("required build files missing from source tree: {}".format(missing))
    if not any(p.startswith("app/src/") for p in paths):
        raise RuntimeError("app/src scope is empty")


def write_bundle(source_sha, out_dir):
    resolved = run_git("rev-parse", "{}^{{commit}}".format(source_sha)).strip()
    if resolved != source_sha:
        raise RuntimeError("source SHA mismatch: requested={} resolved={}".format(source_sha, resolved))
    root_tree = run_git("rev-parse", "{}^{{tree}}".format(source_sha)).strip()
    entries = parse_tree(source_sha)
    ensure_expected_scope(entries)

    out_dir.mkdir(parents=True, exist_ok=True)
    short = source_sha[:12]
    zip_path = out_dir / "SOS_BUILD_SOURCE_{}.zip".format(short)
    manifest_path = out_dir / "SOURCE_SNAPSHOT_MANIFEST_{}.json".format(short)
    receipt_path = out_dir / "SOURCE_SNAPSHOT_RECEIPT_{}.json".format(short)
    sums_path = out_dir / "SHA256SUMS_SOURCE.txt"

    manifest = {
        "schemaVersion": SCHEMA_VERSION,
        "kind": KIND,
        "repository": "michaels7482-commits/11",
        "sourceCommit": source_sha,
        "rootTree": root_tree,
        "scope": "ANDROID_BUILD_SOURCE",
        "scopeRule": "build.gradle, settings.gradle, gradle.properties, app/build.gradle, app/src/**",
        "files": entries,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)

    with zipfile.ZipFile(str(zip_path), "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for e in entries:
            data = run_git("cat-file", "blob", e["blobSha"], binary=True)
            if len(data) != e["size"]:
                raise RuntimeError("size mismatch before ZIP for {}".format(e["path"]))
            actual_blob = git_blob_sha(data)
            if actual_blob != e["blobSha"]:
                raise RuntimeError("Git blob mismatch before ZIP for {}: {} != {}".format(e["path"], actual_blob, e["blobSha"]))
            zi = zipfile.ZipInfo(e["path"], FIXED_ZIP_DT)
            zi.create_system = 3
            mode = int(e["mode"], 8)
            zi.external_attr = (mode & 0xFFFF) << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, data)
        zi = zipfile.ZipInfo("_SOS_SOURCE_MANIFEST.json", FIXED_ZIP_DT)
        zi.create_system = 3
        zi.external_attr = (0o100644 & 0xFFFF) << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(zi, manifest_bytes)

    expected_members = [e["path"] for e in entries] + ["_SOS_SOURCE_MANIFEST.json"]
    with zipfile.ZipFile(str(zip_path), "r") as zf:
        if zf.namelist() != expected_members:
            raise RuntimeError("ZIP member order/set mismatch")
        for e in entries:
            data = zf.read(e["path"])
            if len(data) != e["size"]:
                raise RuntimeError("read-back size mismatch for {}".format(e["path"]))
            actual_blob = git_blob_sha(data)
            if actual_blob != e["blobSha"]:
                raise RuntimeError("read-back Git blob mismatch for {}".format(e["path"]))
        if zf.read("_SOS_SOURCE_MANIFEST.json") != manifest_bytes:
            raise RuntimeError("embedded manifest differs from sidecar manifest")

    zip_sha = sha256_file(zip_path)
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    receipt = {
        "schemaVersion": 1,
        "kind": "SOS_SOURCE_SNAPSHOT_RECEIPT",
        "result": "PASS",
        "sourceCommit": source_sha,
        "rootTree": root_tree,
        "fileCount": len(entries),
        "zipFile": zip_path.name,
        "zipSha256": zip_sha,
        "manifestFile": manifest_path.name,
        "manifestSha256": manifest_sha,
        "verification": {
            "sourceResolvedExact": True,
            "gitBlobVerifiedBeforeWrite": True,
            "zipReadBackVerified": True,
            "memberSetExact": True,
            "embeddedManifestExact": True,
        },
    }
    receipt_bytes = (json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    receipt_path.write_bytes(receipt_bytes)
    sums_text = (
        "{}  {}\n{}  {}\n{}  {}\n".format(
            zip_sha, zip_path.name,
            manifest_sha, manifest_path.name,
            hashlib.sha256(receipt_bytes).hexdigest(), receipt_path.name,
        )
    )
    sums_path.write_bytes(sums_text.encode("utf-8"))

    print("SOURCE_SNAPSHOT_PASS=1")
    print("SOURCE_SHA={}".format(source_sha))
    print("ROOT_TREE={}".format(root_tree))
    print("FILE_COUNT={}".format(len(entries)))
    print("ZIP={}".format(zip_path))
    print("ZIP_SHA256={}".format(zip_sha))
    print("MANIFEST={}".format(manifest_path))
    print("RECEIPT={}".format(receipt_path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-sha", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    if not args.source_sha or len(args.source_sha) != 40 or any(c not in "0123456789abcdef" for c in args.source_sha):
        raise SystemExit("--source-sha must be a lowercase full 40-char Git SHA")
    try:
        write_bundle(args.source_sha, pathlib.Path(args.output_dir).resolve())
    except Exception as exc:
        print("SOURCE_SNAPSHOT_FAIL: {}".format(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
