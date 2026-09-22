#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINALIZER = (ROOT / "tools/finalize_p6_carrier_acceptance.ps1").read_text(encoding="utf-8")
VALIDATOR = (ROOT / "tools/check_p6_carrier_receipt.py").read_text(encoding="utf-8")
HANDOFF = (ROOT / "tools/prepare_p6_physical_handoff.ps1").read_text(encoding="utf-8")


def need(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"P6 ASSURANCE FAIL: {label}: missing {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"P6 ASSURANCE FAIL: {label}: forbidden {needle}")


def main() -> None:
    # P6 may consume only a final hash-bound P5 bundle and the same frozen APK.
    for needle, label in (
        ("p5_receipt_contract_check.sh", "canonical final P5 prerequisite"),
        ("P5_VISUAL_REVIEW.json", "visual sidecar prerequisite"),
        ("P5_INSTALLED_BASE.apk", "installed-byte evidence"),
        ("p5InstalledApkRehashVerified=$true", "independent installed APK rehash"),
        ("sameApkRequired=$true", "same APK handoff"),
        ("physicalAndroidRequired=$true", "physical device requirement"),
        ("simCarrierRequired=$true", "SIM/carrier requirement"),
    ):
        need(HANDOFF, needle, label)

    # Final carrier acceptance is one controlled human press, never an automatic retry.
    for needle, label in (
        ("exactly one authorized physical Android device is required", "single physical device"),
        ("emulator detected", "emulator rejection"),
        ("Press RED exactly once", "single human send action"),
        ("duplicate resend is forbidden", "uncertain-result no retry"),
        ("expected exactly one SMS dispatch request", "single dispatch proof"),
        ("expected exactly one successful sent callback", "single callback proof"),
        ("ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1", "explicit resend rejection"),
        ("recipient receipt was not explicitly confirmed", "recipient confirmation boundary"),
        ("persist_p6_carrier_evidence.ps1", "durable P6 evidence"),
    ):
        need(FINALIZER, needle, label)

    # Independent receipt validator rechecks exact identity and the event log.
    for needle, label in (
        ("EXPECTED_SOURCE", "frozen source identity"),
        ("EXPECTED_APK", "frozen APK identity"),
        ('log.count("ONE_PRESS_SMS_DISPATCH_REQUESTED") != 1', "one-dispatch validation"),
        ('log.count("ONE_PRESS_SMS_RESULT=OK") != 1', "one-result validation"),
        ("ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT", "uncertain result rejection"),
        ("ONE_PRESS_SMS_DISPATCH_ERROR=", "dispatch error rejection"),
        ("ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1", "resend marker rejection"),
    ):
        need(VALIDATOR, needle, label)

    need(FINALIZER, "LoMehakimSOS:I", "app-tag-only carrier log filter")
    need(FINALIZER, "ONE_PRESS_[A-Z0-9_]+", "carrier marker minimization")
    need(FINALIZER, "Get-MinimalCarrierLog", "minimal carrier evidence helper")
    forbid(FINALIZER, "logcat -d -t 1200 2>$null", "broad device logcat persistence")
    forbid(FINALIZER, "adb shell input tap", "automated RED tap")
    forbid(FINALIZER, "sendTextMessage", "out-of-app SMS send")

    print("P6 ASSURANCE PASS: final P5 prerequisite + same frozen APK + physical SIM/carrier + exactly one human dispatch + no retry + recipient confirmation + durable evidence locked")


if __name__ == "__main__":
    main()
