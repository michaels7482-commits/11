#!/usr/bin/env python3
import json
import sys
from pathlib import Path

MANIFEST = Path("app/src/main/AndroidManifest.xml")
PRIVACY = Path("docs/PRIVACY_HE.md")
PUBLIC_PRIVACY = Path("web/privacy.html")
DATA_SAFETY = Path("docs/GOOGLE_PLAY_DATA_SAFETY_HE.md")
STORE = Path("org-config/store-listing-he.json")
RECENT_GUARD = Path("app/src/main/java/app/lomehakim/pilot/RecentDispatchGuard.java")


def fail(message: str) -> None:
    print(f"POLICY CONSISTENCY FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def read(path: Path) -> str:
    require(path.is_file(), f"missing {path}")
    return path.read_text(encoding="utf-8")


def main() -> None:
    manifest = read(MANIFEST)
    privacy = read(PRIVACY)
    public_privacy = read(PUBLIC_PRIVACY)
    data_safety = read(DATA_SAFETY)
    recent_guard = read(RECENT_GUARD)
    store = json.loads(read(STORE))
    listing = store.get("fullDescription", "")

    require('android.permission.SEND_SMS' in manifest, "SEND_SMS missing from product manifest")

    forbidden_permissions = {
        "android.permission.INTERNET": "Internet",
        "android.permission.READ_CONTACTS": "contacts read",
        "android.permission.READ_SMS": "SMS read",
        "android.permission.RECEIVE_SMS": "SMS receive",
        "android.permission.CALL_PHONE": "direct call",
        "android.permission.ACCESS_FINE_LOCATION": "fine location",
        "android.permission.ACCESS_COARSE_LOCATION": "coarse location",
        "android.permission.RECORD_AUDIO": "microphone",
    }
    for permission, label in forbidden_permissions.items():
        require(permission not in manifest, f"new sensitive permission requires policy review: {label}")

    require('android:allowBackup="false"' in manifest, "backup must remain disabled")
    require('android:usesCleartextTraffic="false"' in manifest, "cleartext traffic must remain disabled")
    require('android.hardware.telephony' in manifest and 'android:required="false"' in manifest,
            "telephony feature must remain optional")

    privacy_required = (
        "אין חשבון משתמש",
        "אין הרשאת אינטרנט",
        "Android Keystore",
        "AES/GCM",
        "SEND_SMS",
        "אינה מבטיחה שהודעה נקראה",
        "שלושה ערכים טכניים לא־אישיים",
        "שתי חותמות זמן מקומיות קצרות",
        "מונה האתחולים של Android",
        "45 שניות",
        "5 דקות",
        "הערכים אינם כוללים שם, מספר טלפון, מזהה איש קשר, תוכן הודעה או רמת רמזור",
        "אינם נשלחים לשרת או לצד שלישי",
    )
    for phrase in privacy_required:
        require(phrase in privacy, f"privacy statement missing: {phrase}")

    public_required = (
        "אין חשבון משתמש",
        "אין הרשאת Internet",
        "Android Keystore",
        "AES-GCM",
        "SEND_SMS",
        "אינה מבטיחה שהודעה נקראה",
        "אינה תחליף לשירותי חירום",
        "שלושה ערכים טכניים לא־אישיים",
        "שתי חותמות זמן מקומיות קצרות",
        "מונה האתחולים של Android",
        "45 שניות",
        "5 דקות",
        "הערכים אינם כוללים שם, מספר טלפון, מזהה איש קשר, תוכן הודעה או רמת רמזור",
        "אינם נשלחים לשום שרת או צד שלישי",
    )
    for phrase in public_required:
        require(phrase in public_privacy, f"public privacy page missing: {phrase}")

    lowered_public = public_privacy.lower()
    for tracker in (
        "google-analytics",
        "googletagmanager",
        "facebook.net",
        "mixpanel",
        "amplitude",
        "segment.com",
    ):
        require(tracker not in lowered_public, f"public privacy page must remain tracker-free: {tracker}")

    data_required = (
        "אין חשבון משתמש",
        "אין Android `INTERNET` permission",
        "אין analytics, ads או SDK מעקב",
        "SEND_SMS",
        "Android Keystore",
        "AES-GCM",
        "שלושה ערכים טכניים לא־אישיים",
        "שתי חותמות זמן מקומיות קצרות",
        "מונה האתחולים של Android",
        "45 שניות",
        "5 דקות",
        "אינם Collection",
        "אינם מועברים מחוץ למכשיר",
    )
    for phrase in data_required:
        require(phrase in data_safety, f"Data Safety draft missing: {phrase}")

    listing_required = (
        "אין חשבון משתמש",
        "אינה מבקשת הרשאת Internet",
        "אינה שירות חירום רפואי",
        "אינו מבטיח שההודעה נקראה",
    )
    for phrase in listing_required:
        require(phrase in listing, f"Store listing missing: {phrase}")

    require("אין הרשאת אינטרנט" in privacy and "אינה מבקשת הרשאת Internet" in listing,
            "Internet claims are inconsistent")
    require("READ_SMS" in privacy and "RECEIVE_SMS" in privacy,
            "privacy must explicitly deny SMS read/receive")

    # Public disclosures are bound to the actual persisted state: two long timing anchors
    # plus one Android boot counter, and no other value types or user data.
    require("static final long WINDOW_MS = 45_000L" in recent_guard,
            "duplicate-guard implementation no longer matches disclosed normal window")
    require("static final long REBOOT_GUARD_MS = 5 * 60_000L" in recent_guard,
            "duplicate-guard implementation no longer matches disclosed reboot window")
    require('KEY_LAST_STARTED_AT = "last_started_at_epoch_ms"' in recent_guard,
            "wall timing anchor missing")
    require('KEY_LAST_STARTED_ELAPSED = "last_started_at_elapsed_ms"' in recent_guard,
            "monotonic timing anchor missing")
    require('KEY_LAST_STARTED_BOOT_COUNT = "last_started_boot_count"' in recent_guard,
            "boot counter anchor missing")
    require("SystemClock.elapsedRealtime()" in recent_guard,
            "monotonic timing source missing")
    require("Settings.Global.BOOT_COUNT" in recent_guard,
            "Android boot-count source missing")
    require(recent_guard.count(".putLong(") == 2,
            "duplicate guard must persist exactly two long timing anchors")
    require(recent_guard.count(".putInt(") == 1,
            "duplicate guard must persist exactly one boot counter")
    require(".putLong(KEY_LAST_STARTED_AT, System.currentTimeMillis())" in recent_guard,
            "wall timing anchor persistence missing")
    require(".putLong(KEY_LAST_STARTED_ELAPSED, SystemClock.elapsedRealtime())" in recent_guard,
            "monotonic timing anchor persistence missing")
    require(".putInt(KEY_LAST_STARTED_BOOT_COUNT, bootCount)" in recent_guard,
            "boot counter persistence missing")
    for forbidden_storage in ("putString(", "putStringSet(", "putFloat(", "putBoolean("):
        require(forbidden_storage not in recent_guard,
                f"duplicate guard began storing non-timing data: {forbidden_storage}")

    print("POLICY CONSISTENCY PASS: manifest, privacy, Data Safety and Store listing agree; duplicate guard persists two timing anchors + one Android boot counter with disclosed windows")


if __name__ == "__main__":
    main()
