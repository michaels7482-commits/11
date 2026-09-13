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

    # A process-resilient callback may arrive long after its original dispatch. It must
    # never clear the single timestamp guard because that guard may already belong to a
    # newer dispatch. The live Activity owns the opaque action and may clear only after
    # receiving its matching relay; otherwise the guard remains fail-closed.
    require(text, "GUARD_RETAINED=1", "fail-closed retained-guard evidence")
    require(text, "a delayed callback from an older dispatch must not be able", "stale-callback rationale")
    require(text, "Intent relay = new Intent(dispatchId)", "opaque dispatch relay")
    require(text, ".setPackage(context.getPackageName())", "package-scoped relay")
    require(text, ".putExtra(EXTRA_RESULT_CODE, resultCode)", "platform result relay")
    forbid(text, "RecentDispatchGuard.clear", "background retry-guard clear")
    forbid(text, "RETRY_GUARD_CLEARED=1", "obsolete background clear-success evidence")
    forbid(text, "RETRY_GUARD_CLEAR_FAILED=1", "obsolete background clear-failure evidence")

    success_start = text.index("if (resultCode == Activity.RESULT_OK)")
    failure_start = text.index("} else {", success_start)
    confirmed_success = text[success_start:failure_start]
    require(confirmed_success, "GUARD_RETAINED=1", "guard retained after confirmed SMS success")

    failure_end = text.index("// Relay only", failure_start)
    failure_block = text[failure_start:failure_end]
    require(failure_block, "GUARD_RETAINED=1", "guard retained after background confirmed failure")
    forbid(failure_block, "RecentDispatchGuard", "background mutation of duplicate guard")

    forbid(text, "SmsManager", "SMS dispatch from callback receiver")
    forbid(text, "sendTextMessage", "automatic SMS retry from callback receiver")
    forbid(text, "contact.phone", "recipient data in callback receiver")
    forbid(text, "directMessage", "message content in callback receiver")

    print("SMS RECEIVER EVIDENCE PASS: process-resilient callbacks retain the duplicate guard so stale callbacks cannot clear a newer dispatch; only opaque result relay is emitted; receiver never sends/retries SMS")


if __name__ == "__main__":
    main()
