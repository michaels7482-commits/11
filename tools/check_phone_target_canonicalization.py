#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "app/src/main/java/app/lomehakim/pilot/PhoneTargetCanonicalizer.java"
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"
SETUP = ROOT / "app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java"
CONFIG = ROOT / "app/src/main/java/app/lomehakim/pilot/AppConfig.java"


def fail(message: str) -> None:
    print(f"PHONE TARGET CANONICALIZATION FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    for path in (HELPER, QUICK, SETUP, CONFIG):
        require(path.is_file(), f"missing {path}")

    helper = HELPER.read_text(encoding="utf-8")
    quick = QUICK.read_text(encoding="utf-8")
    setup = SETUP.read_text(encoding="utf-8")
    config = CONFIG.read_text(encoding="utf-8")

    require('static String canonicalize(String raw)' in helper,
            "canonicalizer entrypoint missing")
    require('trimmed.matches("[0-9+().\\\\-\\\\s]+")' in helper,
            "phone canonicalizer must allow only ordinary visual phone formatting")
    require("int plus = trimmed.indexOf('+');" in helper,
            "plus-sign position must be checked")
    require("plus != 0 || trimmed.indexOf('+', 1) >= 0" in helper,
            "plus must appear at most once and only at the start")
    require('Extension/pause/wait syntax' in helper,
            "extension/pause/wait rejection must remain explicit")
    require('trimmed.matches(".*\\\\(\\\\s*0\\\\s*\\\\).*")' in helper,
            "ambiguous explicit international (0) trunk notation must fail closed")
    require('digits.startsWith("00")' in helper,
            "explicit 00 international prefix must be supported")
    require('trimmed.startsWith("+")' in helper,
            "explicit + international prefix must be preserved")
    require('digits.startsWith("9720")' in helper,
            "Israeli country code followed by domestic trunk zero must fail closed")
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

    # Model-level routing is the final calm-time boundary: an old/legacy contact may
    # remain stored for editing, but an ambiguous number must never be returned as RED
    # or retained as an active one-tap target. RED routing returns a frozen canonical
    # snapshot so downstream emergency UI never sees the raw endpoint again.
    require('private boolean emergencyTargetReady(SupportContact contact)' in config,
            "model emergency-target readiness helper missing")
    require('PhoneTargetCanonicalizer.canonicalize(contact.phone)' in config,
            "model readiness must reuse the canonicalizer")
    require('private SupportContact emergencySnapshot(SupportContact contact)' in config,
            "model canonical snapshot helper missing")
    require('return new SupportContact(contact.id, contact.name, canonicalPhone, contact.role,' in config,
            "canonical snapshot must preserve identity while replacing only the phone endpoint")
    require('SupportContact redSelected = selected != null && selected.red ? selected : null;' in config,
            "one-tap lookup must preserve explicit RED check")
    require('return emergencyTargetReady(redSelected) ? redSelected : null;' in config,
            "one-tap lookup must reject ambiguous persisted targets")
    require('if (c == null || !c.red || !emergencyTargetReady(c)) return false;' in config,
            "one-tap persistence must reject ambiguous targets")

    contacts_start = config.find('List<SupportContact> contactsFor(MainActivity.Level level)')
    contacts_end = config.find('List<OfficialService> enabledServices()', contacts_start)
    contacts_body = config[contacts_start:contacts_end]
    require(contacts_start >= 0 and contacts_end > contacts_start,
            "contactsFor routing method missing")
    require('if (!c.allowed(level)) continue;' in contacts_body,
            "routing must preserve per-level permission filtering")
    require('if (level == MainActivity.Level.RED)' in contacts_body,
            "RED routing branch missing")
    require('SupportContact snapshot = emergencySnapshot(c);' in contacts_body,
            "RED routing must freeze a canonical snapshot")
    require('if (snapshot == null) continue;' in contacts_body,
            "ambiguous RED endpoint must be filtered fail-closed")
    require('out.add(snapshot);' in contacts_body,
            "RED routing must return the canonical snapshot")
    require('out.add(c);' in contacts_body,
            "GREEN/YELLOW routing must preserve the stored contact representation")
    require('if (level == MainActivity.Level.RED && !emergencyTargetReady(c)) continue;' not in contacts_body,
            "legacy filter-only RED routing must not replace canonical snapshot routing")
    require('if (c.oneTapContact() == null) c.oneTapContactId = "";' in config,
            "load must clear no-longer-ready one-tap target without guessing replacement")

    # Calm-time setup must prove the exact same target is usable before persisting
    # one-tap. Never tell the user SOS is active and discover ambiguity only in crisis.
    configure_start = setup.find('private void configureTarget(')
    configure_end = setup.find('@Override\n    protected void onRequestPermissionsResult', configure_start)
    configure = setup[configure_start:configure_end]
    setup_canonical = configure.find('PhoneTargetCanonicalizer.canonicalize(contact.phone)')
    setup_save = configure.find('config.setOneTapContact(contact.id)')
    require(configure_start >= 0 and configure_end > configure_start,
            "one-tap configureTarget method missing")
    require(setup_canonical >= 0 and setup_save > setup_canonical,
            "calm-time canonical validation must occur before persisting one-tap target")
    require('if (canonicalPhone.isEmpty())' in configure,
            "invalid calm-time target must fail closed")
    require('בלי שלוחה או השהיה' in configure,
            "calm-time UI must explain extension/pause incompatibility")
    require('chooseTarget(config.contactsFor(MainActivity.Level.RED))' in configure,
            "invalid one-tap target must return to safe target selection")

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
    require('openInstalledWhatsApp(canonicalPhone, exactMessage)' in quick,
            "automatic one-press WhatsApp handoff must use the same canonical target and an installed WhatsApp app")
    require('openPreparedSms(canonicalPhone, exactMessage)' in quick,
            "prepared SMS in the one-press path must receive the same canonical target")
    require('PhoneTargetCanonicalizer.whatsAppDigits(phone)' in quick,
            "WhatsApp digits must derive from the shared canonicalizer")
    require('PhoneTargetCanonicalizer.canonicalize(phone)' in quick,
            "dialer/SMS fallbacks must use shared canonicalization")

    # Once direct SMS is requested, failure/timeout callbacks can happen later. Freeze
    # the already-selected canonical endpoint into the callback snapshot instead of
    # retaining the original/raw contact phone and re-deriving the target later.
    snapshot = '''directTarget = new AppConfig.SupportContact(
                contact.id, contact.name, canonicalPhone, contact.role,
                contact.green, contact.yellow, contact.red);'''
    require(snapshot in quick,
            "direct-SMS callback state must snapshot the exact canonical endpoint")
    require('directTarget = contact;' not in quick,
            "post-dispatch callback state must not retain the raw contact target")

    failed_start = quick.find('private void showDirectSendFailed(')
    uncertain_start = quick.find('private void showSendUncertain(')
    recent_start = quick.find('private void showRecentDispatchGuard(')
    require(failed_start >= 0 and uncertain_start > failed_start and recent_start > uncertain_start,
            "post-dispatch fallback methods missing")
    failed_body = quick[failed_start:uncertain_start]
    uncertain_body = quick[uncertain_start:recent_start]
    require('openWhatsApp(contact.phone, exactMessage)' in failed_body,
            "confirmed-failure WhatsApp fallback must use the frozen callback target")
    require('openPreparedSms(contact.phone, exactMessage)' in failed_body,
            "confirmed-failure SMS composer must use the frozen callback target")
    require('openDialer(contact.phone)' in failed_body,
            "confirmed-failure dialer must use the frozen callback target")
    require('openWhatsApp(contact.phone, exactMessage)' in uncertain_body,
            "uncertain-timeout WhatsApp fallback must use the frozen callback target")
    require('openDialer(contact.phone)' in uncertain_body,
            "uncertain-timeout dialer must use the frozen callback target")

    require('sendTextMessage(contact.phone' not in quick,
            "direct SMS must never bypass canonical target binding")
    require('private String normalizeForWhatsApp' not in quick,
            "per-channel WhatsApp normalization must not diverge from canonical target logic")
    require('"972" + d.substring(1)' not in quick,
            "QuickHelp must not keep a second country-normalization implementation")

    print("PHONE TARGET CANONICALIZATION PASS: model RED routing returns canonical snapshots; calm setup rejects ambiguous targets; international trunk-prefix notation and extension/pause syntax fail closed; one canonical endpoint is frozen through every emergency fallback")


if __name__ == "__main__":
    main()
