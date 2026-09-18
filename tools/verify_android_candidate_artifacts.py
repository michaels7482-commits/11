#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

EXPECTED_APP_ID = "app.lomehakim.sos"
EXPECTED_VERSION_CODE = "10000"
EXPECTED_VERSION_NAME = "1.0.0"
EXPECTED_MIN_SDK = "26"
EXPECTED_TARGET_SDK = "36"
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
AAB_SIGNATURE_ENTRY = re.compile(r"^META-INF/[^/]+\.(?:SF|RSA|DSA|EC)$", re.I)


def fail(message: str) -> None:
    print(f"ARTIFACT_VERIFY_FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_android_home() -> Path:
    raw = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not raw:
        fail("ANDROID_HOME/ANDROID_SDK_ROOT is not set")
    root = Path(raw)
    if not root.is_dir():
        fail(f"Android SDK directory missing: {root}")
    return root


def exact_build_tool(root: Path, stem: str) -> Path:
    version_dir = root / "build-tools" / BUILD_TOOLS_VERSION
    for name in (stem, stem + ".exe", stem + ".bat", stem + ".cmd"):
        path = version_dir / name
        if path.is_file():
            return path
    fail(f"required Build Tools {BUILD_TOOLS_VERSION} executable not found: {stem}")


def run_tool(path: Path, args, check=True) -> subprocess.CompletedProcess:
    command = [str(path), *args]
    if os.name == "nt" and path.suffix.lower() in {".bat", ".cmd"}:
        command = ["cmd", "/d", "/s", "/c", str(path), *args]
    result = subprocess.run(command, text=True, capture_output=True)
    if check and result.returncode != 0:
        detail = (result.stdout + "\n" + result.stderr).strip()
        fail(f"{path.name} exited {result.returncode}: {detail[-2000:]}")
    return result


def verify_zip(path: Path, label: str):
    try:
        with zipfile.ZipFile(path, "r") as zf:
            bad = zf.testzip()
            if bad:
                fail(f"{label} contains a corrupt entry: {bad}")
            names = zf.namelist()
    except zipfile.BadZipFile as exc:
        fail(f"{label} is not a valid ZIP container: {exc}")
    native = [n for n in names if re.search(r"(^|/)lib/.+\.so$", n)]
    if native:
        fail(f"{label} contains native .so libraries; explicit 16 KB ELF review is required: {native[:3]}")
    return names


def parse_badging(text: str, manifest_text: str = ""):
    package = re.search(r"^package: name='([^']+)'[^\n]*versionCode='([^']+)'[^\n]*versionName='([^']+)'", text, re.M)
    if not package:
        fail("aapt2 badging did not expose package/version identity")
    app_id, version_code, version_name = package.groups()
    if app_id != EXPECTED_APP_ID:
        fail(f"applicationId mismatch: {app_id} != {EXPECTED_APP_ID}")
    if version_code != EXPECTED_VERSION_CODE:
        fail(f"versionCode mismatch: {version_code} != {EXPECTED_VERSION_CODE}")
    if version_name != EXPECTED_VERSION_NAME:
        fail(f"versionName mismatch: {version_name} != {EXPECTED_VERSION_NAME}")

    min_sdk = re.search(r"^sdkVersion:'([^']+)'", text, re.M)
    target_sdk = re.search(r"^targetSdkVersion:'([^']+)'", text, re.M)
    min_sdk_value = min_sdk.group(1) if min_sdk else None
    target_sdk_value = target_sdk.group(1) if target_sdk else None

    # Build Tools 36 may omit sdkVersion from aapt2 badging output.
    # Fall back to the binary manifest xmltree while keeping badging as the
    # authoritative package/version/permission surface.
    if min_sdk_value is None:
        match = re.search(r"android:minSdkVersion\\([^)]*\\)=([0-9]+)", manifest_text)
        min_sdk_value = match.group(1) if match else None
    if target_sdk_value is None:
        match = re.search(r"android:targetSdkVersion\\([^)]*\\)=([0-9]+)", manifest_text)
        target_sdk_value = match.group(1) if match else None

    if min_sdk_value != EXPECTED_MIN_SDK:
        fail(f"minSdk mismatch or absent; expected {EXPECTED_MIN_SDK}")
    if target_sdk_value != EXPECTED_TARGET_SDK:
        fail(f"targetSdk mismatch or absent; expected {EXPECTED_TARGET_SDK}")

    permissions = set(re.findall(r"^uses-permission: name='([^']+)'", text, re.M))
    if REQUIRED_PERMISSION not in permissions:
        fail(f"required permission missing: {REQUIRED_PERMISSION}")
    present_forbidden = sorted(set(FORBIDDEN_PERMISSIONS) & permissions)
    if present_forbidden:
        fail("forbidden sensitive permissions present: " + ", ".join(present_forbidden))
    return sorted(permissions)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apk", required=True)
    parser.add_argument("--aab", required=True)
    parser.add_argument("--evidence-dir", required=True)
    args = parser.parse_args()

    apk = Path(args.apk).resolve()
    aab = Path(args.aab).resolve()
    evidence = Path(args.evidence_dir).resolve()
    evidence.mkdir(parents=True, exist_ok=True)

    for path, label in ((apk, "APK"), (aab, "AAB")):
        if not path.is_file() or path.stat().st_size <= 0:
            fail(f"{label} missing or empty: {path}")

    verify_zip(apk, "APK")
    aab_names = verify_zip(aab, "AAB")
    if "base/manifest/AndroidManifest.xml" not in aab_names:
        fail("AAB missing base/manifest/AndroidManifest.xml")

    # Candidate AAB is intentionally structural-only and must remain unsigned.
    # Prove the claim from the artifact bytes rather than only trusting environment/config.
    aab_signature_entries = sorted(name for name in aab_names if AAB_SIGNATURE_ENTRY.match(name))
    if aab_signature_entries:
        fail("candidate AAB unexpectedly contains JAR signature entries: " + ", ".join(aab_signature_entries[:8]))

    android_home = resolve_android_home()
    aapt2 = exact_build_tool(android_home, "aapt2")
    apksigner = exact_build_tool(android_home, "apksigner")
    zipalign = exact_build_tool(android_home, "zipalign")

    badging_result = run_tool(aapt2, ["dump", "badging", str(apk)])
    badging = badging_result.stdout
    manifest_result = run_tool(aapt2, ["dump", "xmltree", str(apk), "--file", "AndroidManifest.xml"])
    manifest_text = manifest_result.stdout
    permissions = parse_badging(badging, manifest_text)
    (evidence / "APK_BADGING.txt").write_text(badging, encoding="utf-8")
    (evidence / "APK_MANIFEST_XMLTREE.txt").write_text(manifest_text, encoding="utf-8")

    signature_result = run_tool(apksigner, ["verify", "--verbose", "--print-certs", str(apk)])
    signature_text = signature_result.stdout + signature_result.stderr
    (evidence / "APK_SIGNATURE.txt").write_text(signature_text, encoding="utf-8")

    aligned = run_tool(zipalign, ["-c", "-P", "16", "-v", "4", str(apk)], check=False)
    alignment_text = aligned.stdout + aligned.stderr
    (evidence / "ZIPALIGN_16KB.txt").write_text(alignment_text, encoding="utf-8")
    if aligned.returncode != 0:
        fail(f"APK failed mandatory 16 KB zip alignment check: {alignment_text[-2000:]}")

    apk_sha = sha256(apk)
    aab_sha = sha256(aab)
    (evidence / "NATIVE_LIBS_16KB_GATE.txt").write_text("APK_NATIVE_SO=0\nAAB_NATIVE_SO=0\n", encoding="utf-8")
    (evidence / "SHA256SUMS.txt").write_text(f"{apk_sha}  {apk.name}\n{aab_sha}  {aab.name}\n", encoding="utf-8")

    metadata = {
        "schemaVersion": 3,
        "result": "PASS",
        "buildToolsVersion": BUILD_TOOLS_VERSION,
        "applicationId": EXPECTED_APP_ID,
        "versionCode": int(EXPECTED_VERSION_CODE),
        "versionName": EXPECTED_VERSION_NAME,
        "minSdk": int(EXPECTED_MIN_SDK),
        "targetSdk": int(EXPECTED_TARGET_SDK),
        "requiredPermission": REQUIRED_PERMISSION,
        "forbiddenSensitivePermissions": "ABSENT",
        "mergedPermissions": permissions,
        "apkNativeSo": 0,
        "aabNativeSo": 0,
        "apkSignatureVerified": True,
        "zipalign16k": "PASS",
        "apk": {"path": str(apk), "sha256": apk_sha, "bytes": apk.stat().st_size},
        "aab": {"path": str(aab), "sha256": aab_sha, "bytes": aab.stat().st_size},
        "aabKind": "UNSIGNED_STRUCTURAL_TEST",
        "aabSignatureState": "UNSIGNED_VERIFIED",
        "playUploadReady": False,
    }
    (evidence / "ARTIFACT_VERIFICATION.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (evidence / "ARTIFACT_METADATA.txt").write_text(
        "\n".join([
            f"build_tools_version={BUILD_TOOLS_VERSION}",
            f"application_id={EXPECTED_APP_ID}",
            f"version_code={EXPECTED_VERSION_CODE}",
            f"version_name={EXPECTED_VERSION_NAME}",
            f"min_sdk={EXPECTED_MIN_SDK}",
            f"target_sdk={EXPECTED_TARGET_SDK}",
            f"required_permission={REQUIRED_PERMISSION}",
            "forbidden_sensitive_permissions=ABSENT",
            "apk_native_so=0",
            "aab_native_so=0",
            "aab_signature_state=UNSIGNED_VERIFIED",
            "aab_play_upload_ready=0",
            "zipalign_16kb=PASS",
            "",
        ]),
        encoding="utf-8",
    )
    print(f"ANDROID ARTIFACT VERIFY PASS: {apk.name} + {aab.name}; Build Tools {BUILD_TOOLS_VERSION}; AAB unsigned verified; identity/SDK/permissions/signature/native-libs/16KB checked")


if __name__ == "__main__":
    main()
