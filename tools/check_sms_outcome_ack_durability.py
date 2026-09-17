#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "app/src/main/java/app/lomehakim/pilot/DispatchOutcomeStore.java"
GUARD = ROOT / "app/src/main/java/app/lomehakim/pilot/RecentDispatchGuard.java"
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"


def fail(message: str) -> None:
    raise SystemExit("SMS OUTCOME ACK DURABILITY FAIL: " + message)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def method(text: str, start: str, end: str) -> str:
    start_pos = text.find(start)
    require(start_pos >= 0, f"missing method marker: {start}")
    end_pos = text.find(end, start_pos)
    require(end_pos > start_pos, f"missing method end marker after: {start}")
    return text[start_pos:end_pos]


def main() -> None:
    require(STORE.is_file(), "DispatchOutcomeStore.java missing")
    require(GUARD.is_file(), "RecentDispatchGuard.java missing")
    require(QUICK.is_file(), "QuickHelpActivity.java missing")
    store = STORE.read_text(encoding="utf-8")
    guard = GUARD.read_text(encoding="utf-8")
    quick = QUICK.read_text(encoding="utf-8")

    begin = method(
        store,
        "static boolean begin(Context context, String dispatchId)",
        "/**\n     * Completes only the currently journaled opaque dispatch.",
    )
    acknowledge = method(
        store,
        "static boolean acknowledge(Context context, String dispatchId)",
        "static boolean clearIfDispatch(Context context, String dispatchId)",
    )
    pending_cleanup = method(
        store,
        "static boolean clearIfDispatch(Context context, String dispatchId)",
        "static boolean clear(Context context)",
    )
    fresh_guard = method(
        guard,
        "static boolean hasFreshRecordAfter(Context context, long elapsedFloor, int expectedBootCount)",
        "private static int currentBootCount(Context context)",
    )

    # Starting a new direct SMS must never blindly consume durable state. PENDING/SENT
    # remain non-replaceable; only a confirmed FAILED journal plus a newer same-boot
    # duplicate guard may be superseded by a new guarded user attempt.
    require("Snapshot existing = peekFresh(context);" in begin,
            "begin must inspect existing journal through the bounded recovery gate")
    require("existing.state == STATE_FAILED" in begin,
            "only confirmed FAILED outcome may be superseded")
    require("RecentDispatchGuard.hasFreshRecordAfter" in begin,
            "FAILED retry must prove a fresh duplicate guard recorded after the old dispatch")
    require("if (!explicitGuardedRetry || !clear(context)) return false;" in begin,
            "failed retry must fail closed if proof or journal cleanup fails")
    require("if (hasJournalState(p)) return false;" in begin,
            "residual/cleanup-failed journal bytes must block new direct dispatch")
    require("p.edit()\n                .clear()" not in begin,
            "begin must never blindly clear existing journal state")

    # The fresh-retry proof is exact same-boot monotonic evidence. It must not reuse
    # ageMs()'s conservative zero sentinel because zero can also represent unknown state.
    require("recordedElapsed <= elapsedFloor" in fresh_guard,
            "fresh retry guard must strictly postdate old dispatch start")
    require("recordedBoot != expectedBootCount" in fresh_guard,
            "fresh retry guard must match old dispatch boot identity")
    require("bootNow != expectedBootCount" in fresh_guard,
            "current boot must still match the verified dispatch boot")
    require("elapsedNow < recordedElapsed" in fresh_guard,
            "monotonic rollback must fail closed")
    require("elapsedNow - recordedElapsed <= WINDOW_MS" in fresh_guard,
            "fresh retry proof must remain inside normal duplicate window")

    require("return clearIfDispatch(context, dispatchId);" not in acknowledge,
            "acknowledge must not delegate to pending-only cleanup")
    require("if (!dispatchId.equals(currentId)) return false;" in acknowledge,
            "acknowledge must match the exact opaque dispatch")
    require("return clear(context);" in acknowledge,
            "explicit acknowledgement must consume the matching completed journal")

    require("p.getInt(KEY_STATE, 0) != STATE_PENDING" in pending_cleanup,
            "non-ack cleanup must be restricted to PENDING state")
    require("return clear(context);" in pending_cleanup,
            "PENDING cleanup path must still clear failed-before-send journal state")

    require("DispatchOutcomeStore.complete(context, dispatchId, resultCode)" in
            (ROOT / "app/src/main/java/app/lomehakim/pilot/SmsSentReceiver.java").read_text(encoding="utf-8"),
            "platform callback must complete the durable journal before live relay")
    require("DispatchOutcomeStore.clearIfDispatch(QuickHelpActivity.this, completedDispatch)" in quick,
            "live callback must use pending-only cleanup, never explicit acknowledgement")
    require("DispatchOutcomeStore.acknowledge(this, outcome.dispatchId)" in quick,
            "recovered outcome UI must retain an explicit acknowledgement path")

    print("SMS OUTCOME ACK DURABILITY PASS: SENT/PENDING cannot be overwritten; FAILED survives until exact acknowledgement or a separately proven fresh same-boot guarded retry")


if __name__ == "__main__":
    main()
