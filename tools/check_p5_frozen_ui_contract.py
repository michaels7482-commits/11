#!/usr/bin/env python3
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FROZEN = "af6f71cc14e8721022f0e1aa442d11b9b4d52223"
HARNESS = ROOT / "ci/p5_emulator_from_p4.sh"

FILES = {
    "build": "app/build.gradle",
    "manifest": "app/src/main/AndroidManifest.xml",
    "launcher": "app/src/main/java/app/lomehakim/pilot/LauncherActivity.java",
    "home": "app/src/main/java/app/lomehakim/pilot/HomeActivity.java",
    "main": "app/src/main/java/app/lomehakim/pilot/MainActivity.java",
    "quick": "app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java",
    "config": "app/src/main/java/app/lomehakim/pilot/AppConfig.java",
    "phone": "app/src/main/java/app/lomehakim/pilot/PhoneTargetCanonicalizer.java",
}

def fail(msg: str) -> None:
    raise SystemExit("P5 FROZEN UI CONTRACT FAIL: " + msg)

def git_show(path: str) -> str:
    p = subprocess.run(
        ["git", "show", f"{FROZEN}:{path}"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if p.returncode != 0:
        fail(f"cannot read frozen source {path}: {p.stderr.strip()}")
    return p.stdout

def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"{label}: missing exact frozen text: {needle}")

def extract_harness_value(text: str, name: str) -> str:
    m = re.search(rf'^{re.escape(name)}="([^"]*)"$', text, flags=re.MULTILINE)
    if not m:
        fail(f"harness constant {name} missing")
    return m.group(1)

def launcher_activity_block(manifest: str) -> str:
    # Bind launcher assertions to the LauncherActivity element itself. A loose search for
    # android:exported="true" could otherwise be satisfied by WidgetSetupActivity while
    # the actual launcher silently becomes non-exported or loses its MAIN/LAUNCHER intent.
    m = re.search(
        r'<activity\b(?=[^>]*android:name="app\.lomehakim\.pilot\.LauncherActivity")[^>]*>.*?</activity>',
        manifest,
        flags=re.DOTALL,
    )
    if not m:
        fail("launcher manifest: LauncherActivity block missing")
    return m.group(0)

def main() -> None:
    harness = HARNESS.read_text(encoding="utf-8")
    frozen = {name: git_show(path) for name, path in FILES.items()}

    require(frozen["build"], "applicationId 'app.lomehakim.sos'", "application id")
    launcher_manifest = launcher_activity_block(frozen["manifest"])
    require(launcher_manifest, 'android:exported="true"', "launcher exported boundary")
    require(launcher_manifest, '<action android:name="android.intent.action.MAIN" />', "launcher MAIN intent")
    require(launcher_manifest, '<category android:name="android.intent.category.LAUNCHER" />', "launcher category")
    require(frozen["launcher"], "startActivity(new Intent(this, HomeActivity.class));", "launcher routing")

    required_ui = {
        "home": [
            "לא מחכים לקצה",
            "עוד עזרה והגדרות",
            "הגדרת SOS בלחיצה אחת",
            "האנשים שלי, הודעות, קווי סיוע ופרטיות",
            "משהו מתחיל לעלות",
            "קשה לי עכשיו",
            "צריך עזרה עכשיו",
        ],
        "main": [
            "מכינים את הרמזור בזמן רגוע",
            "הזנה ידנית",
            "הוספת אדם",
            "באילו כפתורי רמזור האדם הזה יופיע?",
            "אדם אחד מוגדר כאן",
        ],
        "quick": [
            "שלח עזרה ל־",
            "צריך עזרה עכשיו",
        ],
    }
    for area, values in required_ui.items():
        for value in values:
            require(frozen[area], value, f"frozen {area} UI")
            require(harness, value, f"harness {area} UI")

    expected_message = extract_harness_value(harness, "EXPECTED_SMS_MESSAGE")
    require(frozen["config"], f'String oneTapMessage = "{expected_message}";', "one-tap SMS message")

    expected_target = extract_harness_value(harness, "EXPECTED_SMS_TARGET")
    if expected_target != "+972501234567":
        fail(f"unexpected harness synthetic target: {expected_target}")
    require(frozen["phone"], 'if (digits.startsWith("0") && digits.length() >= 9 && digits.length() <= 10)', "Israel-local target rule")
    require(frozen["phone"], 'return "+972" + digits.substring(1);', "Israel-local canonicalization")

    require(harness, 'PACKAGE="app.lomehakim.sos"', "harness package binding")
    require(harness, 'LAUNCHER_ACTIVITY="app.lomehakim.pilot.LauncherActivity"', "harness launcher binding")
    require(harness, 'grep -Eiq \'smsto:(%2[Bb]|\\+)972501234567\'', "exact fallback target assertion")
    require(harness, 'wait-text "$EXPECTED_SMS_MESSAGE"', "exact fallback message assertion")

    print(
        "P5 FROZEN UI CONTRACT PASS: harness package/launcher/UI/fallback target/message "
        f"match frozen source {FROZEN}"
    )

if __name__ == "__main__":
    main()
