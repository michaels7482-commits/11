#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ci" / "p6_physical_from_p5.sh"
STATE = ROOT / "docs" / "SOS_RC_STATE.json"

REQUIRED_CHECKS = {
    "installLaunch": "PASS",
    "installedExactApk": "PASS",
    "privateTargetPersistence": "PASS",
    "redInAppTarget": "PASS",
    "permissionDeniedSafeFallback": "PASS",
    "permissionDeniedFallbackActivity": "PASS",
    "permissionDeniedFallbackExactTargetMessage": "PASS",
    "accessibilityLargeDark": "PASS",
    "unexpectedSensitivePermissions": "ABSENT",
    "fatalCrash": "ABSENT",
}


def current_rc_sha() -> str:
    data = json.loads(STATE.read_text(encoding="utf-8"))
    sha = (data.get("currentRc") or {}).get("sha")
    if not isinstance(sha, str) or len(sha) != 40:
        raise SystemExit("current RC SHA missing from SOS_RC_STATE.json")
    return sha


def good_receipt(apk_hash: str, source_sha: str) -> dict:
    return {
        "schemaVersion": 1,
        "kind": "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
        "result": "PASS",
        "p5Pass": True,
        "sourceSha": source_sha,
        "apkSha256": apk_hash,
        "p4ApkSha256": apk_hash,
        "installedApkSha256": apk_hash,
        "deviceClass": "EMULATOR",
        "p6Eligible": True,
        "checks": {
            **REQUIRED_CHECKS,
            "realSmsSent": False,
        },
    }


def run_case(receipt: dict, apk_bytes: bytes, expect_fragment: str) -> None:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        apk = td / "app.apk"
        receipt_path = td / "p5.json"
        apk.write_bytes(apk_bytes)
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        env = os.environ.copy()
        # Intentionally exclude adb. Invalid identity cases must fail before the
        # physical-device dependency; a valid binding must advance to the adb gate.
        env["PATH"] = "/usr/bin:/bin"
        proc = subprocess.run(
            ["bash", str(SCRIPT), str(receipt_path), str(apk)],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
        )
        out = proc.stdout + proc.stderr
        if proc.returncode == 0:
            raise SystemExit(f"expected fail-closed result in synthetic no-adb case, got PASS:\n{out}")
        if expect_fragment not in out:
            raise SystemExit(f"expected {expect_fragment!r}, got:\n{out}")


def main() -> None:
    apk = b"synthetic-apk-for-binding-test"
    good_hash = hashlib.sha256(apk).hexdigest()
    source = current_rc_sha()

    bad_result = good_receipt(good_hash, source)
    bad_result["result"] = "FAIL"
    bad_result["p5Pass"] = False
    run_case(bad_result, apk, "P5_RECEIPT_CONTRACT_FAIL: result != PASS")

    bad_hash = good_receipt("0" * 64, source)
    run_case(bad_hash, apk, "P5/P4 APK SHA mismatch")

    installed_mismatch = good_receipt(good_hash, source)
    installed_mismatch["installedApkSha256"] = "0" * 64
    run_case(installed_mismatch, apk, "P5_RECEIPT_CONTRACT_FAIL: promoted/P4/installed APK hashes are not identical")

    no_hash = good_receipt(good_hash, source)
    no_hash.pop("apkSha256", None)
    no_hash.pop("p4ApkSha256", None)
    no_hash.pop("installedApkSha256", None)
    run_case(no_hash, apk, "P5_RECEIPT_CONTRACT_FAIL: apkSha256 binding missing/invalid")

    stale_source = good_receipt(good_hash, "0" * 40)
    run_case(stale_source, apk, "P5/current-RC source mismatch")

    # A fully valid receipt/hash must get past every P5/current-RC trust-boundary
    # validation and stop only because this regression environment intentionally lacks adb.
    run_case(
        good_receipt(good_hash, source),
        apk,
        "adb is required after P5/APK/current-RC binding PASS",
    )

    script = SCRIPT.read_text(encoding="utf-8")
    wrapper = (ROOT / "tools" / "run_p6_from_p5_windows.ps1").read_text(encoding="utf-8")
    required_wrapper_guards = (
        "if($raw -notmatch '(?m)^result=PARTIAL_PASS\\\\s*    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
)",
        "if($raw -notmatch '(?m)^physical_installed_exact_apk_verified=1\\\\s*    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
)",
        "if($raw -notmatch '(?m)^installer_identity_verified=1\\\\s*    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
)",
        "if($raw -notmatch '(?m)^send_sms_grantability_verified=1\\\\s*    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
)",
        "if($raw -notmatch '(?m)^send_sms_held_verified=1\\\\s*    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
)",
        "if($raw -notmatch '(?m)^carrier_sms_acceptance_verified=0\\\\s*    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
)",
    )
    for needle in required_wrapper_guards:
        if needle not in wrapper:
            raise SystemExit(f"P6 Windows-wrapper regression: missing {needle}")
    if "physical_installed_exact_apk_verified=1\\\\s*\\nWrite-Host" in wrapper:
        raise SystemExit("P6 Windows-wrapper regression: status regex swallowed executable code")

    required_physical_guards = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
    )
    for needle in required_physical_guards:
        if needle not in script:
            raise SystemExit(f"P6 permission-route regression: missing {needle}")

    print("P6_BINDING_REGRESSION_PASS")


if __name__ == "__main__":
    main()
