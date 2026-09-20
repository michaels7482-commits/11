#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
HARNESS=ROOT/"ci/p5_emulator_from_p4.sh"

def fail(msg):
    print(f"P5_HARNESS_CONTRACT_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)

def req(text, needle, label):
    if needle not in text:
        fail(f"{label}: missing {needle}")

def forbid(text, needle, label):
    if needle in text:
        fail(f"{label}: forbidden {needle}")

def main():
    if not HARNESS.is_file():
        fail("canonical harness missing")
    t=HARNESS.read_text(encoding="utf-8")

    req(t, '[ "$QEMU" = "1" ]', "emulator-only")
    req(t, '[ "$ANDROID_SDK" = "35" ]', "Android 15/API35")
    req(t, 'installed APK bytes differ from promoted P4 APK', "installed exact APK")
    req(t, 'receipt APK SHA256 does not match current RC', "canonical APK input binding")
    req(t, 'cmd package check-permission android.permission.SEND_SMS', "explicit SEND_SMS denial proof")
    req(t, 'SMS_HANDLER_COMPONENT="$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO', "dynamic SMS handler")
    req(t, 'EXPECTED_SMS_TARGET="+972501234567"', "canonical target")
    req(t, 'EXPECTED_SMS_MESSAGE="צריך עזרה עכשיו. בבקשה צור/י איתי קשר מיד. קשה לי לדבר."', "canonical message")
    req(t, 'P5_FALLBACK_IDENTITY.txt', "fallback identity evidence")
    req(t, '"permissionDeniedFallbackExactTargetMessage": "PASS"', "receipt fallback identity")
    req(t, '"installedExactApk": "PASS"', "receipt installed exact APK")
    req(t, '"realSmsSent": False', "receipt no-real-SMS")
    req(t, 'settings get system font_scale', "observed font-scale readback")
    req(t, 'cmd uimode night |', "observed dark-mode readback")
    req(t, 'P5_VISUAL_STATE.txt', "visual system-state evidence")
    req(t, '"fontScaleObserved": float(font_scale)', "receipt observed font-scale binding")
    req(t, '"nightModeObserved": night_mode', "receipt observed dark-mode binding")

    req(t, 'bash "$ROOT/ci/p5_receipt_contract_check.sh"', "receipt contract validation")
    for permission in (
        "READ_CONTACTS",
        "READ_SMS",
        "RECEIVE_SMS",
        "CALL_PHONE",
        "ACCESS_FINE_LOCATION",
        "INTERNET",
        "ACCESS_COARSE_LOCATION",
        "ACCESS_BACKGROUND_LOCATION",
        "RECORD_AUDIO",
        "POST_NOTIFICATIONS",
    ):
        req(t, permission, f"forbidden permission audit: {permission}")

    forbid(t, 'adb install -g', "P5 must not blanket-grant runtime permissions")
    forbid(t, 'install -g', "P5 must not use grant-all install semantics")
    forbid(t, 'adb shell pm grant "$PACKAGE" android.permission.SEND_SMS', "P5 must not grant SEND_SMS")
    forbid(t, 'ONE_PRESS_SMS_RESULT=OK" || true', "P5 must not tolerate direct-send success")
    forbid(t, 'com.android.messaging >/dev/null', "hardcoded messaging cleanup")

    print("P5_HARNESS_CONTRACT_PASS")

if __name__=="__main__":
    main()
