#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUICK = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
LAUNCHER = ROOT / "app/src/main/java/app/lomehakim/pilot/LauncherActivity.java"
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
    launcher = LAUNCHER.read_text(encoding="utf-8")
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

    # One user action must attempt SMS and an installed WhatsApp handoff together,
    # using one canonical endpoint selected before any channel launch. A generic browser
    # is user-mediated fallback only and must never be counted as an opened WhatsApp app.
    require(quick, "launchCombinedHelp(oneTap, config.oneTapMessage)", "combined one-press entry")
    require(quick, "String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(", "canonical target resolution")
    require(quick, "smsRequested = attemptDirectSms(contact, canonicalPhone, exactMessage)", "direct SMS with canonical target and exact message")
    require(quick, "openInstalledWhatsApp(canonicalPhone, exactMessage)", "installed WhatsApp with exact same canonical target/message")
    require(quick, "manager.sendTextMessage(canonicalPhone, null, message", "SMS dispatch uses canonical target and caller-provided message")
    require(quick, "directMessage = message", "message retained for failure/timeout fallback")
    require(quick, "openPreparedSms(canonicalPhone, exactMessage)", "composer fallback keeps exact canonical target/message")
    require(quick, "ONE_PRESS_CHANNELS=SMS_REQUESTED+WHATSAPP_PREFILLED", "dual-channel evidence marker")
    require(quick, "ONE_PRESS_WHATSAPP_PREFILLED=BROWSER_OR_HANDLER", "explicit browser/handler fallback evidence marker")
    forbid(quick, "sendTextMessage(contact.phone", "raw contact phone in direct SMS dispatch")

    installed_start = quick.index("private boolean openInstalledWhatsApp")
    manual_start = quick.index("private boolean openWhatsApp", installed_start)
    installed_whatsapp = quick[installed_start:manual_start]
    forbid(installed_whatsapp, "BROWSER_OR_HANDLER", "generic browser fallback inside automatic one-press WhatsApp path")

    # The SMS callback must survive Activity/process loss and remain impossible to spoof externally.
    # The background receiver must retain the guard on every result: a delayed callback from an
    # older dispatch must never clear the guard that may belong to a newer dispatch.
    require(quick, "new Intent(this, SmsSentReceiver.class)", "explicit process-resilient sent PendingIntent target")
    require(quick, ".setAction(SmsSentReceiver.ACTION_SMS_SENT)", "internal sent callback action")
    require(quick, ".putExtra(SmsSentReceiver.EXTRA_DISPATCH_ID, currentSentAction)", "opaque callback correlation token")
    require(quick, "intent.getIntExtra(SmsSentReceiver.EXTRA_RESULT_CODE, getResultCode())", "relayed platform result code")
    require(sms_receiver, "PROCESS_RESILIENT=1", "process-resilient callback evidence marker")
    require(sms_receiver, "context.sendBroadcast(relay)", "same-package live-Activity result relay")
    require(sms_receiver, "new Intent(dispatchId)", "opaque per-dispatch relay action")
    require(sms_receiver, "GUARD_RETAINED=1", "process-death callback guard retention marker")
    forbid(sms_receiver, "RecentDispatchGuard.clear", "background receiver clearing duplicate guard")
    forbid(sms_receiver, "SmsManager", "SMS sending from result receiver")
    forbid(sms_receiver, "sendTextMessage", "automatic retry from result receiver")
    forbid(sms_receiver, "contact.phone", "phone number in result receiver")
    forbid(sms_receiver, "directMessage", "message content in result receiver")

    # The SMS result callback is a single-use capability. A stale callback must not be reusable.
    require(quick, "PendingIntent.FLAG_ONE_SHOT | PendingIntent.FLAG_IMMUTABLE", "one-shot immutable SMS callback")
    forbid(quick, "PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE", "reusable SMS result callback")

    # Activity recreation must never re-dispatch SOS automatically.
    require(quick, 'STATE_DISPATCH_STARTED = "state_dispatch_started"', "saved duplicate-prevention state")
    require(quick, "savedInstanceState.getBoolean(STATE_DISPATCH_STARTED, false)", "restore duplicate-prevention state")
    require(quick, "outState.putBoolean(STATE_DISPATCH_STARTED, dispatchStarted)", "persist duplicate-prevention state")
    require(quick, "ONE_PRESS_DUPLICATE_PREVENTED=ACTIVITY_RECREATED", "recreation duplicate-prevention evidence")
    require(quick, "ONE_PRESS_DUPLICATE_PREVENTED=REENTRY", "same-instance duplicate-prevention evidence")
    require(quick, "dispatchStarted = true", "dispatch latch before channel launch")
    require(quick, "dispatchStarted = false;\n            showQuickHelp();", "retry only after every channel failed to launch")

    # Dual-SIM / missing permission / missing transport branches must fail safely and never guess.
    require(quick, "SubscriptionManager.getDefaultSmsSubscriptionId()", "default SMS subscription lookup")
    require(quick, "SubscriptionManager.INVALID_SUBSCRIPTION_ID", "no-default-SIM detection")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=NO_DEFAULT_SMS_SUBSCRIPTION", "no-default-SIM evidence marker")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED", "permission-denied evidence marker")
    require(quick, "FEATURE_TELEPHONY_MESSAGING", "telephony capability detection")
    require(quick, "ONE_PRESS_DIRECT_UNAVAILABLE=NO_TELEPHONY_MESSAGING", "no-SMS-hardware evidence marker")
    require(quick, "ONE_PRESS_WHATSAPP_PREFILLED=UNAVAILABLE", "WhatsApp-unavailable evidence marker")
    require(quick, "ONE_PRESS_FALLBACK=SMS_COMPOSER", "prepared-SMS fallback evidence marker")

    # Confirmed failure and uncertain timeout are different safety states.
    # A confirmed platform failure may re-arm only for a new deliberate user action.
    failure_start = quick.index("private void showDirectSendFailed")
    failure_end = quick.index("private void showSendUncertain", failure_start)
    confirmed_failure = quick[failure_start:failure_end]
    require(confirmed_failure, "dispatchStarted = false;", "confirmed-failure deliberate retry re-arm")
    require(confirmed_failure, "ONE_PRESS_RETRY_ARMED=CONFIRMED_FAILURE", "confirmed-failure retry evidence")
    require(confirmed_failure, "ניסיון נוסף יתבצע רק אם תבחר/י בו במפורש", "explicit confirmed-failure retry disclosure")

    # Timeout is uncertain: never expose direct SMS or composer from the same flow,
    # and never route back to a screen whose primary action can attempt direct SMS again.
    uncertain_start = quick.index("private void showSendUncertain")
    uncertain_end = quick.index("private boolean openPreparedSms", uncertain_start)
    uncertain = quick[uncertain_start:uncertain_end]
    require(uncertain, "כדי לא ליצור SMS כפול", "explicit no-duplicate-SMS timeout behavior")
    require(uncertain, '.setNegativeButton("סגור", (d, w) -> finish())', "uncertain-flow close action")
    forbid(uncertain, "showQuickHelp()", "direct-SMS route from uncertain timeout")
    forbid(uncertain, "openPreparedSms(", "SMS composer from uncertain timeout")
    forbid(uncertain, "dispatchStarted = false", "retry re-arm from uncertain timeout")

    # Timeout/failure must never send a duplicate SMS automatically. The same target remains in control.
    require(quick, "SEND_CONFIRM_TIMEOUT_MS", "bounded SMS confirmation timeout")
    require(quick, "ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT", "uncertain-timeout evidence marker")
    forbid(quick, "startSendTimeout();\n            manager.sendTextMessage", "second automatic SMS after timeout")
    require(quick, "שום יעד אחר לא נבחר אוטומטית", "failed-send exact-target disclosure")

    # UI truth: only claim WhatsApp is open when the installed-app branch actually succeeded.
    require(quick, "if (whatsappAlreadyOpen)", "conditional WhatsApp-success disclosure")
    require(quick, "WhatsApp פתוח ומוכן לאותו אדם", "truthful installed-WhatsApp success message")
    require(quick, 'Toast.makeText(QuickHelpActivity.this, "ה־SMS יצא ל־" + name + ".", Toast.LENGTH_LONG).show();', "SMS-only success message")

    # Every emergency RED combined send uses the short canonical oneTap copy.
    require(quick, "launchCombinedHelp(first, config.oneTapMessage)", "single-contact RED uses short SOS copy")
    require(quick, "launchCombinedHelp(c, config.oneTapMessage)", "chosen RED contact uses short SOS copy")
    forbid(quick, "launchCombinedHelp(first, config.redMessage)", "long RED copy in emergency transport")
    forbid(quick, "launchCombinedHelp(c, config.redMessage)", "long RED copy in chosen emergency transport")

    # Do not regress the red emergency surface back to channel-selection buttons.
    forbid(quick, 'new String[]{"SMS — הודעה מוכנה", "WhatsApp — הודעה מוכנה", "חיוג"}', "three-choice emergency menu")
    require(quick, '"הפעל עזרה — SMS + WhatsApp מוכן"', "single combined manual fallback action with truthful WhatsApp handoff")

    # RED from inside the non-exported Home and the widget may reach QuickHelp directly.
    # Static shortcuts are intentionally NOT one-press: an exported Activity cannot safely
    # accept an external RED action because another app could invoke it. The shortcut may
    # only open the inert launcher. Internal Home actions are permitted because Home is private.
    require(home, "new Intent(this, QuickHelpActivity.class)", "red Home route")
    require(widget, "new Intent(context, QuickHelpActivity.class)", "widget direct one-press route")
    require(launcher, "new Intent(this, HomeActivity.class)", "inert launcher opens internal Home")
    forbid(launcher, "QuickHelpActivity", "SOS dispatch from exported launcher")
    forbid(launcher, "ACTION_RED", "distress action handling in exported launcher")
    require(shortcuts, 'android:targetClass="app.lomehakim.pilot.LauncherActivity"', "static shortcut safe launcher route")
    require(shortcuts, 'android:action="android.intent.action.VIEW"', "non-distress shortcut action")
    forbid(shortcuts, "app.lomehakim.pilot.RED", "external RED shortcut action")

    # One-press target setup must be available inside the app, not only through widget setup.
    require(home, "new Intent(this, OneTapSetupActivity.class)", "in-app calm one-press setup")
    require(home, '"⚡ הגדרת SOS בלחיצה אחת"', "visible calm setup menu entry")

    # The distress Home stays focused: one secondary action after the traffic light.
    require(home, 'Button more = secondaryButton("🤝 עוד עזרה והגדרות")', "single secondary Home action")
    forbid(home, 'Button peers =', "extra peer-support Home button")
    forbid(home, 'Button manage =', "extra management Home button")
    forbid(home, 'Button about =', "extra access-info Home button")

    # Only a tiny inert launcher is exported for normal app/shortcut entry. Home, QuickHelp,
    # SMS callback and management stay internal so no third party can trigger distress actions.
    require(manifest, 'android:name="app.lomehakim.pilot.LauncherActivity"', "Launcher manifest entry")
    launcher_idx = manifest.index('android:name="app.lomehakim.pilot.LauncherActivity"')
    launcher_window = manifest[launcher_idx:launcher_idx + 520]
    require(launcher_window, 'android:exported="true"', "exported inert launcher")
    require(launcher_window, 'android.intent.action.MAIN', "launcher MAIN action")
    require(launcher_window, 'android.intent.category.LAUNCHER', "launcher category")

    require(manifest, 'android:name="app.lomehakim.pilot.HomeActivity"', "Home manifest entry")
    home_idx = manifest.index('android:name="app.lomehakim.pilot.HomeActivity"')
    home_window = manifest[home_idx:home_idx + 220]
    require(home_window, 'android:exported="false"', "internal-only HomeActivity")
    forbid(home_window, '<intent-filter>', "external Home intent filter")

    require(manifest, 'android:name="app.lomehakim.pilot.QuickHelpActivity"', "QuickHelp manifest entry")
    quick_idx = manifest.index('android:name="app.lomehakim.pilot.QuickHelpActivity"')
    quick_window = manifest[quick_idx:quick_idx + 300]
    require(quick_window, 'android:exported="false"', "non-exported QuickHelp")
    require(manifest, 'android:name="app.lomehakim.pilot.SmsSentReceiver"', "SMS result receiver manifest entry")
    receiver_idx = manifest.index('android:name="app.lomehakim.pilot.SmsSentReceiver"')
    receiver_window = manifest[receiver_idx:receiver_idx + 180]
    require(receiver_window, 'android:exported="false"', "non-exported SMS result receiver")
    main_idx = manifest.index('android:name="app.lomehakim.pilot.MainActivity"')
    main_window = manifest[main_idx:main_idx + 220]
    require(main_window, 'android:exported="false"', "internal-only MainActivity")
    forbid(main_window, '<intent-filter>', "legacy external management intent filter")

    print("ONE_PRESS PASS: exact private target is canonicalized once across emergency channels; automatic handoff counts only installed WhatsApp; browser fallback is user-mediated; background callbacks retain duplicate guard; confirmed failure permits deliberate retry only in the live matching Activity; uncertain timeout cannot resend direct SMS; no automatic duplicate SMS")


if __name__ == "__main__":
    main()
