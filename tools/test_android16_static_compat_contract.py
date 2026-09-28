#!/usr/bin/env python3
from pathlib import Path

manifest=Path("app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
safe=Path("app/src/main/java/app/lomehakim/pilot/SafeAreaApplication.java").read_text(encoding="utf-8")
build=Path("app/build.gradle").read_text(encoding="utf-8")
sources="\n".join(
    p.read_text(encoding="utf-8")
    for p in Path("app/src/main/java/app/lomehakim/pilot").glob("*.java")
)

assert "compileSdk 36" in build
assert "targetSdk 36" in build
assert 'android:name="app.lomehakim.pilot.SafeAreaApplication"' in manifest
assert "WindowInsets.Type.systemBars()" in safe
assert "WindowInsets.Type.displayCutout()" in safe
assert "setOnApplyWindowInsetsListener" in safe
assert "requestApplyInsets()" in safe
assert "Build.VERSION.SDK_INT < 35" in safe
assert "HomeActivity" in safe and "MainActivity" in safe
assert "windowOptOutEdgeToEdgeEnforcement" not in manifest
assert "onBackPressed(" not in sources
assert "KEYCODE_BACK" not in sources
print("SOS_ANDROID16_STATIC_COMPAT_CONTRACT_PASS")
