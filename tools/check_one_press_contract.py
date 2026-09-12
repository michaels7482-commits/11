#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
SETUP = ROOT / "app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java"
WIDGET = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java"
SHORTCUTS = ROOT / "app/src/main/res/xml/shortcuts.xml"
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"ONE_PRESS FAIL: missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"ONE_PRESS FAIL: forbidden {label}: {needle}")


def main() -> None:
    quick = QUICK.read_text(encoding="utf-8")
    home = HOME.read_text(encoding="utf-8")
    setup = SETUP.read_text(encoding="utf-8")
    widget = WIDGET.read_text(encoding="utf-8")
    shortcuts = SHORTCUTS.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")

    # Exact target and fail-closed invariant.
    require(quick, "explicitOneTapContact()", "exact preconfigured RED target")
    require(quick, "personalDataLoadFailed()", "encrypted-store fail-closed check")
    require(setup, "config.setOneTapContact(contact.id)", "calm exact-target setup")
    require(setup, "Manifest.permission.SEND_SMS", "narrow SEND_SMS permission request")

    # One user action must attempt SMS and WhatsApp-prepared handoff together.
    require(quick, "launchCombinedHelp(oneTap, config.oneTapMessage)", "combined one-press entry")
    require(quick, "smsRequested = attemptDirectSms(contact, exactMessage)", "direct SMS with exact message")
    require(quick, "openWhatsApp(contact.phone, exactMessage)", "WhatsApp with exact same message")
    require(quick, "manager.sendTextMessage(contact.phone, null, message", "SMS dispatch uses caller-provided message")
    require(quick, "directMessage = message", "message retained for failure/timeout fallback")
    require(quick, "openPreparedSms(contact, exactMessage)", "composer fallback keeps exact message")
    require(quick, "ONE_PRESS_CHANNELS=SMS_REQUESTED+WHATSAPP_PREFILLED", "dual-channel evidence marker")

    # The SMS result callback is a single-use capability. Keep it immutable and one-shot so a
    # stale callback cannot be replayed after the current dispatch lifecycle has completed.
    require(quick, "PendingIntent.FLAG_ONE_SHOT | PendingIntent.FLAG_IMMUTABLE", "one-shot immutable SMS callback")
    forbid(quick, "PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE", "reusable SMS result callback")

    # Every emergency RED combined send uses the short canonical oneTap copy. User-editable
    # redMessage remains available elsewhere, but not in the direct emergency transport path.
    require(quick, "launchCombinedHelp(first, config.oneTapMessage)", "single-contact RED uses short SOS copy")
    require(quick, "launchCombinedHelp(c, config.oneTapMessage)", "chosen RED contact uses short SOS copy")
    forbid(quick, "launchCombinedHelp(first, config.redMessage)", "long RED copy in emergency transport")
    forbid(quick, "launchCombinedHelp(c, config.redMessage)", "long RED copy in chosen emergency transport")

    # Do not regress the red emergency surface back to channel-selection buttons.
    forbid(quick, 'new String[]{"SMS — הודעה מוכנה", "WhatsApp — הודעה מוכנה", "חיוג"}', "three-choice emergency menu")
    require(quick, '"שלח עזרה — SMS + WhatsApp"', "single combined manual fallback action")

    # Focused home and every red fast path must converge on QuickHelpActivity.
    require(home, "new Intent(this, QuickHelpActivity.class)", "red Home route")
    require(home, "MainActivity.ACTION_RED.equals(action)", "red launcher shortcut route")
    require(widget, "new Intent(context, QuickHelpActivity.class)", "widget direct route")
    require(shortcuts, 'android:targetClass="app.lomehakim.pilot.HomeActivity"', "static shortcut route")

    # One-press target setup must be available inside the app, not only through widget setup.
    require(home, "new Intent(this, OneTapSetupActivity.class)", "in-app calm one-press setup")
    require(home, '"⚡ הגדרת SOS בלחיצה אחת"', "visible calm setup menu entry")

    # The distress Home stays focused: one secondary action after the traffic light.
    require(home, 'Button more = secondaryButton("🤝 עוד עזרה והגדרות")', "single secondary Home action")
    forbid(home, 'Button peers =', "extra peer-support Home button")
    forbid(home, 'Button manage =', "extra management Home button")
    forbid(home, 'Button about =', "extra access-info Home button")

    # QuickHelp remains non-exported; launcher-safe Home is the exported boundary.
    require(manifest, 'android:name="app.lomehakim.pilot.QuickHelpActivity"', "QuickHelp manifest entry")
    quick_idx = manifest.index('android:name="app.lomehakim.pilot.QuickHelpActivity"')
    quick_window = manifest[quick_idx:quick_idx + 300]
    require(quick_window, 'android:exported="false"', "non-exported QuickHelp")
    require(manifest, 'android:name="app.lomehakim.pilot.HomeActivity"', "Home manifest entry")

    print("ONE_PRESS PASS: exact-target short SOS copy -> direct SMS + same-message WhatsApp; one-shot callback; all red fast paths converge")


if __name__ == "__main__":
    main()
