#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
SETUP = ROOT / "app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java"
SMS_RECEIVER = ROOT / "app/src/main/java/app/lomehakim/pilot/SmsSentReceiver.java"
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
    sms_receiver = SMS_RECEIVER.read_text(encoding="utf-8")
    widget = WIDGET.read_text(encoding="utf-8")
    shortcuts = SHORTCUTS.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")

    # Exact target and fail-closed invariant.
    require(quick, "explicitOneTapContact()", "exact preconfigured RED target")
    require(quick, "personalDataLoadFailed()", "encrypted-store fail-closed check")
    require(setup, "config.setOneTapContact(contact.id)", "calm exact-target setup")
    require(setup, "Manifest.permission.SEND_SMS", "narrow SEND_SMS permission request")

    # Calm-time readiness must expose SMS limitations before a crisis.
    require(setup, "finishConfiguredWithReadiness", "calm-time readiness check")
    require(setup, "PackageManager.FEATURE_TELEPHONY_MESSAGING", "calm-time SMS hardware check")
    require(setup, "SubscriptionManager.getDefaultSmsSubscriptionId()", "calm-time default SMS subscription check")
    require(setup, "SubscriptionManager.INVALID_SUBSCRIPTION_ID", "calm-time no-default-SIM detection")
    require(setup, "SIM ברירת מחדל לשליחת SMS", "clear calm-time dual-SIM guidance")

    # One user action must attempt SMS and WhatsApp-prepared handoff together.
    require(quick, "launchCombinedHelp(oneTap, config.oneTapMessage)", "combined one-press entry")
    require(quick, "smsRequested = attemptDirectSms(contact, exactMessage)", "direct SMS with exact message")
    require(quick, "openWhatsApp(contact.phone, exactMessage)", "WhatsApp with exact same message")
    require(quick, "manager.sendTextMessage(contact.phone, null, message", "SMS dispatch uses caller-provided message")
    require(quick, "directMessage = message", "message retained for failure/timeout fallback")
    require(quick, "openPreparedSms(contact, exactMessage)", "composer fallback keeps exact message")
    require(quick, "ONE_PRESS_CHANNELS=SMS_REQUESTED+WHATSAPP_PREFILLED", "dual-channel evidence marker")

    # The SMS callback must survive Activity/process loss and remain impossible to spoof externally.
    require(quick, "new Intent(this, SmsSentReceiver.class)", "explicit process-resilient sent PendingIntent target")
    require(quick, ".setAction(SmsSentReceiver.ACTION_SMS_SENT)", "internal sent callback action")
    require(quick, ".putExtra(SmsSentReceiver.EXTRA_DISPATCH_ID, currentSentAction)", "opaque callback correlation token")
    require(quick, "intent.getIntExtra(SmsSentReceiver.EXTRA_RESULT_CODE, getResultCode())", "relayed platform result code")
    require(sms_receiver, "PROCESS_RESILIENT=1", "process-resilient callback evidence marker")
    require(sms_receiver, "context.sendBroadcast(relay)", "same-package live-Activity result relay")
    require(sms_receiver, "new Intent(dispatchId)", "opaque per-dispatch relay action")
    forbid(sms_receiver, "SmsManager", "SMS sending from result receiver")
    forbid(sms_receiver, "sendTextMessage", "automatic retry from result receiver")
    forbid(sms_receiver, "contact.phone", "phone number in result receiver")
    forbid(sms_receiver, "directMessage", "message content in result receiver")

    # The SMS result callback is a single-use capability. A stale callback must not be reusable.
    require(quick, "PendingIntent.FLAG_ONE_SHOT | PendingIntent.FLAG_IMMUTABLE", "one-shot immutable SMS callback")
    forbid(quick, "PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE", "reusable SMS result callback")

    # Activity/process recreation must never re-dispatch SOS automatically.
    require(quick, 'STATE_DISPATCH_STARTED = "state_dispatch_started"', "saved duplicate-prevention state")
    require(quick, "savedInstanceState.getBoolean(STATE_DISPATCH_STARTED, false)", "restore duplicate-prevention state")
    require(quick, "outState.putBoolean(STATE_DISPATCH_STARTED, dispatchStarted)", "persist duplicate-prevention state")
    require(quick, "ONE_PRESS_DUPLICATE_PREVENTED=ACTIVITY_RECREATED", "recreation duplicate-prevention evidence")
    require(quick, "ONE_PRESS_DUPLICATE_PREVENTED=REENTRY", "same-instance duplicate-prevention evidence")
    require(quick, "dispatchStarted = true", "dispatch latch before channel launch")
    require(quick, "dispatchStarted = false;\n        showQuickHelp();", "retry only after every channel failed to launch")

    # Dual-SIM / missing permission / missing transport branches must fail safely and never guess.
    require(quick, "SubscriptionManager.getDefaultSmsSubscriptionId()", "default SMS subscription lookup")
    require(quick, "SubscriptionManager.INVALID_SUBSCRIPTION_ID", "no-default-SIM detection")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=NO_DEFAULT_SMS_SUBSCRIPTION", "no-default-SIM evidence marker")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED", "permission-denied evidence marker")
    require(quick, "FEATURE_TELEPHONY_MESSAGING", "telephony capability detection")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=NO_TELEPHONY_MESSAGING", "no-SMS-hardware evidence marker")
    require(quick, "ONE_PRESS_WHATSAPP_PREFILLED=UNAVAILABLE", "WhatsApp-unavailable evidence marker")
    require(quick, "ONE_PRESS_FALLBACK=SMS_COMPOSER", "prepared-SMS fallback evidence marker")

    # Timeout/failure must not send a duplicate SMS automatically. The same target remains in control.
    require(quick, "SEND_CONFIRM_TIMEOUT_MS", "bounded SMS confirmation timeout")
    require(quick, "ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT", "uncertain-timeout evidence marker")
    require(quick, "כדי לא ליצור SMS כפול", "explicit no-duplicate-SMS timeout behavior")
    forbid(quick, "startSendTimeout();\n            manager.sendTextMessage", "second automatic SMS after timeout")
    require(quick, "שום יעד אחר לא נבחר אוטומטית", "failed-send exact-target disclosure")

    # Every emergency RED combined send uses the short canonical oneTap copy.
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

    # Only the launcher-safe Home is an exported product boundary. QuickHelp, SMS callback and management remain internal.
    require(manifest, 'android:name="app.lomehakim.pilot.QuickHelpActivity"', "QuickHelp manifest entry")
    quick_idx = manifest.index('android:name="app.lomehakim.pilot.QuickHelpActivity"')
    quick_window = manifest[quick_idx:quick_idx + 300]
    require(quick_window, 'android:exported="false"', "non-exported QuickHelp")
    require(manifest, 'android:name="app.lomehakim.pilot.SmsSentReceiver"', "SMS result receiver manifest entry")
    receiver_idx = manifest.index('android:name="app.lomehakim.pilot.SmsSentReceiver"')
    receiver_window = manifest[receiver_idx:receiver_idx + 180]
    require(receiver_window, 'android:exported="false"', "non-exported SMS result receiver")
    require(manifest, 'android:name="app.lomehakim.pilot.HomeActivity"', "Home manifest entry")
    main_idx = manifest.index('android:name="app.lomehakim.pilot.MainActivity"')
    main_window = manifest[main_idx:main_idx + 220]
    require(main_window, 'android:exported="false"', "internal-only MainActivity")
    forbid(main_window, '<intent-filter>', "legacy external management intent filter")

    print("ONE_PRESS PASS: exact target; calm-time SMS readiness; SMS+WhatsApp-prepared; process-resilient internal callback; recreation-idempotent; safe dual-SIM/transport failure; no duplicate SMS")


if __name__ == "__main__":
    main()
