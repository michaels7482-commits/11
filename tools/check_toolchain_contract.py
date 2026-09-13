#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_GRADLE = ROOT / "build.gradle"
APP_GRADLE = ROOT / "app/build.gradle"
BUILD_SCRIPT = ROOT / "ci/android_candidate_build.sh"
BOOTSTRAP = ROOT / "ci/bootstrap_android_sdk.sh"


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"TOOLCHAIN FAIL: missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"TOOLCHAIN FAIL: forbidden {label}: {needle}")


def main() -> None:
    root_gradle = ROOT_GRADLE.read_text(encoding="utf-8")
    app_gradle = APP_GRADLE.read_text(encoding="utf-8")
    build = BUILD_SCRIPT.read_text(encoding="utf-8")
    bootstrap = BOOTSTRAP.read_text(encoding="utf-8")

    # Canonical compatibility set verified against Android/Gradle primary docs.
    require(root_gradle, "id 'com.android.application' version '8.11.1' apply false", "AGP 8.11.1")
    require(app_gradle, "compileSdk 36", "compileSdk 36")
    require(app_gradle, "targetSdk 36", "targetSdk 36")
    require(app_gradle, "buildToolsVersion '36.0.0'", "Build Tools 36.0.0")
    require(app_gradle, "sourceCompatibility JavaVersion.VERSION_17", "Java source 17")
    require(app_gradle, "targetCompatibility JavaVersion.VERSION_17", "Java target 17")

    require(build, 'GRADLE_VERSION="8.13"', "Gradle 8.13")
    require(build, 'GRADLE_SHA256="20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78"', "official Gradle 8.13 binary checksum")
    require(build, 'EXPECTED_TARGET_SDK="36"', "artifact target SDK check")
    require(build, 'EXPECTED_MIN_SDK="26"', "artifact min SDK check")

    require(bootstrap, 'CMDLINE_REV="15859902"', "current Android command-line tools revision")
    require(bootstrap, '"platforms;android-36"', "Android 36 platform bootstrap")
    require(bootstrap, '"build-tools;36.0.0"', "Build Tools 36 bootstrap")
    require(bootstrap, 'SOS_ANDROID_SDK_LICENSES_ACCEPTED', "explicit SDK license-acceptance gate")

    # The bootstrap is sourced by the parent build. It must not replace the
    # parent's EXIT evidence trap or leave pipefail disabled.
    forbid(bootstrap, "trap '", "bootstrap EXIT trap")
    require(bootstrap, "( set +o pipefail; yes |", "license pipeline isolated in subshell")

    print("TOOLCHAIN PASS: AGP 8.11.1 + Gradle 8.13 + JDK 17 + API 36 + Build Tools 36.0.0 locked")


if __name__ == "__main__":
    main()
