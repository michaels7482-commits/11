#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "ci/p5_emulator_from_p4.sh"


def fail(message: str) -> None:
    raise SystemExit("P5 NO-REAL-SMS ORDER FAIL: " + message)


def require(text: str, needle: str, label: str) -> int:
    pos = text.find(needle)
    if pos < 0:
        fail(f"{label}: missing {needle}")
    return pos


def main() -> None:
    text = HARNESS.read_text(encoding="utf-8")

    function_pos = require(text, "force_send_sms_denied() {", "denial helper")
    require(text, "cmd package check-permission android.permission.SEND_SMS", "permission readback")
    require(text, '[ "$state" = "denied" ]', "fail-closed denied assertion")
    require(text, 'pm clear "$PACKAGE"', "clean package state")
    installed_hash_pos = require(text, 'INSTALLED_APK_SHA=', "installed exact-APK proof")

    precondition_pos = require(
        text,
        'force_send_sms_denied "P5_SEND_SMS_PRECONDITION.txt"',
        "global P5 denial precondition",
    )
    first_red_pos = require(
        text,
        """tap-text 'צריך עזרה עכשיו'""",
        "first RED interaction",
    )
    if not (installed_hash_pos < function_pos < precondition_pos < first_red_pos):
        fail("SEND_SMS denial must be defined and proven after exact install verification but before first RED interaction")
    if text.find("adb logcat -c", precondition_pos, first_red_pos) < 0:
        fail("logcat must be cleared after denial proof and before first RED interaction")

    pre_red_pos = require(
        text,
        'force_send_sms_denied "P5_SEND_SMS_PRE_RED.txt"',
        "immediate pre-RED denial proof",
    )
    if not (precondition_pos < pre_red_pos < first_red_pos):
        fail("immediate pre-RED denial proof is not before the first RED tap")

    send_pos = require(
        text,
        """tap-text 'שלח עזרה ל־SmokeFriend'""",
        "send-capable UI interaction",
    )
    pre_send_pos = require(
        text,
        'force_send_sms_denied "P5_SEND_SMS_PRE_SEND.txt"',
        "immediate pre-send denial proof",
    )
    if not (first_red_pos < pre_send_pos < send_pos):
        fail("SEND_SMS must be re-proven denied immediately before the send-capable tap")
    if text.find("adb logcat -c", pre_send_pos, send_pos) < 0:
        fail("logcat must be cleared after pre-send denial proof")

    marker_guard = require(
        text,
        "ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK",
        "direct-send marker rejection",
    )
    if marker_guard < send_pos:
        fail("direct-send marker rejection must inspect the interval after the send-capable tap")

    if 'pm grant "$PACKAGE" android.permission.SEND_SMS' in text:
        fail("P5 must never grant SEND_SMS")
    require(text, '"realSmsSent": False', "receipt no-real-SMS evidence")

    # A safe fallback must preserve identity, not merely open an arbitrary SMS app.
    require(text, 'EXPECTED_SMS_TARGET="+972501234567"', "exact canonical fallback target")
    require(text, 'EXPECTED_SMS_MESSAGE="צריך עזרה עכשיו.', "exact fallback message")
    require(text, "smsto:(%2[Bb]|\\+)972501234567", "composer intent target proof")
    require(text, 'wait-text "$EXPECTED_SMS_MESSAGE"', "composer message prefill proof")
    require(text, "P5_FALLBACK_IDENTITY.txt", "durable fallback identity evidence")
    require(text, '"permissionDeniedFallbackExactTargetMessage": "PASS"', "receipt fallback identity proof")

    print(
        "P5 NO-REAL-SMS ORDER PASS: exact installed APK is verified, SEND_SMS is "
        "forced/read back denied before every RED/send-capable interaction, logs "
        "are scoped, direct-send markers are rejected, exact fallback target/message "
        "are proven, and receipt remains false"
    )


if __name__ == "__main__":
    main()
