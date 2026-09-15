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

    # Public/internal disclosures must describe the current duplicate guard exactly:
    # one monotonic elapsed-realtime anchor + one Android boot counter, with the same
    # bounded 45-second protection window on a verified reboot. No current wall-clock
    # timestamp is persisted.
    privacy_required = (
        "אין חשבון משתמש",
        "אין הרשאת אינטרנט",
        "Android Keystore",
        "AES/GCM",
        "SEND_SMS",
        "אינה מבטיחה שהודעה נקראה",
        "שני ערכים טכניים לא־אישיים בלבד",
        "זמן מונוטוני פנימי של Android",
        "מונה האתחולים של Android",
        "45 שניות",
        "אותו חלון שמרני של עד 45 שניות",
        "הערכים אינם כוללים שם, מספר טלפון, מזהה איש קשר, תוכן הודעה או רמת רמזור",
        "אינם נשלחים לשרת או לצד שלישי",
        "המנגנון החדש אינו שומר את שעת היום",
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
        "שני ערכים טכניים לא־אישיים בלבד",
        "זמן מונוטוני פנימי של Android",
        "מונה האתחולים של Android",
        "45 שניות",
        "אותו חלון שמרני של עד 45 שניות",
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
        "שני ערכים טכניים לא־אישיים בלבד",
        "זמן מונוטוני פנימי של Android",
        "מונה האתחולים של Android",
        "45 שניות",
        "אותו חלון שמרני של עד 45 שניות",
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

    # Bind disclosures to the actual persisted state. Current guard writes exactly
    # one monotonic long + one boot-count int. The legacy wall timestamp exists only
    # as a migration key and must never be written by record().
    require("static final long WINDOW_MS = 45_000L" in recent_guard,
            "duplicate-guard implementation no longer matches disclosed normal window")
    require("static final long REBOOT_GUARD_MS = WINDOW_MS" in recent_guard,
            "duplicate-guard reboot grace must match the normal disclosed window")
    require('LEGACY_KEY_LAST_STARTED_AT = "last_started_at_epoch_ms"' in recent_guard,
            "legacy wall timing key missing")
    require('KEY_LAST_STARTED_ELAPSED = "last_started_at_elapsed_ms"' in recent_guard,
            "monotonic timing anchor missing")
    require('KEY_LAST_STARTED_BOOT_COUNT = "last_started_boot_count"' in recent_guard,
            "boot counter anchor missing")
    require("SystemClock.elapsedRealtime()" in recent_guard,
            "monotonic timing source missing")
    require("Settings.Global.BOOT_COUNT" in recent_guard,
            "Android boot-count source missing")
    require(recent_guard.count(".putLong(") == 1,
            "duplicate guard must persist exactly one long monotonic timing anchor")
    require(recent_guard.count(".putInt(") == 1,
            "duplicate guard must persist exactly one boot counter")
    require(".putLong(KEY_LAST_STARTED_ELAPSED, SystemClock.elapsedRealtime())" in recent_guard,
            "monotonic timing anchor persistence missing")
    require(".putInt(KEY_LAST_STARTED_BOOT_COUNT, bootCount)" in recent_guard,
            "boot counter persistence missing")
    require(".remove(LEGACY_KEY_LAST_STARTED_AT)" in recent_guard,
            "legacy wall timestamp must be removed during current record/clear")
    require(".putLong(LEGACY_KEY_LAST_STARTED_AT" not in recent_guard,
            "current duplicate guard must never write wall-clock state")
    require("System.currentTimeMillis() - legacyThen" in recent_guard,
            "legacy wall-clock value may only be read for bounded migration")
    for forbidden_storage in ("putString(", "putStringSet(", "putFloat(", "putBoolean("):
        require(forbidden_storage not in recent_guard,
                f"duplicate guard began storing non-timing data: {forbidden_storage}")

    print("POLICY CONSISTENCY PASS: manifest/privacy/Data Safety/store listing match the current SEND_SMS contract and the duplicate guard persists only one monotonic timing anchor + one Android boot counter with a bounded 45-second window")


if __name__ == "__main__":
    main()
