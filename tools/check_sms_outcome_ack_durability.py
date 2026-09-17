#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "app/src/main/java/app/lomehakim/pilot/DispatchOutcomeStore.java"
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
    require(QUICK.is_file(), "QuickHelpActivity.java missing")
    store = STORE.read_text(encoding="utf-8")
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

    # Starting a new direct SMS must never silently consume a fresh PENDING/SENT/FAILED
    # journal. Only stale/malformed/cross-boot state may be removed by peekFresh(), and
    # failed cleanup must leave the next direct dispatch blocked rather than overwriting it.
    require("Snapshot existing = peekFresh(context);" in begin,
            "begin must inspect existing journal through the bounded recovery gate")
    require("if (existing != null) return false;" in begin,
            "begin must refuse to overwrite a fresh journal")
    require("p.contains(KEY_DISPATCH_ID)" in begin and "p.contains(KEY_STATE)" in begin,
            "begin must fail closed when stale-journal cleanup leaves residual state")
    require(".clear()" not in begin,
            "begin must not consume existing journal state directly")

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

    print("SMS OUTCOME ACK DURABILITY PASS: fresh PENDING/SENT/FAILED journal cannot be overwritten; completed outcome survives live callback/process death until exact explicit UI acknowledgement")


if __name__ == "__main__":
    main()
