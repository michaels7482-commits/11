#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = (ROOT / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
LAUNCHER = (ROOT / "app/src/main/java/app/lomehakim/pilot/LauncherActivity.java").read_text(encoding="utf-8")
HOME = (ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java").read_text(encoding="utf-8")
QUICK = (ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java").read_text(encoding="utf-8")
SETUP = (ROOT / "app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java").read_text(encoding="utf-8")
WIDGET_SETUP = (ROOT / "app/src/main/java/app/lomehakim/pilot/WidgetSetupActivity.java").read_text(encoding="utf-8")
WIDGET = (ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java").read_text(encoding="utf-8")
WIDGET_INFO = (ROOT / "app/src/main/res/xml/quick_help_widget_info.xml").read_text(encoding="utf-8")
SHORTCUTS = (ROOT / "app/src/main/res/xml/shortcuts.xml").read_text(encoding="utf-8")


def fail(msg: str) -> None:
    raise SystemExit("ENTRYPOINT SECURITY FAIL: " + msg)


def activity_window(name: str, width: int = 700) -> str:
    marker = f'android:name="app.lomehakim.pilot.{name}"'
    if marker not in MANIFEST:
        fail(f"missing manifest entry {name}")
    start = MANIFEST.index(marker)
    return MANIFEST[start:start + width]


def require(condition: bool, msg: str) -> None:
    if not condition:
        fail(msg)


def main() -> None:
    launcher_manifest = activity_window("LauncherActivity")
    home_manifest = activity_window("HomeActivity", 300)
    quick_manifest = activity_window("QuickHelpActivity", 350)
    main_manifest = activity_window("MainActivity", 260)
    setup_manifest = activity_window("OneTapSetupActivity", 300)
    widget_setup_manifest = activity_window("WidgetSetupActivity", 520)
    sms_manifest = activity_window("SmsSentReceiver", 260)

    require('android:exported="true"' in launcher_manifest, "LauncherActivity must be exported")
    require("android.intent.action.MAIN" in launcher_manifest and "android.intent.category.LAUNCHER" in launcher_manifest,
            "LauncherActivity must be the sole ordinary launcher boundary")
    require('android:exported="false"' in home_manifest, "HomeActivity must remain internal")
    require('android:exported="false"' in quick_manifest, "QuickHelpActivity must remain internal")
    require('android:exported="false"' in main_manifest, "MainActivity must remain internal")
    require('android:exported="false"' in setup_manifest, "OneTapSetupActivity with SOS target/permission controls must remain internal")
    require('android:exported="false"' in sms_manifest, "SmsSentReceiver must remain internal")

    require('android:exported="true"' in widget_setup_manifest,
            "WidgetSetupActivity must remain the narrow exported widget-config boundary")
    require("android.appwidget.action.APPWIDGET_CONFIGURE" in widget_setup_manifest,
            "WidgetSetupActivity must be exported only for the Android widget-config action")
    require('android:configure="app.lomehakim.pilot.WidgetSetupActivity"' in WIDGET_INFO,
            "widget metadata must route configuration through the validated wrapper")
    require("AppWidgetManager.ACTION_APPWIDGET_CONFIGURE.equals(incoming.getAction())" in WIDGET_SETUP,
            "widget wrapper must reject non-configure actions")
    require("getAppWidgetInfo(widgetId)" in WIDGET_SETUP,
            "widget wrapper must resolve the supplied widget id")
    require("new ComponentName(this, QuickHelpWidgetProvider.class)" in WIDGET_SETUP,
            "widget wrapper must bind validation to the SOS widget provider")
    require("expected.equals(info.provider)" in WIDGET_SETUP,
            "widget wrapper must reject ids owned by another provider")
    require("new Intent(this, OneTapSetupActivity.class)" in WIDGET_SETUP,
            "validated widget wrapper must delegate to internal SOS setup")
    require("QuickHelpActivity" not in WIDGET_SETUP,
            "exported widget setup must never dispatch emergency help")
    require('STATE_INTERNAL_SETUP_STARTED = "state_internal_setup_started"' in WIDGET_SETUP,
            "widget wrapper must persist whether internal setup already launched")
    require("savedInstanceState.getBoolean(" in WIDGET_SETUP and "STATE_INTERNAL_SETUP_STARTED" in WIDGET_SETUP,
            "widget wrapper must restore duplicate-prevention state")
    require("outState.putBoolean(STATE_INTERNAL_SETUP_STARTED, internalSetupStarted)" in WIDGET_SETUP,
            "widget wrapper must save duplicate-prevention state")
    require("if (internalSetupStarted) return;" in WIDGET_SETUP,
            "widget wrapper must never relaunch setup after recreation")
    require("internalSetupStarted = true;" in WIDGET_SETUP,
            "widget wrapper must latch before launching private setup")

    require("new Intent(this, HomeActivity.class)" in LAUNCHER, "launcher must only open Home")
    require("QuickHelpActivity" not in LAUNCHER, "exported launcher must never dispatch QuickHelp")
    require("ACTION_RED" not in LAUNCHER and "app.lomehakim.pilot.RED" not in LAUNCHER,
            "exported launcher must never interpret RED")

    require('android:targetClass="app.lomehakim.pilot.LauncherActivity"' in SHORTCUTS,
            "static shortcut must target inert launcher")
    require('android:action="android.intent.action.VIEW"' in SHORTCUTS,
            "static shortcut must use non-distress action")
    require("app.lomehakim.pilot.RED" not in SHORTCUTS,
            "static shortcut must not expose RED action")

    require("new Intent(context, QuickHelpActivity.class)" in WIDGET,
            "widget must retain app-created direct QuickHelp PendingIntent")
    require("PendingIntent.getActivity" in WIDGET,
            "widget direct route must be represented by a PendingIntent")
    require("new Intent(this, QuickHelpActivity.class)" in HOME,
            "actual in-app RED press must still route to QuickHelp")
    require("new Intent(this, OneTapSetupActivity.class)" in HOME,
            "in-app setup must route directly to the private setup Activity")
    require("launchCombinedHelp" in QUICK and "sendTextMessage" in QUICK,
            "QuickHelp remains the one-press dispatch owner")

    print("ENTRYPOINT SECURITY PASS: launcher inert; SOS setup internal; exported widget wrapper validates action+provider id and is recreation-safe; RED dispatch stays private/PendingIntent-only")


if __name__ == "__main__":
    main()
