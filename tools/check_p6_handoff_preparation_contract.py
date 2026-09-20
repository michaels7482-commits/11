#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/"tools/prepare_p6_physical_handoff.ps1"

def fail(msg):
    print(f"P6_HANDOFF_PREP_GATE_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)

def main():
    if not PREP.is_file():
        fail("prepare_p6_physical_handoff.ps1 missing")
    t=PREP.read_text(encoding="utf-8")

    required=(
        "schemaVersion -ne 1",
        "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
        "p6Eligible -ne $true",
        "deviceClass -ne 'EMULATOR'",
        "p4ApkSha256 -ne $CanonicalApkSha",
        "installedApkSha256 -ne $CanonicalApkSha",
        "checks.installLaunch -ne 'PASS'",
        "checks.installedExactApk -ne 'PASS'",
        "checks.privateTargetPersistence -ne 'PASS'",
        "checks.redInAppTarget -ne 'PASS'",
        "checks.permissionDeniedSafeFallback -ne 'PASS'",
        "checks.permissionDeniedFallbackActivity -ne 'PASS'",
        "checks.permissionDeniedFallbackExactTargetMessage -ne 'PASS'",
        "checks.accessibilityLargeDark -ne 'PASS'",
        "checks.unexpectedSensitivePermissions -ne 'ABSENT'",
        "checks.fatalCrash -ne 'ABSENT'",
        "checks.realSmsSent -ne $false",
        "P5_SEND_SMS_PRECONDITION.txt",
        "P5_SEND_SMS_PRE_RED.txt",
        "P5_SEND_SMS_PRE_SEND.txt",
        "permission=android\\.permission\\.SEND_SMS",
        "state=denied",
        "PermissionEvidence=$permissionEvidence",
        "send_sms_denied_before_any_red=PASS",
        "p5SendSmsDeniedBeforeAnyRed=$true",
        "p5SendSmsDeniedBeforeRed=$true",
        "p5SendSmsDeniedBeforeSend=$true",
        "bash ci/p5_receipt_contract_check.sh",
        "sameApkRequired=$true",
        "physicalAndroidRequired=$true",
        "simCarrierRequired=$true",
        "carrierSmsAcceptanceVerified=$false",
    )
    for needle in required:
        if needle not in t:
            fail(f"missing canonical handoff requirement: {needle}")

    structural_exact=(
        ("param(", 1),
        ("P6_HANDOFF_READY:", 1),
        ("No current-contract P5 PASS bound to the exact canonical APK was found.", 1),
        ("$proof -notmatch '(?m)^permission=android\\.permission\\.SEND_SMS\\r?
    for needle in forbidden:
        if needle in t:
            fail(f"legacy handoff evidence resurfaced: {needle}")

    print("P6_HANDOFF_PREP_GATE_PASS")

if __name__=="__main__":
    main()
 -or", 1),
        ("$proof -notmatch '(?m)^state=denied\\r?
    for needle in forbidden:
        if needle in t:
            fail(f"legacy handoff evidence resurfaced: {needle}")

    print("P6_HANDOFF_PREP_GATE_PASS")

if __name__=="__main__":
    main()
", 1),
    )
    for needle, expected in structural_exact:
        actual=t.count(needle)
        if actual != expected:
            fail(f"structural corruption/duplication: {needle!r} count={actual}, expected={expected}")

    structural_forbidden=(
        "exit 0\n -or",
        "$proof -notmatch '(?m)^permission=android\\.permission\\.SEND_SMS\\r?\n",
        "$proof -notmatch '(?m)^state=denied\\r?\n",
    )
    for needle in structural_forbidden:
        if needle in t:
            fail(f"malformed/duplicated PowerShell structure detected: {needle!r}")

    forbidden=(
        "P5_ACCEPTANCE.txt",
        "text_130",
        "physical-baseline",
    )
    for needle in forbidden:
        if needle in t:
            fail(f"legacy handoff evidence resurfaced: {needle}")

    print("P6_HANDOFF_PREP_GATE_PASS")

if __name__=="__main__":
    main()
