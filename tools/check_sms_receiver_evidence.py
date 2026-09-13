#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIVER = ROOT / "app/src/main/java/app/lomehakim/pilot/SmsSentReceiver.java"


def fail(message: str) -> None:
    raise SystemExit("SMS RECEIVER EVIDENCE FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"forbidden {label}: {needle}")


def main() -> None:
    if not RECEIVER.is_file():
        fail(f"missing {RECEIVER}")
    text = RECEIVER.read_text(encoding="utf-8")

    require(text, "boolean guardCleared = RecentDispatchGuard.clear(context);",
            "checked synchronous retry-guard clear result")
    require(text, "if (guardCleared) {", "truthful success branch")
    require(text, "RETRY_GUARD_CLEARED=1", "successful clear evidence")
    require(text, "RETRY_GUARD_CLEAR_FAILED=1", "failed clear evidence")

    success_start = text.index("if (resultCode == Activity.RESULT_OK)")
    failure_start = text.index("} else {", success_start)
    confirmed_success = text[success_start:failure_start]
    forbid(confirmed_success, "RecentDispatchGuard.clear", "guard clear after confirmed SMS success")

    clear_start = text.index("boolean guardCleared = RecentDispatchGuard.clear(context);")
    relay_start = text.index("// Relay only", clear_start)
    failure_block = text[clear_start:relay_start]
    require(failure_block, "if (guardCleared)", "clear result controls success evidence")
    require(failure_block, "RETRY_GUARD_CLEARED=1", "clear success marker inside failure handling")
    require(failure_block, "RETRY_GUARD_CLEAR_FAILED=1", "clear failure marker inside failure handling")

    forbid(text, "SmsManager", "SMS dispatch from callback receiver")
    forbid(text, "sendTextMessage", "automatic SMS retry from callback receiver")
    forbid(text, "contact.phone", "recipient data in callback receiver")
    forbid(text, "directMessage", "message content in callback receiver")

    print("SMS RECEIVER EVIDENCE PASS: confirmed failure clears retry guard only when commit succeeds; failed clear is reported truthfully; receiver never sends/retries SMS")


if __name__ == "__main__":
    main()
