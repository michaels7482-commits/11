#!/usr/bin/env python3
import json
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
    store_listing = json.loads(store).get("fullDescription", "")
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

    # Core emergency behavior must match the public disclosure exactly and must use the
    # already-reviewed canonical target across every automatic one-press channel.
    require(quick, "PhoneTargetCanonicalizer.canonicalize(", "canonical target selection")
    require(quick, "manager.sendTextMessage(canonicalPhone, null, message", "direct SMS to canonical exact private target")
    require(quick, "contactById(config.oneTapContactId)", "exact one-press recipient lookup")
    require(quick, "ONE_PRESS_SMS_RESULT=OK", "platform callback before success wording")
    require(quick, "openInstalledWhatsApp(canonicalPhone, exactMessage)", "installed WhatsApp handoff to same canonical target")
    forbid(quick, "sendTextMessage(contact.phone", "raw contact phone in direct SMS")
    require(store_listing, "למצב האדום ניתן להגדיר מראש יעד SOS פרטי מדויק", "store exact-target disclosure")
    require(store_listing, "לחיצה אחת על SOS מנסה לשלוח SMS קצר ישירות לאותו אדם", "store direct-SMS behavior")
    require(store_listing, "פותחת WhatsApp לאותו אדם עם אותה הודעה מוכנה", "store same-target WhatsApp behavior")
    require(store_listing, "WhatsApp שומר את פעולת השליחה הסופית בידי המשתמש", "store WhatsApp user-control truth")
    require(store_listing, "האפליקציה אינה מחליפה את הנמען", "store same-recipient fallback truth")
    forbid(store_listing, "WhatsApp נשלח אוטומטית", "false automatic-WhatsApp claim")

    # Permission must be requested while calm, after an exact target is chosen and explained.
    require(setup, "למי SOS בלחיצה אחת יפנה? בוחרים עכשיו בזמן רגוע", "calm exact-target selection")
    require(setup, "requestPermissions(new String[]{Manifest.permission.SEND_SMS}", "runtime SEND_SMS request")
    require(setup, "האפליקציה עצמה מבקשת רק SEND_SMS", "prominent narrow-scope disclosure")
    require(setup, "WhatsApp עצמו שומר את פעולת השליחה הסופית בידי המשתמש", "prominent WhatsApp final-send disclosure")

    # Privacy policy must describe the same channel and fallback behavior.
    require(privacy, "לחיצה אחת על 🔴 מנסה לשלוח SMS קצר ישירות לאותו אדם", "privacy direct-SMS behavior")
    require(privacy, "פותחת WhatsApp לאותו אדם עם אותה הודעה מוכנה", "privacy WhatsApp prefill behavior")
    require(privacy, "האפליקציה אינה שולחת WhatsApp אוטומטית בשם המשתמש", "privacy no-auto-WhatsApp truth")
    require(privacy, "האפליקציה אינה בוחרת נמען אחר", "privacy exact-recipient fallback")

    # Current Play policy explicitly lists Physical safety/emergency alerts to send SMS
    # as an eligible SEND_SMS exception, subject to Play review/approval and declaration.
    # Our weaker user-mediated fallbacks do not provide the same one-press direct-SMS core
    # behavior at the moment of distress and therefore do not silently replace it.
    require(decl, "Physical safety / emergency alerts to send SMS", "official exception category")
    require(decl, "פונקציונליות ליבה של האפליקציה ואין חלופה שנותנת את אותה יכולת בזמן חירום", "no-equivalent-alternative policy rationale")
    require(decl, "without requiring the user to complete additional SMS UI steps at the moment of distress", "why direct SMS is core")
    require(decl, "therefore does not provide the same direct-SMS one-press capability", "SMS Intent is not equivalent")
    require(decl, "does not replace the direct SMS capability because WhatsApp still requires the user’s final send action", "WhatsApp is not equivalent")
    require(decl, "Permissions Declaration Form", "Play permissions declaration workflow")
    require(decl, "in the same user action, opens WhatsApp to the same contact with the same message prefilled", "English reviewer one-press truth")
    require(decl, "WhatsApp retains the final send action under the user’s control", "English reviewer WhatsApp user control")
    require(decl, "סרטון חובה לבודק Google Play", "reviewer demo evidence")
    require(decl, "WhatsApp עדיין משאיר את פעולת \"שלח\" בידי המשתמש", "review script WhatsApp user control")
    require(decl, "https://support.google.com/googleplay/android-developer/answer/10208820", "official SMS policy source")
    require(decl, "https://support.google.com/googleplay/android-developer/answer/9214102", "official declaration-process source")

    print("PLAY SMS GATE PASS: SEND_SMS remains narrow exact-target emergency core functionality; direct SMS uses one canonical target; installed WhatsApp handoff is same-target and user-finalized; Play declaration/video evidence remains required")


if __name__ == "__main__":
    main()
