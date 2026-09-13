#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "app/src/main/java/app/lomehakim/pilot/PhoneTargetCanonicalizer.java"
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"


def fail(message: str) -> None:
    print(f"PHONE TARGET CANONICALIZATION FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    require(HELPER.is_file(), f"missing {HELPER}")
    require(QUICK.is_file(), f"missing {QUICK}")

    helper = HELPER.read_text(encoding="utf-8")
    quick = QUICK.read_text(encoding="utf-8")

    require('static String canonicalize(String raw)' in helper,
            "canonicalizer entrypoint missing")
    require('digits.startsWith("00")' in helper,
            "explicit 00 international prefix must be supported")
    require('trimmed.startsWith("+")' in helper,
            "explicit + international prefix must be preserved")
    require('digits.startsWith("972")' in helper,
            "explicit Israeli country code must be accepted")
    require('digits.startsWith("0") && digits.length() >= 9 && digits.length() <= 10' in helper,
            "Israel-local numbers must canonicalize only inside the reviewed length window")
    require('return "+972" + digits.substring(1);' in helper,
            "Israel-local canonicalization must produce one +972 endpoint")
    require('digits.length() < 8 || digits.length() > 15' in helper,
            "canonical target must enforce bounded international length")
    require('explicitInternational && digits.startsWith("0")' in helper,
            "explicit international target with zero-leading country code must fail closed")
    require('A bare number with no explicit country code is ambiguous; never guess.' in helper,
            "ambiguous foreign/local bare numbers must fail closed")
    require('static String whatsAppDigits(String raw)' in helper,
            "WhatsApp must derive from the same canonical endpoint")

    launch_start = quick.find('private void launchCombinedHelp(')
    guard_pos = quick.find('RecentDispatchGuard.record(this)', launch_start)
    canonical_pos = quick.find('String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(', launch_start)
    require(launch_start >= 0 and canonical_pos > launch_start and guard_pos > canonical_pos,
            "one-press target must canonicalize before duplicate-guard persistence")

    require('ONE_PRESS_DIRECT_UNAVAILABLE=PHONE_NOT_CANONICALIZABLE' in quick,
            "ambiguous target must fail closed with explicit evidence")
    require('ONE_PRESS_TARGET_CANONICALIZED=1' in quick,
            "one-press flow must attest canonical target selection without logging the number")
    require('attemptDirectSms(contact, canonicalPhone, exactMessage)' in quick,
            "direct SMS must receive the canonical target")
    require('manager.sendTextMessage(canonicalPhone, null, message, sentIntent, null)' in quick,
            "SmsManager must send to the canonical target")
    require('openWhatsApp(canonicalPhone, exactMessage)' in quick,
            "WhatsApp in the one-press path must receive the same canonical target")
    require('openPreparedSms(canonicalPhone, exactMessage)' in quick,
            "prepared SMS in the one-press path must receive the same canonical target")
    require('PhoneTargetCanonicalizer.whatsAppDigits(phone)' in quick,
            "WhatsApp digits must derive from the shared canonicalizer")
    require('PhoneTargetCanonicalizer.canonicalize(phone)' in quick,
            "dialer/SMS fallbacks must use shared canonicalization")

    require('sendTextMessage(contact.phone' not in quick,
            "direct SMS must never bypass canonical target binding")
    require('private String normalizeForWhatsApp' not in quick,
            "per-channel WhatsApp normalization must not diverge from canonical target logic")
    require('"972" + d.substring(1)' not in quick,
            "QuickHelp must not keep a second country-normalization implementation")

    print("PHONE TARGET CANONICALIZATION PASS: one fail-closed canonical endpoint is selected before the duplicate guard and reused by direct SMS, prepared SMS, WhatsApp and dialer")


if __name__ == "__main__":
    main()
