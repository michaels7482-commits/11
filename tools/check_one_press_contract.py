#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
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
    widget = WIDGET.read_text(encoding="utf-8")
    shortcuts = SHORTCUTS.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")

    # Exact target and fail-closed invariant.
    require(quick, "explicitOneTapContact()", "exact preconfigured RED target")
    require(quick, "personalDataLoadFailed()", "encrypted-store fail-closed check")

    # One user action must attempt SMS and WhatsApp-prepared handoff together.
    require(quick, "launchCombinedHelp(oneTap, config.oneTapMessage)", "combined one-press entry")
    require(quick, "smsRequested = attemptDirectSms(contact)", "direct SMS attempt")
    require(quick, "openWhatsApp(contact.phone, message)", "WhatsApp prepared handoff")
    require(quick, "ONE_PRESS_CHANNELS=SMS_REQUESTED+WHATSAPP_PREFILLED", "dual-channel evidence marker")

    # Do not regress the red emergency surface back to channel-selection buttons.
    forbid(quick, 'new String[]{"SMS — הודעה מוכנה", "WhatsApp — הודעה מוכנה", "חיוג"}', "three-choice emergency menu")
    require(quick, '"שלח עזרה — SMS + WhatsApp"', "single combined manual fallback action")

    # Focused home and every red fast path must converge on QuickHelpActivity.
    require(home, "new Intent(this, QuickHelpActivity.class)", "red Home route")
    require(home, "MainActivity.ACTION_RED.equals(action)", "red launcher shortcut route")
    require(widget, "new Intent(context, QuickHelpActivity.class)", "widget direct route")
    require(shortcuts, 'android:targetClass="app.lomehakim.pilot.HomeActivity"', "static shortcut route")

    # QuickHelp remains non-exported; launcher-safe Home is the exported boundary.
    require(manifest, 'android:name="app.lomehakim.pilot.QuickHelpActivity"', "QuickHelp manifest entry")
    quick_idx = manifest.index('android:name="app.lomehakim.pilot.QuickHelpActivity"')
    quick_window = manifest[quick_idx:quick_idx + 300]
    require(quick_window, 'android:exported="false"', "non-exported QuickHelp")
    require(manifest, 'android:name="app.lomehakim.pilot.HomeActivity"', "Home manifest entry")

    print("ONE_PRESS PASS: red Home/widget/shortcut converge on exact-target combined SOS")


if __name__ == "__main__":
    main()
