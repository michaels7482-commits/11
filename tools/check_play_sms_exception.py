#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"
SETUP = ROOT / "app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java"
STORE = ROOT / "org-config/store-listing-he.json"
DECL = ROOT / "docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md"
PRIVACY = ROOT / "docs/PRIVACY_HE.md"


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"PLAY SMS GATE FAIL: missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"PLAY SMS GATE FAIL: forbidden {label}: {needle}")


def main() -> None:
    manifest = MANIFEST.read_text(encoding="utf-8")
    quick = QUICK.read_text(encoding="utf-8")
    setup = SETUP.read_text(encoding="utf-8")
    store = STORE.read_text(encoding="utf-8")
    decl = DECL.read_text(encoding="utf-8")
    privacy = PRIVACY.read_text(encoding="utf-8")

    # Google Play restricted-permission scope: SEND_SMS only, no broad SMS/contact/location access.
    require(manifest, 'android.permission.SEND_SMS', "SEND_SMS permission")
    for forbidden_permission in (
        'android.permission.READ_SMS',
        'android.permission.RECEIVE_SMS',
        'android.permission.READ_CONTACTS',
        'android.permission.ACCESS_FINE_LOCATION',
        'android.permission.ACCESS_COARSE_LOCATION',
        'android.permission.CALL_PHONE',
        'android.permission.INTERNET',
    ):
        forbid(manifest, forbidden_permission, "unneeded high-scope permission")

    # Core emergency functionality must be explicit in implementation and store copy.
    require(quick, "sendTextMessage(contact.phone", "direct SMS to explicit private target")
    require(quick, "contactById(config.oneTapContactId)", "exact one-press recipient lookup")
    require(quick, "ONE_PRESS_SMS_RESULT=OK", "platform callback before success wording")
    require(quick, "openWhatsApp(contact.phone", "same-target WhatsApp fallback/prefill")
    require(store, "למצב האדום ניתן להגדיר מראש יעד SOS פרטי מדויק", "store one-press core-function disclosure")
    require(store, "האפליקציה יכולה לנסות לשלוח SMS ישירות", "store direct-SMS core-function disclosure")

    # Permission must be requested while calm, after an exact target is chosen and explained.
    require(setup, "למי SOS בלחיצה אחת יפנה? בוחרים עכשיו בזמן רגוע", "calm exact-target selection")
    require(setup, "requestPermissions(new String[]{Manifest.permission.SEND_SMS}", "runtime SEND_SMS request")
    require(setup, "האפליקציה עצמה מבקשת רק SEND_SMS", "prominent narrow-scope disclosure")

    # Submission packet must identify the official physical-safety/emergency-alert exception.
    require(decl, "Physical safety / emergency alerts to send SMS", "official exception category")
    require(decl, "Permissions Declaration Form", "Play permissions declaration workflow")
    require(decl, "סרטון חובה לבודק Google Play", "reviewer demo evidence")
    require(privacy, "SEND_SMS", "privacy-policy permission disclosure")

    print("PLAY SMS GATE PASS: emergency SEND_SMS use is narrow, exact-target, disclosed, and Play-submission-ready")


if __name__ == "__main__":
    main()
