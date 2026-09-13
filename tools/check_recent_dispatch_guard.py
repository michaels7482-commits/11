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

# Wall-clock rollback and failed stale-guard cleanup must both fail closed. A clock
# correction after process death must never be interpreted as safe expiry.
require(GUARD, "if (age < 0L) return 0L;", "clock rollback remains guarded")
require(GUARD, "if (age > WINDOW_MS) {", "explicit expiry branch")
require(GUARD, "if (!clear(context)) return 0L;", "failed expiry clear remains guarded")
forbid(GUARD, "if (age < 0L || age > WINDOW_MS)", "clock rollback treated as ordinary expiry")

# Exact one-tap launch must consult the cross-process guard before auto-dispatch.
require(QUICK, "RecentDispatchGuard.isRecent(this)", "pre-dispatch process guard check")
require(QUICK, "ONE_PRESS_DUPLICATE_PREVENTED=RECENT_PROCESS_GUARD", "process-guard evidence marker")
require(QUICK, "if (!RecentDispatchGuard.record(this))", "fail-closed guard persistence check")
require(QUICK, "ONE_PRESS_DIRECT_UNAVAILABLE=DUPLICATE_GUARD_PERSIST_FAILED", "guard persistence failure evidence")
require(QUICK, "GUARD_PERSIST_FAILED=1", "fallback evidence after guard persistence failure")
require(QUICK, "showRecentDispatchGuard(oneTap)", "explicit recent-dispatch UI")
require(QUICK, '"שלח שוב במפורש"', "explicit user override only")

# Canonical target must be resolved before the guard. That same endpoint is retained
# even when direct SMS is disabled because guard persistence failed.
launch_start = QUICK.index("private void launchCombinedHelp")
canonical_pos = QUICK.index("String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(", launch_start)
record_pos = QUICK.index("RecentDispatchGuard.record(this)", launch_start)
if canonical_pos >= record_pos:
    raise SystemExit("RECENT DISPATCH GUARD FAIL: canonical target must be selected before guard persistence")

# Guard persistence failure must never reach direct-SMS dispatch. The failure branch must
# expose only prepared user-mediated channels before returning, all on the same canonical target.
record_fail_start = QUICK.index("if (!RecentDispatchGuard.record(this))")
record_fail_end = QUICK.index("boolean smsRequested = false;", record_fail_start)
record_fail = QUICK[record_fail_start:record_fail_end]
forbid(record_fail, "attemptDirectSms(", "direct SMS after duplicate-guard persistence failure")
forbid(record_fail, "sendTextMessage(", "raw SMS send after duplicate-guard persistence failure")
require(record_fail, "openWhatsApp(canonicalPhone, exactMessage)", "canonical WhatsApp fallback on guard persistence failure")
require(record_fail, "openPreparedSms(canonicalPhone, exactMessage)", "canonical prepared-SMS fallback on guard persistence failure")
require(record_fail, "return;", "fail-closed return before direct SMS path")

# If absolutely no channel launches, a deliberate retry may return to the UI. A confirmed
# platform failure may mark direct retry armed only if the synchronous guard clear succeeds.
# Uncertain timeout must retain the guard.
require(QUICK, "No channel was successfully launched", "no-channel retry boundary")
require(QUICK, "RecentDispatchGuard.clear(this);\n        dispatchStarted = false;", "guard clear before no-channel retry")
confirmed_start = QUICK.index("private void showDirectSendFailed")
confirmed_end = QUICK.index("private void showSendUncertain", confirmed_start)
confirmed = QUICK[confirmed_start:confirmed_end]
require(confirmed, "boolean guardCleared = RecentDispatchGuard.clear(this);", "checked guard clear after confirmed send failure")
require(confirmed, "if (guardCleared)", "confirmed-failure clear result branch")
require(confirmed, "ONE_PRESS_RETRY_ARMED=CONFIRMED_FAILURE", "truthful retry-armed marker")
require(confirmed, "ONE_PRESS_RETRY_GUARD_CLEAR_FAILED=CONFIRMED_FAILURE", "truthful retry-clear-failed marker")

uncertain_start = QUICK.index("private void showSendUncertain")
uncertain_end = QUICK.index("private void showRecentDispatchGuard", uncertain_start)
uncertain = QUICK[uncertain_start:uncertain_end]
forbid(uncertain, "RecentDispatchGuard.clear", "guard clear during uncertain timeout")
forbid(uncertain, "dispatchStarted = false", "retry re-arm during uncertain timeout")

# Explicit resend must not first clear the old guard. It keeps the old guard in place and
# launchCombinedHelp must persist a fresh guard before any direct SMS attempt.
resend_start = QUICK.index("private void showRecentDispatchGuard")
resend_end = QUICK.index("private boolean openPreparedSms", resend_start)
resend = QUICK[resend_start:resend_end]
require(resend, "ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1", "explicit resend evidence")
require(resend, "launchCombinedHelp(contact, config.oneTapMessage)", "explicit resend through guarded combined path")
forbid(resend, "RecentDispatchGuard.clear(this)", "unguarded gap before explicit resend")

print("RECENT DISPATCH GUARD PASS: 45s timestamp-only guard persists synchronously; canonical target precedes guard; clock rollback/failed expiry clear fail closed; persistence failure disables direct SMS; confirmed-failure retry evidence is truthful; explicit resend preserves guard until a fresh guard is persisted")