#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

EXPECTED_APP_ID = "app.lomehakim.sos"
EXPECTED_VERSION_CODE = 10000
EXPECTED_VERSION_NAME = "1.0.0"
EXPECTED_MIN_SDK = 26
EXPECTED_TARGET_SDK = 36
BUILD_TOOLS_VERSION = "36.0.0"
REQUIRED_PERMISSION = "android.permission.SEND_SMS"
FORBIDDEN_PERMISSIONS = (
    "android.permission.READ_SMS",
    "android.permission.RECEIVE_SMS",
    "android.permission.READ_CONTACTS",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_COARSE_LOCATION",
    "android.permission.RECORD_AUDIO",
    "android.permission.CALL_PHONE",
    "android.permission.INTERNET",
)


def fail(message: str) -> None:
    print(f"P4_EVIDENCE_VERIFY_FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_nonempty(path: Path) -> str:
    require(path.is_file() and path.stat().st_size > 0, f"missing/empty {path.name}")
    return path.read_text(encoding="utf-8", errors="replace")


def select_one(root: Path, names, glob_patterns=()):
    found = []
    for name in names:
        p = root / name
        if p.is_file() and p.stat().st_size > 0:
            found.append(p)
    for pattern in glob_patterns:
        found.extend(p for p in root.glob(pattern) if p.is_file() and p.stat().st_size > 0)
    unique = []
    seen = set()
    for p in found:
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    require(len(unique) == 1, f"expected exactly one matching artifact for {names or glob_patterns}, found {[p.name for p in unique]}")
    return unique[0]


def parse_kv(text: str):
    result = {}
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        k, v = raw.split("=", 1)
        result[k.strip()] = v.strip()
    return result


def verify_git_identity(repo: Path, source_sha: str, expected_tree: str) -> None:
    git_dir = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-dir"], capture_output=True)
    require(git_dir.returncode == 0, f"not a Git repository: {repo}")
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{source_sha}^{{tree}}"], text=True, capture_output=True)
    require(proc.returncode == 0, f"expected source SHA is not available in verifier repository: {source_sha}")
    actual_tree = proc.stdout.strip()
    require(actual_tree == expected_tree, f"source root tree mismatch: {actual_tree} != {expected_tree}")


def verify_sums(path: Path, expected):
    text = read_nonempty(path)
    parsed = {}
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        parts = raw.split(maxsplit=1)
        require(len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]) is not None,
                f"malformed SHA256SUMS line: {raw}")
        parsed[Path(parts[1].lstrip("* ")).name] = parts[0].lower()
    for filename, digest in expected.items():
        require(parsed.get(filename) == digest, f"SHA256SUMS.txt does not bind {filename}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Independent provider-neutral verifier for SOS P4 evidence")
    ap.add_argument("evidence_dir")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--expected-source-sha", required=True,
                    help="Full 40-char canonical source commit; no historical default is permitted")
    ap.add_argument("--expected-root-tree", required=True,
                    help="Full 40-char canonical source root tree; no historical default is permitted")
    ap.add_argument("--receipt")
    ap.add_argument("--independent-retrieval-verified", action="store_true",
                    help="Set only after provider evidence was retrieved into a separate verifier environment")
    args = ap.parse_args()

    root = Path(args.evidence_dir).resolve()
    repo = Path(args.repo).resolve()
    require(root.is_dir(), f"evidence directory missing: {root}")
    require(re.fullmatch(r"[0-9a-f]{40}", args.expected_source_sha) is not None, "expected source SHA must be full 40-char lowercase SHA")
    require(re.fullmatch(r"[0-9a-f]{40}", args.expected_root_tree) is not None, "expected root tree must be full 40-char lowercase SHA")
    verify_git_identity(repo, args.expected_source_sha, args.expected_root_tree)

    status = select_one(root, ["status.txt", "BUILD_STATUS.txt"])
    build_log = select_one(root, ["build.log", "BUILD_LOG.txt"])
    source_file = root / "SOURCE_COMMIT.txt"
    repro_file = root / "REPRODUCIBILITY.txt"
    verify_file = root / "ARTIFACT_VERIFICATION.json"
    badging_file = root / "APK_BADGING.txt"
    signature_file = root / "APK_SIGNATURE.txt"
    metadata_file = root / "ARTIFACT_METADATA.txt"
    native_file = root / "NATIVE_LIBS_16KB_GATE.txt"
    zipalign_file = root / "ZIPALIGN_16KB.txt"
    sums_file = root / "SHA256SUMS.txt"

    status_text = read_nonempty(status)
    status_kv = parse_kv(status_text)
    require(status_kv.get("result") == "PASS", "status result is not PASS")
    require(status_kv.get("source_sha") == args.expected_source_sha, "status source_sha mismatch")
    require(status_kv.get("reproducibility_requested") == "1", "status does not prove reproducibility mode")

    source_sha = read_nonempty(source_file).strip()
    require(source_sha == args.expected_source_sha, "SOURCE_COMMIT.txt mismatch")

    repro = read_nonempty(repro_file)
    require("REPRODUCIBILITY_PASS=1" in repro.splitlines(), "REPRODUCIBILITY_PASS=1 missing")

    apk = select_one(root, ["SOS_CURRENT_TEST.apk"], [f"LO_MEHAKIM_SOS_TEST_{args.expected_source_sha[:12]}.apk"])
    aab = select_one(root, ["SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab"], [f"LO_MEHAKIM_SOS_UNSIGNED_TEST_{args.expected_source_sha[:12]}.aab"])
    apk_sha = sha256(apk)
    aab_sha = sha256(aab)

    try:
        verify = json.loads(read_nonempty(verify_file))
    except json.JSONDecodeError as exc:
        fail(f"invalid ARTIFACT_VERIFICATION.json: {exc}")
    expected_json = {
        "schemaVersion": 3,
        "result": "PASS",
        "buildToolsVersion": BUILD_TOOLS_VERSION,
        "applicationId": EXPECTED_APP_ID,
        "versionCode": EXPECTED_VERSION_CODE,
        "versionName": EXPECTED_VERSION_NAME,
        "minSdk": EXPECTED_MIN_SDK,
        "targetSdk": EXPECTED_TARGET_SDK,
        "requiredPermission": REQUIRED_PERMISSION,
        "forbiddenSensitivePermissions": "ABSENT",
        "apkNativeSo": 0,
        "aabNativeSo": 0,
        "apkSignatureVerified": True,
        "zipalign16k": "PASS",
        "aabSignatureState": "UNSIGNED_VERIFIED",
        "playUploadReady": False,
    }
    for key, value in expected_json.items():
        require(verify.get(key) == value, f"verification field {key}={verify.get(key)!r}, expected {value!r}")
    require(verify.get("apk", {}).get("sha256") == apk_sha, "verification JSON APK hash mismatch")
    require(verify.get("aab", {}).get("sha256") == aab_sha, "verification JSON AAB hash mismatch")
    require(verify.get("apk", {}).get("bytes") == apk.stat().st_size, "verification JSON APK byte count mismatch")
    require(verify.get("aab", {}).get("bytes") == aab.stat().st_size, "verification JSON AAB byte count mismatch")
    merged = set(verify.get("mergedPermissions") or [])
    require(REQUIRED_PERMISSION in merged, "verification JSON lacks required SEND_SMS permission")
    for forbidden in FORBIDDEN_PERMISSIONS:
        require(forbidden not in merged, f"verification JSON contains forbidden permission: {forbidden}")

    verify_sums(sums_file, {apk.name: apk_sha, aab.name: aab_sha})

    badging = read_nonempty(badging_file)
    require(re.search(r"^package: name='app\.lomehakim\.sos'.*versionCode='10000'.*versionName='1\.0\.0'", badging, re.M) is not None,
            "APK badging package/version mismatch")
    require("sdkVersion:'26'" in badging, "APK badging minSdk mismatch")
    require("targetSdkVersion:'36'" in badging, "APK badging targetSdk mismatch")
    require(f"uses-permission: name='{REQUIRED_PERMISSION}'" in badging, "APK badging missing SEND_SMS")
    for forbidden in FORBIDDEN_PERMISSIONS:
        require(f"uses-permission: name='{forbidden}'" not in badging, f"APK badging contains forbidden permission: {forbidden}")

    signature = read_nonempty(signature_file)
    require("Verifies" in signature or "Verified" in signature, "APK signature evidence lacks verification marker")
    require("certificate" in signature.lower() or "signer" in signature.lower(), "APK signature evidence lacks signer/certificate detail")

    metadata = parse_kv(read_nonempty(metadata_file))
    expected_metadata = {
        "build_tools_version": BUILD_TOOLS_VERSION,
        "application_id": EXPECTED_APP_ID,
        "version_code": str(EXPECTED_VERSION_CODE),
        "version_name": EXPECTED_VERSION_NAME,
        "min_sdk": str(EXPECTED_MIN_SDK),
        "target_sdk": str(EXPECTED_TARGET_SDK),
        "required_permission": REQUIRED_PERMISSION,
        "forbidden_sensitive_permissions": "ABSENT",
        "apk_native_so": "0",
        "aab_native_so": "0",
        "aab_play_upload_ready": "0",
    }
    for key, value in expected_metadata.items():
        require(metadata.get(key) == value, f"ARTIFACT_METADATA {key} mismatch")

    native = read_nonempty(native_file)
    require("APK_NATIVE_SO=0" in native.splitlines(), "APK native-lib gate is not zero")
    require("AAB_NATIVE_SO=0" in native.splitlines(), "AAB native-lib gate is not zero")

    read_nonempty(zipalign_file)

    log = read_nonempty(build_log)
    require(f"SOS_ANDROID_BUILD_PASS source_sha={args.expected_source_sha}" in log.splitlines(), "build log lacks exact canonical PASS marker")

    receipt = {
        "schemaVersion": 1,
        "result": "PASS",
        "kind": "SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT",
        "promotionEligible": bool(args.independent_retrieval_verified),
        "independentRetrievalVerified": bool(args.independent_retrieval_verified),
        "sourceSha": args.expected_source_sha,
        "rootTree": args.expected_root_tree,
        "apk": {"file": apk.name, "sha256": apk_sha, "bytes": apk.stat().st_size},
        "aab": {"file": aab.name, "sha256": aab_sha, "bytes": aab.stat().st_size},
        "reproducibility": "PASS",
        "artifactVerificationSchema": 3,
        "buildToolsVersion": BUILD_TOOLS_VERSION,
        "zipalign16k": "PASS",
        "aabSignatureState": "UNSIGNED_VERIFIED",
        "playUploadReady": False,
        "signingIsolation": "CANDIDATE_ONLY",
        "verifier": "tools/verify_p4_evidence.py",
    }
    out = Path(args.receipt).resolve() if args.receipt else root / "P4_INDEPENDENT_RECEIPT.json"
    out.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    promotion = 1 if args.independent_retrieval_verified else 0
    print(f"P4_EVIDENCE_VERIFY_PASS source_sha={args.expected_source_sha} apk_sha256={apk_sha} aab_sha256={aab_sha} independent_retrieval={promotion} promotion_eligible={promotion} receipt={out}")


if __name__ == "__main__":
    main()
