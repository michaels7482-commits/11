#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIVER = ROOT / "app/src/main/java/app/lomehakim/pilot/SmsSentReceiver.java"
STORE = ROOT / "app/src/main/java/app/lomehakim/pilot/DispatchOutcomeStore.java"
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"


def fail(message: str) -> None:
    raise SystemExit("SMS RECEIVER EVIDENCE FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"forbidden {label}: {needle}")


def main() -> None:
    for path in (RECEIVER, STORE, QUICK):
        if not path.is_file():
            fail(f"missing {path}")
    text = RECEIVER.read_text(encoding="utf-8")
    store = STORE.read_text(encoding="utf-8")
    quick = QUICK.read_text(encoding="utf-8")

    # A process-resilient callback may arrive long after its original dispatch. It must
    # never clear the duplicate guard because that guard may already belong to a newer
    # dispatch. The live Activity owns the opaque action and may clear only after receiving
    # its matching relay; otherwise the guard remains fail-closed.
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

    # New process-death outcome journal: receiver may persist only an opaque dispatch id,
    # state/result and monotonic/boot timing. Matching dispatch id is mandatory so a stale
    # callback cannot overwrite the state of a newer SOS attempt.
    require(text, "DispatchOutcomeStore.complete(context, dispatchId, resultCode)", "receiver outcome journal completion")
    require(text, "ONE_PRESS_SMS_OUTCOME_JOURNAL=STALE_OR_UNAVAILABLE", "stale outcome fail-closed evidence")
    require(text, "ONE_PRESS_SMS_OUTCOME_JOURNAL=RECORDED", "journal success evidence")

    require(store, "static final int STATE_PENDING = 1", "pending state")
    require(store, "static final int STATE_SENT = 2", "sent state")
    require(store, "static final int STATE_FAILED = 3", "failed state")
    require(store, "SystemClock.elapsedRealtime()", "monotonic outcome timing")
    require(store, "Settings.Global.BOOT_COUNT", "boot identity")
    require(store, "if (!dispatchId.equals(currentId)) return false;", "stale callback rejection")
    require(store, "MAX_RECOVERY_AGE_MS", "bounded recovery age")
    require(store, ".commit();", "synchronous outcome persistence")
    require(store, "Snapshot peekFresh", "non-consuming recovery API")
    require(store, "static boolean acknowledge", "explicit recovered-outcome acknowledgement")
    require(store, "clearIfDispatch", "matching live-activity cleanup")
    forbid(store, "Snapshot consumeFresh", "read-before-display destructive consumption")

    # The journal itself must never define or write personal emergency fields. Comments may
    # mention what is intentionally not stored, so gate actual identifiers/write patterns.
    for forbidden in (
        "KEY_PHONE", "KEY_CONTACT", "KEY_MESSAGE", "KEY_RECIPIENT",
        'putString("phone', 'putString("contact', 'putString("message',
        'putString("recipient', "oneTapMessage", "directMessage"
    ):
        forbid(store, forbidden, f"sensitive journal persistence {forbidden}")

    # Direct SMS cannot begin unless the outcome state is durably journaled first.
    begin_pos = quick.index("DispatchOutcomeStore.begin(this, currentSentAction)")
    send_pos = quick.index("manager.sendTextMessage(", begin_pos)
    if begin_pos >= send_pos:
        fail("outcome journal begin must precede direct SMS send")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=OUTCOME_JOURNAL_PERSIST_FAILED", "journal persistence fail-closed marker")

    # Recovery must happen before any automatic one-press dispatch and must stay durable
    # until explicit acknowledgement. A recovered FAILED/PENDING path must restart through
    # onCreate so RecentDispatchGuard is consulted; it may not jump directly to showQuickHelp.
    peek_pos = quick.index("DispatchOutcomeStore.peekFresh(this)")
    one_tap_pos = quick.index("AppConfig.SupportContact oneTap = explicitOneTapContact()")
    if peek_pos >= one_tap_pos:
        fail("recovered outcome must be surfaced before any automatic one-press dispatch")
    require(quick, "showRecoveredDispatchOutcome(recoveredOutcome)", "recovered outcome UI")
    require(quick, "DispatchOutcomeStore.acknowledge(this, outcome.dispatchId)", "explicit exact-dispatch acknowledgement")
    require(quick, "restartAfterRecoveredOutcome", "guarded recovered-flow restart")
    require(quick, "recreate();", "restart through onCreate duplicate guard")
    require(quick, "RecentDispatchGuard is consulted before any new automatic one-tap", "recovery guard rationale")
    require(quick, "לא נשלח SMS נוסף אוטומטית", "recovery no-auto-resend disclosure")
    require(quick, "לא ניסתה לשלוח שוב אוטומטית", "confirmed failure no-auto-resend disclosure")
    require(quick, "לא שולחת שוב אוטומטית", "uncertain result no-auto-resend disclosure")
    require(quick, "DispatchOutcomeStore.clearIfDispatch(QuickHelpActivity.this, completedDispatch)", "live result journal cleanup")

    recovered_start = quick.index("private void showRecoveredDispatchOutcome")
    recovered_end = quick.index("private void showDirectSendFailed", recovered_start)
    recovered = quick[recovered_start:recovered_end]
    forbid(recovered, "-> showQuickHelp()", "recovered result bypass of duplicate guard")
    forbid(recovered, "launchCombinedHelp(", "recovered result direct SMS path")

    print("SMS RECEIVER EVIDENCE PASS: callbacks retain duplicate guard, stale callbacks cannot overwrite newer dispatch state, non-sensitive SENT/FAILED/PENDING outcome survives process death until explicit acknowledgement, and recovered retry re-enters through the duplicate-send gate")


if __name__ == "__main__":
    main()
