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


# New guard state is intentionally tiny and non-sensitive: one monotonic timestamp
# plus Android's boot counter. The legacy wall timestamp is read/removed only.
require(GUARD, "static final long WINDOW_MS = 45_000L", "normal 45-second window")
require(GUARD, "static final long REBOOT_GUARD_MS = WINDOW_MS", "reboot grace matches normal duplicate window")
require(GUARD, 'LEGACY_KEY_LAST_STARTED_AT = "last_started_at_epoch_ms"', "legacy wall key")
require(GUARD, 'KEY_LAST_STARTED_ELAPSED = "last_started_at_elapsed_ms"', "monotonic timing anchor")
require(GUARD, 'KEY_LAST_STARTED_BOOT_COUNT = "last_started_boot_count"', "boot identity anchor")
require(GUARD, "Settings.Global.BOOT_COUNT", "Android boot counter source")
require(GUARD, "SystemClock.elapsedRealtime()", "monotonic Android clock")
require(GUARD, "if (bootCount < 0) return false;", "record fail-closed when boot identity unavailable")
require(GUARD, ".remove(LEGACY_KEY_LAST_STARTED_AT)", "legacy wall value removed on new record/clear")
require(GUARD, ".putLong(KEY_LAST_STARTED_ELAPSED, SystemClock.elapsedRealtime())", "monotonic anchor persistence")
require(GUARD, ".putInt(KEY_LAST_STARTED_BOOT_COUNT, bootCount)", "boot counter persistence")
require(GUARD, ".remove(KEY_LAST_STARTED_ELAPSED)", "monotonic anchor clear")
require(GUARD, ".remove(KEY_LAST_STARTED_BOOT_COUNT)", "boot counter clear")
require(GUARD, ".commit();", "synchronous atomic persistence")
require(GUARD, '.putLong(', "at least one long persistence call")
if GUARD.count(".putLong(") != 1:
    raise SystemExit("RECENT DISPATCH GUARD FAIL: expected exactly one persisted long timing anchor")
require(GUARD, '.putInt(', "at least one int persistence call")
if GUARD.count(".putInt(") != 1:
    raise SystemExit("RECENT DISPATCH GUARD FAIL: expected exactly one persisted boot counter")
forbid(GUARD, ".putLong(LEGACY_KEY_LAST_STARTED_AT", "new wall-clock persistence")
for forbidden_storage in ("putString(", "putStringSet(", "putFloat(", "putBoolean("):
    forbid(GUARD, forbidden_storage, "non-timing duplicate-guard persistence")

# Same-boot expiry must be based only on monotonic elapsed time and matching boot id.
require(GUARD, "if (bootNow < 0) return 0L;", "read-time fail-closed boot identity")
require(GUARD, "if (bootNow == bootThen)", "verified same-boot branch")
require(GUARD, "if (elapsedNow < elapsedThen) return 0L;", "impossible monotonic rollback fail-closed")
require(GUARD, "long elapsedAge = elapsedNow - elapsedThen;", "monotonic age calculation")
require(GUARD, "if (elapsedAge > WINDOW_MS)", "monotonic normal expiry")
require(GUARD, "wall-clock changes cannot shorten or extend", "wall-clock independence rationale")

# After a proven reboot, current-boot uptime controls the conservative grace. Keep the
# grace equal to the normal duplicate window so reboot uncertainty cannot silently turn
# into a multi-minute loss of one-press behavior.
require(GUARD, "if (elapsedNow <= REBOOT_GUARD_MS) return 0L;", "reboot grace based on current uptime")
require(GUARD, "keep the same conservative duplicate window after boot", "bounded reboot grace rationale")
require(GUARD, "without degrading one-press SOS for several minutes", "one-press reboot availability rationale")
require(GUARD, "if (!clear(context)) return 0L;", "failed expiry clear remains guarded")

# Legacy development state may still be read once for safe migration, but never rewritten.
require(GUARD, "long legacyThen = p.getLong(LEGACY_KEY_LAST_STARTED_AT, 0L);", "legacy migration read")
require(GUARD, "long legacyAge = System.currentTimeMillis() - legacyThen;", "legacy-only wall age")
require(GUARD, "if (legacyAge < 0L) return 0L;", "legacy rollback fail-closed")
require(GUARD, "if (legacyAge > WINDOW_MS)", "legacy bounded expiry")

# Exact one-tap launch must consult and persist the cross-process guard before auto-dispatch.
require(QUICK, "RecentDispatchGuard.isRecent(this)", "pre-dispatch process guard check")
require(QUICK, "ONE_PRESS_DUPLICATE_PREVENTED=RECENT_PROCESS_GUARD", "process-guard evidence marker")
require(QUICK, "if (!RecentDispatchGuard.record(this))", "fail-closed guard persistence check")
require(QUICK, "ONE_PRESS_DIRECT_UNAVAILABLE=DUPLICATE_GUARD_PERSIST_FAILED", "guard persistence failure evidence")
require(QUICK, "GUARD_PERSIST_FAILED=1", "fallback evidence after guard persistence failure")
require(QUICK, "showRecentDispatchGuard(oneTap)", "explicit recent-dispatch UI")
require(QUICK, '"שלח שוב במפורש"', "explicit user override only")

launch_start = QUICK.index("private void launchCombinedHelp")
canonical_pos = QUICK.index("String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(", launch_start)
record_pos = QUICK.index("RecentDispatchGuard.record(this)", launch_start)
if canonical_pos >= record_pos:
    raise SystemExit("RECENT DISPATCH GUARD FAIL: canonical target must be selected before guard persistence")

record_fail_start = QUICK.index("if (!RecentDispatchGuard.record(this))")
record_fail_end = QUICK.index("boolean smsRequested = false;", record_fail_start)
record_fail = QUICK[record_fail_start:record_fail_end]
forbid(record_fail, "attemptDirectSms(", "direct SMS after duplicate-guard persistence failure")
forbid(record_fail, "sendTextMessage(", "raw SMS send after duplicate-guard persistence failure")
require(record_fail, "openInstalledWhatsApp(canonicalPhone, exactMessage)", "installed-app-only canonical WhatsApp fallback on guard persistence failure")
require(record_fail, "openPreparedSms(canonicalPhone, exactMessage)", "canonical prepared-SMS fallback on guard persistence failure")
require(record_fail, "return;", "fail-closed return before direct SMS path")

# Only a live Activity handling its own confirmed failure may clear/re-arm. Uncertain
# timeout must retain the guard, and explicit resend never pre-clears it.
confirmed_start = QUICK.index("private void showDirectSendFailed")
confirmed_end = QUICK.index("private void showSendUncertain", confirmed_start)
confirmed = QUICK[confirmed_start:confirmed_end]
require(confirmed, "boolean guardCleared = RecentDispatchGuard.clear(this);", "checked live-activity clear after confirmed failure")
require(confirmed, "ONE_PRESS_RETRY_ARMED=CONFIRMED_FAILURE", "truthful retry-armed marker")
require(confirmed, "ONE_PRESS_RETRY_GUARD_CLEAR_FAILED=CONFIRMED_FAILURE", "truthful retry-clear-failed marker")

uncertain_start = QUICK.index("private void showSendUncertain")
uncertain_end = QUICK.index("private void showRecentDispatchGuard", uncertain_start)
uncertain = QUICK[uncertain_start:uncertain_end]
forbid(uncertain, "RecentDispatchGuard.clear", "guard clear during uncertain timeout")
forbid(uncertain, "dispatchStarted = false", "retry re-arm during uncertain timeout")

resend_start = QUICK.index("private void showRecentDispatchGuard")
resend_end = QUICK.index("private boolean openPreparedSms", resend_start)
resend = QUICK[resend_start:resend_end]
require(resend, "ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1", "explicit resend evidence")
require(resend, "launchCombinedHelp(contact, config.oneTapMessage)", "explicit resend through guarded combined path")
forbid(resend, "RecentDispatchGuard.clear(this)", "unguarded gap before explicit resend")

print("RECENT DISPATCH GUARD PASS: current guard state is wall-clock-free, boot-aware and monotonic; reboot grace is bounded to the normal duplicate window; unavailable boot identity fails closed; explicit resend remains user-controlled")
