#!/usr/bin/env python3
from pathlib import Path
import sys


def fail(msg: str) -> None:
    print(f"ANDROID 16 UI READINESS FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def read(path: str) -> str:
    p = Path(path)
    require(p.is_file(), f"missing {path}")
    return p.read_text(encoding="utf-8")


def main() -> None:
    gradle = read("app/build.gradle")
    manifest = read("app/src/main/AndroidManifest.xml")
    safe_area = read("app/src/main/java/app/lomehakim/pilot/SafeAreaApplication.java")
    home_activity = read("app/src/main/java/app/lomehakim/pilot/HomeActivity.java")
    main_activity = read("app/src/main/java/app/lomehakim/pilot/MainActivity.java")
    quick_help = read("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java")
    setup = read("app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java")
    light_style = read("app/src/main/res/values/styles.xml")
    dark_style = read("app/src/main/res/values-night/styles.xml")

    require("targetSdk 36" in gradle, "targetSdk must remain 36")
    require('android:name="app.lomehakim.pilot.SafeAreaApplication"' in manifest,
            "SafeAreaApplication must remain the application class")

    # Android 15+ enforces edge-to-edge for target 35+, and Android 16 removes
    # the target-36 opt-out. Both user-facing content screens must be protected.
    require("Build.VERSION.SDK_INT < 35" in safe_area,
            "safe-area handling must be scoped to enforced edge-to-edge API 35+")
    require("activity instanceof HomeActivity" in safe_area,
            "focused Home must receive safe-area handling")
    require("activity instanceof MainActivity" in safe_area,
            "management screen must receive safe-area handling")
    require("android.R.id.content" in safe_area,
            "insets must attach to the persistent Activity content container")
    require("setOnApplyWindowInsetsListener" in safe_area,
            "missing WindowInsets listener")
    require("WindowInsets.Type.systemBars()" in safe_area,
            "system bar insets are not handled")
    require("WindowInsets.Type.displayCutout()" in safe_area,
            "display cutout insets are not handled")
    require("requestApplyInsets()" in safe_area,
            "insets are not explicitly requested after listener registration")
    require("getChildAt(" not in safe_area,
            "do not bind safe-area handling to a replaceable screen child")

    # Android 16 disables the old edge-to-edge opt-out. It must not creep into
    # manifests/styles as a release workaround.
    for path in [
        "app/src/main/AndroidManifest.xml",
        "app/src/main/res/values/styles.xml",
        "app/src/main/res/values-night/styles.xml",
    ]:
        require("windowOptOutEdgeToEdgeEnforcement" not in read(path),
                f"deprecated edge-to-edge opt-out present in {path}")

    # Predictive back is on by default for target 36. The current app does not
    # intercept legacy back events. Fail if a future change silently introduces one.
    combined = "\n".join([home_activity, main_activity, quick_help, setup])
    require("onBackPressed(" not in combined,
            "legacy onBackPressed interception added; predictive-back review required")
    require("KEYCODE_BACK" not in combined,
            "legacy KEYCODE_BACK interception added; predictive-back review required")

    require('name="android:windowLightStatusBar">true' in light_style,
            "light theme must keep status-bar icons readable")
    require('name="android:windowLightStatusBar">false' in dark_style,
            "dark theme must keep status-bar icons readable")

    print("ANDROID 16 UI READINESS PASS: focused Home + management screen protected by persistent API35+ insets")


if __name__ == "__main__":
    main()
