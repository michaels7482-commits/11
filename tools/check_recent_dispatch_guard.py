#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUICK = (ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java").read_text(encoding="utf-8")
GUARD = (ROOT / "app/src/main/java/app/lomehakim/pilot/RecentDispatchGuard.java").read_text(encoding="utf-8")


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"RECENT DISPATCH GUARD FAIL: missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"RECENT DISPATCH GUARD FAIL: forbidden {label}: {needle}")


# Guard is intentionally tiny and non-sensitive.
require(GUARD, "static final long WINDOW_MS = 45_000L", "bounded 45-second window")
require(GUARD, 'KEY_LAST_STARTED_AT = "last_started_at_epoch_ms"', "timestamp-only persistence")
require(GUARD, ".commit();", "synchronous disk persistence before process loss")
for sensitive in ("phone", "contact", "message", "oneTapContactId", "name"):
    forbid(GUARD, f'putString("{sensitive}', f"sensitive {sensitive} persistence")

# Exact one-tap launch must consult the cross-process guard before auto-dispatch.
require(QUICK, "RecentDispatchGuard.isRecent(this)", "pre-dispatch process guard check")
require(QUICK, "ONE_PRESS_DUPLICATE_PREVENTED=RECENT_PROCESS_GUARD", "process-guard evidence marker")
require(QUICK, "RecentDispatchGuard.record(this);", "guard record before transport launch")
require(QUICK, "showRecentDispatchGuard(oneTap)", "explicit recent-dispatch UI")
require(QUICK, '"שלח שוב במפורש"', "explicit user override only")

# If absolutely no channel launches or the platform explicitly confirms failure,
# retry may be re-armed. Uncertain timeout must retain the guard.
require(QUICK, "No channel was successfully launched", "no-channel retry boundary")
require(QUICK, "RecentDispatchGuard.clear(this);\n        dispatchStarted = false;", "guard clear only before no-channel retry")
confirmed_start = QUICK.index("private void showDirectSendFailed")
confirmed_end = QUICK.index("private void showSendUncertain", confirmed_start)
confirmed = QUICK[confirmed_start:confirmed_end]
require(confirmed, "RecentDispatchGuard.clear(this);", "guard clear after confirmed send failure")

uncertain_start = QUICK.index("private void showSendUncertain")
uncertain_end = QUICK.index("private void showRecentDispatchGuard", uncertain_start)
uncertain = QUICK[uncertain_start:uncertain_end]
forbid(uncertain, "RecentDispatchGuard.clear", "guard clear during uncertain timeout")
forbid(uncertain, "dispatchStarted = false", "retry re-arm during uncertain timeout")

print("RECENT DISPATCH GUARD PASS: 45s timestamp-only process-death guard persists synchronously; retry requires explicit/confirmed-safe path")
