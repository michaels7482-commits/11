#!/usr/bin/env python3
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_GRADLE = ROOT / "build.gradle"
APP_GRADLE = ROOT / "app/build.gradle"
SETTINGS = ROOT / "settings.gradle"


def fail(message: str) -> None:
    raise SystemExit("DEPENDENCY SURFACE FAIL: " + message)


def main() -> None:
    for path in (ROOT_GRADLE, APP_GRADLE, SETTINGS):
        if not path.is_file():
            fail(f"missing {path.relative_to(ROOT)}")

    root = ROOT_GRADLE.read_text(encoding="utf-8")
    app = APP_GRADLE.read_text(encoding="utf-8")
    settings = SETTINGS.read_text(encoding="utf-8")
    combined = "\n".join((root, app, settings))

    # Current product has no declared app libraries; the only external build plugin is
    # AGP, pinned to an exact version. If dependencies are introduced later, this gate
    # forces an explicit supply-chain review instead of silently accepting drift.
    expected_plugin = "id 'com.android.application' version '8.11.1' apply false"
    if expected_plugin not in root:
        fail("AGP exact-version pin changed or missing")

    if re.search(r"(?m)^\s*dependencies\s*\{", app):
        fail("app dependency block introduced; review and extend dependency-verification policy before accepting")

    dynamic_patterns = (
        r"version\s+['\"][^'\"]*\+[^'\"]*['\"]",
        r"['\"][^'\"]*:\+['\"]",
        r"latest\.release",
        r"latest\.integration",
        r"-SNAPSHOT",
    )
    for pattern in dynamic_patterns:
        if re.search(pattern, combined, re.IGNORECASE):
            fail(f"dynamic/unbounded dependency version pattern detected: {pattern}")

    # Repositories are centralized so a subproject cannot silently add a shadowing repo.
    if "RepositoriesMode.FAIL_ON_PROJECT_REPOS" not in settings:
        fail("FAIL_ON_PROJECT_REPOS is required")
    if "google()" not in settings or "mavenCentral()" not in settings:
        fail("expected centralized Google/Maven Central repositories missing")

    # Gemini/Gradle research correctly identifies verification-metadata as useful supply-
    # chain hardening, but Gradle warns bootstrap trusts whatever is currently resolved.
    # Do not require or auto-generate it until a trusted executor can generate + review it.
    metadata = ROOT / "gradle/verification-metadata.xml"
    state = "PRESENT_REVIEW_REQUIRED" if metadata.exists() else "NOT_YET_BOOTSTRAPPED"

    print(
        "DEPENDENCY SURFACE PASS: AGP=8.11.1 exact, no app dependency block/dynamic versions, "
        f"project repos locked; verification_metadata={state}"
    )


if __name__ == "__main__":
    main()
