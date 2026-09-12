#!/usr/bin/env python3
import json
import sys
from pathlib import Path

MANIFEST = Path("app/src/main/AndroidManifest.xml")
PRIVACY = Path("docs/PRIVACY_HE.md")
PUBLIC_PRIVACY = Path("web/privacy.html")
DATA_SAFETY = Path("docs/GOOGLE_PLAY_DATA_SAFETY_HE.md")
STORE = Path("org-config/store-listing-he.json")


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
    require('android.hardware.telephony' in manifest and 'android:required="false"' in manifest, "telephony feature must remain optional")

    privacy_required = (
        "אין חשבון משתמש",
        "אין הרשאת אינטרנט",
        "Android Keystore",
        "AES/GCM",
        "SEND_SMS",
        "אינה מבטיחה שהודעה נקראה",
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

    require("אין הרשאת אינטרנט" in privacy and "אינה מבקשת הרשאת Internet" in listing, "Internet claims are inconsistent")
    require("READ_SMS" in privacy and "RECEIVE_SMS" in privacy, "privacy must explicitly deny SMS read/receive")

    print("POLICY CONSISTENCY PASS: manifest, internal/public privacy, Data Safety and Store listing agree")


if __name__ == "__main__":
    main()
