#!/usr/bin/env python3
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


manifest = read("app/src/main/AndroidManifest.xml")
launcher = read("app/src/main/java/app/lomehakim/pilot/LauncherActivity.java")
main = read("app/src/main/java/app/lomehakim/pilot/MainActivity.java")
home = read("app/src/main/java/app/lomehakim/pilot/HomeActivity.java")
config = read("app/src/main/java/app/lomehakim/pilot/AppConfig.java")
secure = read("app/src/main/java/app/lomehakim/pilot/SecureStore.java")
quick = read("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java")
one_tap = read("app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java")
widget_setup = read("app/src/main/java/app/lomehakim/pilot/WidgetSetupActivity.java")
widget_provider = read("app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java")
widget_info = read("app/src/main/res/xml/quick_help_widget_info.xml")
shortcuts = read("app/src/main/res/xml/shortcuts.xml")
org_raw = read("org-config/content-he.json")
org = json.loads(org_raw)
theme_raw = read("org-config/theme-he.json")
theme = json.loads(theme_raw)
web_index = read("web/index.html")
web_js = read("web/app.js")
web_css = read("web/styles.css")
web_manifest_raw = read("web/manifest.webmanifest")
web_manifest = json.loads(web_manifest_raw)
web_guard = read("web/security-guard.js")
web_sw = read("web/sw.js")

results = []


def check(name, ok):
    results.append((name, bool(ok)))


def has(text, needle):
    return needle in text


def absent(text, needle):
    return needle not in text


quick_manifest = ""
if 'android:name="app.lomehakim.pilot.QuickHelpActivity"' in manifest:
    quick_manifest = manifest.split('android:name="app.lomehakim.pilot.QuickHelpActivity"', 1)[1].split('/>', 1)[0]

launcher_manifest = ""
if 'android:name="app.lomehakim.pilot.LauncherActivity"' in manifest:
    launcher_manifest = manifest.split('android:name="app.lomehakim.pilot.LauncherActivity"', 1)[1].split('</activity>', 1)[0]

home_manifest = ""
if 'android:name="app.lomehakim.pilot.HomeActivity"' in manifest:
    home_manifest = manifest.split('android:name="app.lomehakim.pilot.HomeActivity"', 1)[1].split('/>', 1)[0]

widget_setup_manifest = ""
if 'android:name="app.lomehakim.pilot.WidgetSetupActivity"' in manifest:
    widget_setup_manifest = manifest.split('android:name="app.lomehakim.pilot.WidgetSetupActivity"', 1)[1].split('</activity>', 1)[0]

one_tap_manifest = ""
if 'android:name="app.lomehakim.pilot.OneTapSetupActivity"' in manifest:
    one_tap_manifest = manifest.split('android:name="app.lomehakim.pilot.OneTapSetupActivity"', 1)[1].split('/>', 1)[0]

# Android privacy / manifest
check("01 backup disabled", has(manifest, 'android:allowBackup="false"'))
check("02 cleartext disabled", has(manifest, 'android:usesCleartextTraffic="false"'))
check("03 data extraction rules present", has(manifest, 'android:dataExtractionRules="@xml/backup_rules"'))
check("04 legacy backup rules present", has(manifest, 'android:fullBackupContent="@xml/backup_rules_legacy"'))
check("05 no INTERNET permission", absent(manifest, "android.permission.INTERNET"))
check("06 no broad contacts permission", absent(manifest, "android.permission.READ_CONTACTS"))
check("07 SOS has send-only SMS permission", has(manifest, "android.permission.SEND_SMS") and absent(manifest, "android.permission.READ_SMS") and absent(manifest, "android.permission.RECEIVE_SMS"))
check("08 no direct-call permission", absent(manifest, "android.permission.CALL_PHONE"))
check("09 no precise location permission", absent(manifest, "android.permission.ACCESS_FINE_LOCATION"))
check("10 no coarse location permission", absent(manifest, "android.permission.ACCESS_COARSE_LOCATION"))
check("11 no microphone permission", absent(manifest, "android.permission.RECORD_AUDIO"))
check("12 inert launcher exported while distress Home stays internal", 'android:name="app.lomehakim.pilot.LauncherActivity"' in manifest and 'android:exported="true"' in launcher_manifest and 'android.intent.action.MAIN' in launcher_manifest and 'android.intent.category.LAUNCHER' in launcher_manifest and 'android:name="app.lomehakim.pilot.HomeActivity"' in manifest and 'android:exported="false"' in home_manifest and "new Intent(this, HomeActivity.class)" in launcher and "QuickHelpActivity" not in launcher and "ACTION_RED" not in launcher)
check("13 quick-help activity private", 'android:name="app.lomehakim.pilot.QuickHelpActivity"' in manifest and 'android:exported="false"' in quick_manifest)
check("14 widget receiver private", 'android:name="app.lomehakim.pilot.QuickHelpWidgetProvider"' in manifest and 'android:exported="false"' in manifest)
check("15 static shortcut opens inert launcher without external RED action", 'android.app.shortcuts' in launcher_manifest and 'android:targetClass="app.lomehakim.pilot.LauncherActivity"' in shortcuts and 'android:action="android.intent.action.VIEW"' in shortcuts and 'app.lomehakim.pilot.RED' not in shortcuts)

# Secure local storage
check("16 AndroidKeyStore used", "AndroidKeyStore" in secure)
check("17 AES GCM used", "AES/GCM/NoPadding" in secure)
check("18 AES key size 256", ".setKeySize(256)" in secure)
check("19 Keystore generates randomized GCM IV", "cipher.init(Cipher.ENCRYPT_MODE, key);" in secure and "byte[] iv = cipher.getIV();" in secure and "new SecureRandom().nextBytes(iv)" not in secure)
check("20 generated GCM IV is required before persistence", "if (iv == null || iv.length < 12)" in secure and "new GCMParameterSpec(128, iv)" in secure and 'VALUE_VERSION = "3"' in secure and "getOrCreateKey(KEY_ALIAS, true)" in secure)
check("21 encrypted payload key", 'VALUE_KEY = "encrypted_contacts"' in secure)
check("22 commit result checked", "boolean ok = preferences.edit().putString" in secure)
check("23 failed secure save throws", 'throw new IllegalStateException("Secure preferences commit failed")' in secure)
check("24 no plaintext SharedPreferences fallback", 'putString(VALUE_KEY, plaintext)' not in secure)
check("25 clear removes encrypted value", "preferences.edit().remove(VALUE_KEY)" in secure)

# User control / trusted contacts
check("26 no artificial private contact cap", "MAX_CONTACTS" not in main and "contacts.size() < 8" not in config and "ScrollView peopleScroll" in main)
check("27 scoped system contact picker used", "Intent.ACTION_PICK" in main and "ContactsContract.CommonDataKinds.Phone.CONTENT_URI" in main)
check("28 temporary URI read grant only", "Intent.FLAG_GRANT_READ_URI_PERMISSION" in main)
check("29 manual number entry available", "הוסף מספר ידנית" in main)
check("30 duplicate phone protection", "isDuplicate" in main)
check("31 user can remove one contact", "removeContact(c.id)" in main)
check("32 user can clear private circle", "clearPersonalContacts" in main)
check("33 user can choose primary contact", "makePrimary(c.id)" in main)
check("34 per-contact green control", "c.green" in main and "🟢 משהו מתחיל לעלות" in main)
check("35 per-contact yellow control", "c.yellow" in main and "🟡 קשה לי עכשיו" in main)
check("36 per-contact red control", "c.red" in main and "🔴 צריך עזרה עכשיו" in main)
check("37 at least one level required", "בחר לפחות צבע אחד" in main)
check("38 phone masked in chooser", "maskPhone(c.phone)" in main)
check("39 traffic light explicitly private-only", "אף גוף רשמי לא מקבל את הלחיצה" in main)
check("40 official support is separate hub", "עזרה מעבר למעגל שלי" in main)

# Verified directory structure and emergency separation
check("41 NATAL preset present", '"natal"' in config and '"*3362"' in config)
check("42 Nefesh Achat preset present", '"one_soul"' in config and '"*8944"' in config)
check("43 ERAN preset present", '"eran"' in config and '"1201"' in config)
pending_ids = {str(s.get("id", "")) for s in org.get("pendingOfficialServices", [])}
check("44 unverified support line quarantined", 'halumbulance' in pending_ids and '"halumbulance"' not in config and '"02-6466466"' not in config)
check("45 MDA emergency number separate", 'openDialer("101")' in main)
check("46 police emergency number separate", 'openDialer("100")' in main)
check("47 official services can be shown/hidden", "showOfficialManager" in main and "s.enabled = isChecked" in main)
check("48 release requires verified directory policy", org.get("releaseNotes", {}).get("officialNumbersReverificationRequired") is True and org.get("releaseNotes", {}).get("pendingServicesMustNotReachRuntime") is True)

# Fast, explicit communication flow
check("49 green prepared message exists", "greenMessage" in config and "אני רוצה קשר" in config)
check("50 yellow prepared message exists", "yellowMessage" in config and "בהקדם" in config)
check("51 red prepared message exists", "redMessage" in config and "עזרה עכשיו" in config)
check("52 message preview shown before manual external action", "ההודעה מוכנה" in main and "preview" in main)
check("53 WhatsApp prefill supported", "https://wa.me/" in (main + quick) and "Uri.encode(message)" in (main + quick))
check("54 manual SMS uses SENDTO handoff", "Intent.ACTION_SENDTO" in main and "smsto:" in main)
check("55 calls use dialer handoff", "Intent.ACTION_DIAL" in main)
check("56 manual traffic-light flow states nothing is sent until choice", "שום דבר לא נשלח" in main)
check(
    "57 one-press SOS sends only to exact private RED target and fails safe",
    "contactById(config.oneTapContactId)" in quick
    and "selected != null && selected.red ? selected : null" in config
    and "for (SupportContact c : contacts) if (c.red) return c;" not in config
    and "Manifest.permission.SEND_SMS" in quick
    and "SmsManager" in quick
    and "sendTextMessage" in quick
    and "SubscriptionManager.getDefaultSmsSubscriptionId" in quick
    and "config.oneTapMessage" in quick
    and "Intent.ACTION_SENDTO" in quick
    and "smsto:" in quick
    and "SEND_CONFIRM_TIMEOUT_MS" in quick
    and "serviceById" not in quick
)
check(
    "58 one-press SOS setup is explicit, permission-scoped and widget-bound",
    "config.setOneTapContact" in one_tap
    and "requestPermissions" in one_tap
    and "Manifest.permission.SEND_SMS" in one_tap
    and "QuickHelpWidgetProvider.updateWidget" in one_tap
    and "updateAppWidget" in widget_provider
    and 'android:launchMode="singleTask"' in quick_manifest
    and 'android:configure="app.lomehakim.pilot.WidgetSetupActivity"' in widget_info
    and 'android:exported="true"' in widget_setup_manifest
    and 'android.appwidget.action.APPWIDGET_CONFIGURE' in widget_setup_manifest
    and 'android:exported="false"' in one_tap_manifest
    and "AppWidgetManager.ACTION_APPWIDGET_CONFIGURE" in widget_setup
    and "isOwnWidget(appWidgetId)" in widget_setup
    and "new ComponentName(this, QuickHelpWidgetProvider.class)" in widget_setup
    and "new Intent(this, OneTapSetupActivity.class)" in widget_setup
    and "הפעל SOS בלחיצה אחת" in one_tap
)

# Focused Android Home: accessibility, physical traffic-light design and low cognitive load
traffic = theme.get("trafficLight", {})
beacon = theme.get("sosBeacon", {})
accessibility = theme.get("accessibility", {})
lamp_dp = int(traffic.get("lampDiameterDp", 0))
button_dp = int(traffic.get("buttonMinHeightDp", 0))
check("59 RTL enabled in manifest", 'android:supportsRtl="true"' in manifest)
check("60 focused Home layout is RTL", "View.LAYOUT_DIRECTION_RTL" in home)
check("61 focused Home title exposed as heading", "setAccessibilityHeading(true)" in home)
check("62 focused Home traffic controls have content descriptions", 'row.setContentDescription(title + ". " + detail)' in home)
check("63 physical round lamps are large", lamp_dp >= 80 and f"new LinearLayout.LayoutParams(dp({lamp_dp}), dp({lamp_dp}))" in home and "light.setBackground(oval(level.color))" in home)
check("64 primary traffic rows are very large", button_dp >= 96 and f"row.setMinimumHeight(dp({button_dp}))" in home)
check("65 only one secondary Home action remains large", 'Button more = secondaryButton("🤝 עוד עזרה והגדרות")' in home and "b.setMinHeight(dp(56))" in home)
check("66 yellow lamp mark uses non-color contrast cue", 'level == MainActivity.Level.YELLOW ? Color.rgb(29, 37, 42) : Color.WHITE' in home and 'level == MainActivity.Level.YELLOW ? "!"' in home)
check("67 green has explicit text label", "משהו מתחיל לעלות" in home)
check("68 yellow has explicit text label", "קשה לי עכשיו" in home)
check("69 red has explicit text label and direct QuickHelp route", "צריך עזרה עכשיו" in home and "startActivity(new Intent(this, QuickHelpActivity.class))" in home)
check(
    "70 dark appearance and static non-flashing beacon are supported",
    "UI_MODE_NIGHT_YES" in home
    and "buildStaticBeacon" in home
    and beacon.get("style") == "static-red-blue"
    and beacon.get("flashing") is False
    and beacon.get("animated") is False
    and accessibility.get("supportsDarkMode") is True
    and "ללא הבהוב" in str(beacon.get("accessibilityLabel", ""))
    and "ללא אנימציה" in str(beacon.get("accessibilityLabel", ""))
)

# Web/PWA companion quality and privacy (Android is the active native release target)
check("71 web document is Hebrew RTL", 'lang="he" dir="rtl"' in web_index)
check("72 web level buttons have large targets", "min-height:92px" in web_css)
check("73 web action controls exceed 48px", "min-height:54px" in web_css)
check("74 reduced-motion preference respected", "prefers-reduced-motion" in web_css)
check("75 dark-mode preference respected", "prefers-color-scheme:dark" in web_css)
check("76 web bundle has no common analytics trackers", all(x not in (web_index + web_js + web_guard).lower() for x in ["google-analytics", "googletagmanager", "facebook.net", "mixpanel", "amplitude"]))
check("77 PWA is standalone, encrypted-only, and private-light routed", web_manifest.get("display") == "standalone" and "CACHE" in web_sw and "SECURE_STORAGE_UNAVAILABLE" in web_js and "plain:obj" not in web_js and "שום גוף רשמי לא מקבל את הלחיצה" in web_js and "פיילוט" not in web_index)

if len(results) != 77:
    print(f"INTERNAL ERROR: expected 77 checks, got {len(results)}")
    sys.exit(2)

failed = [name for name, ok in results if not ok]
for name, ok in results:
    print(("PASS " if ok else "FAIL ") + name)

print(f"\n77-GATE RESULT: {77-len(failed)}/77 passed")
if failed:
    print("Failed checks:")
    for name in failed:
        print(" - " + name)
    sys.exit(1)
