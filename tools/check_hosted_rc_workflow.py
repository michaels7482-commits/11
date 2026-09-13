#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/build-apk.yml"

CHECKOUT_SHA = "d23441a48e516b6c34aea4fa41551a30e30af803"
SETUP_JAVA_SHA = "b6effb05e454b25005698d916606bdc6ffcbf961"
UPLOAD_ARTIFACT_SHA = "ea165f8d65b6e75b540449e92b4886f43607fa02"


def fail(message: str) -> None:
    print(f"HOSTED RC WORKFLOW FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(text: str, needle: str, message: str) -> None:
    if needle not in text:
        fail(message)


def forbid(text: str, needle: str, message: str) -> None:
    if needle in text:
        fail(message)


def main() -> None:
    if not WORKFLOW.is_file():
        fail("missing .github/workflows/build-apk.yml")
    text = WORKFLOW.read_text(encoding="utf-8")

    require(text, "- 'build/sos-rc-*'", "hosted push trigger must be frozen RC only")
    forbid(text, "candidate/sos-integrated-2026-09-12", "moving candidate must not trigger hosted P4")
    forbid(text, "pull_request:", "hosted P4 must not execute PR code")
    require(text, "SOS_VERIFY_REPRODUCIBLE: '1'", "hosted P4 must request same-run reproducibility")
    require(text, "SOS_REQUIRE_FROZEN_RC: '1'", "hosted P4 must require frozen RC mode")
    require(text, f"actions/checkout@{CHECKOUT_SHA}", "checkout action must be immutable")
    require(text, f"actions/setup-java@{SETUP_JAVA_SHA}", "setup-java action must be immutable")
    require(text, f"actions/upload-artifact@{UPLOAD_ARTIFACT_SHA}", "upload-artifact action must be immutable")
    require(text, "java-version: '17'", "hosted P4 must use JDK 17")
    require(text, "bash ci/assert_provider_checkout.sh", "hosted P4 must verify exact frozen checkout")
    require(text, "bash ci/android_candidate_build.sh", "hosted P4 must delegate to canonical build")
    require(text, "REPRODUCIBILITY_PASS=1", "hosted P4 must verify reproducibility evidence")
    require(text, "SOS_ANDROID_BUILD_PASS source_sha=$GITHUB_SHA", "hosted P4 must bind build log PASS to exact SHA")
    require(text, "ARTIFACT_VERIFICATION.json", "hosted P4 must preserve artifact verification evidence")
    require(text, "if-no-files-found: error", "hosted artifact upload must fail closed")

    print("HOSTED RC WORKFLOW PASS: frozen-RC-only, reproducible canonical build, immutable actions, exact-SHA evidence, fail-closed artifact upload")


if __name__ == "__main__":
    main()
