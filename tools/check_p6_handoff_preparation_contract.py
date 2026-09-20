#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / "tools" / "prepare_p6_physical_handoff.ps1"
P5_CONTRACT = ROOT / "ci" / "p5_receipt_contract_check.sh"
P6_PHYSICAL = ROOT / "ci" / "p6_physical_from_p5.sh"
P6_FINALIZER = ROOT / "tools" / "finalize_p6_carrier_acceptance.ps1"
P6_WRAPPER = ROOT / "tools" / "run_p6_from_p5_windows.ps1"


def fail(msg: str) -> None:
    print(f"P6_HANDOFF_PREP_GATE_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def require_once(text: str, needle: str, label: str) -> None:
    count = text.count(needle)
    if count != 1:
        fail(f"{label}: {needle!r} count={count}, expected=1")


def main() -> None:
    if not PREP.is_file():
        fail("prepare_p6_physical_handoff.ps1 missing")
    if not P5_CONTRACT.is_file():
        fail("p5_receipt_contract_check.sh missing")
    if not P6_PHYSICAL.is_file():
        fail("p6_physical_from_p5.sh missing")
    if not P6_FINALIZER.is_file():
        fail("finalize_p6_carrier_acceptance.ps1 missing")
    if not P6_WRAPPER.is_file():
        fail("run_p6_from_p5_windows.ps1 missing")

    prep = PREP.read_text(encoding="utf-8")
    contract = P5_CONTRACT.read_text(encoding="utf-8")
    physical = P6_PHYSICAL.read_text(encoding="utf-8")

    required_prep = (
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
        "P5_VISUAL_REVIEW.json",
        "p5-final.png",
        "p5-final.xml",
        "p5-fallback.png",
        "p5-fallback.xml",
        "P5_VISUAL_STATE.txt",
        "Copied P5 evidence bundle failed the canonical receipt contract validator.",
        "tools\\run_p6_from_p5_windows.ps1",
        "tools\\finalize_p6_carrier_acceptance.ps1",
        "This final step does NOT send automatically; it waits for one explicit RED press on the phone.",
        "P6 PASS receipt validated.",
    )
    for needle in required_prep:
        if needle not in prep:
            fail(f"missing canonical handoff requirement: {needle}")

    # P6 deliberately delegates current receipt semantics to the canonical P5
    # validator. Lock the three runtime-identity additions here so P6 cannot
    # silently accept an older/weaker validator.
    required_contract = (
        "r.get('roKernelQemu') != '1'",
        "r.get('androidSdk') != 35",
        "r.get('fontScaleObserved') != 2.0",
        "nightModeObserved != yes",
        "'anr':'ABSENT'",
        "P5_VISUAL_STATE.txt",
    )
    for needle in required_contract:
        if needle not in contract:
            fail(f"P6 handoff validator missing current P5 requirement: {needle}")

    required_physical = (
        'pm list packages -i "$EXPECTED_APP_ID"',
        'P6_INSTALLER_IDENTITY.txt',
        'am get-current-user',
        'cmd package check-permission android.permission.SEND_SMS',
        'pm grant "$EXPECTED_APP_ID" android.permission.SEND_SMS',
        'P6_SEND_SMS_GRANTABILITY.txt',
        'SEND_SMS is not actually held after grantability probe',
        'installer_identity_gate=PASS',
        'send_sms_grantability_gate=PASS',
        'send_sms_held_gate=PASS',
        'installer_identity_verified=1',
        'send_sms_grantability_verified=1',
        'send_sms_held_verified=1',
        'carrier_sms_acceptance_verified=0',
    )
    for needle in required_physical:
        if needle not in physical:
            fail(f"missing P6 physical permission-route requirement: {needle}")

    if physical.find('send_sms_grantability_verified=1') > physical.find('carrier_sms_acceptance_verified=0'):
        fail("P6 carrier boundary appears before SEND_SMS grantability proof")

    structural_exact = (
        ("param(", "PowerShell param block"),
        ("P6_HANDOFF_READY:", "ready marker"),
        (
            "No current-contract P5 PASS bound to the exact canonical APK was found.",
            "fail-closed no-P5 block",
        ),
        ("permission=android\\.permission\\.SEND_SMS", "permission proof regex"),
        ("state=denied", "denied-state proof regex"),
        ("bash ci/p5_receipt_contract_check.sh", "canonical validator invocation"),
        ("$handoffReceiptPosix=(& $cygpath -u $handoffReceipt).Trim()", "copied-bundle validator target"),
    )
    for needle, label in structural_exact:
        require_once(prep, needle, label)

    forbidden = (
        "P5_ACCEPTANCE.txt",
        "text_130",
        "physical-baseline",
        "exit 0\n -or",
    )
    for needle in forbidden:
        if needle in prep:
            fail(f"legacy or malformed handoff evidence resurfaced: {needle!r}")

    print("P6_HANDOFF_PREP_GATE_PASS")


if __name__ == "__main__":
    main()
