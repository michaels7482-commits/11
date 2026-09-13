#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_GRADLE = ROOT / "build.gradle"
APP_GRADLE = ROOT / "app/build.gradle"
BUILD_SCRIPT = ROOT / "ci/android_candidate_build.sh"
ARTIFACT_VERIFIER = ROOT / "tools/verify_android_candidate_artifacts.py"
RELEASE_SCRIPT = ROOT / "ci/android_signed_release.sh"
RELEASE_SOURCE_ASSERT = ROOT / "ci/assert_release_source.sh"
BOOTSTRAP = ROOT / "ci/bootstrap_android_sdk.sh"
RELEASE_WORKFLOW = ROOT / ".github/workflows/release-product.yml"
DEVCONTAINER = ROOT / ".devcontainer/devcontainer.json"
CODESPACES_BUILD = ROOT / ".devcontainer/sos_build.sh"
CODESPACES_PUBLISH = ROOT / "ci/publish_codespaces_artifacts.sh"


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
    artifact_verifier = ARTIFACT_VERIFIER.read_text(encoding="utf-8")
    release = RELEASE_SCRIPT.read_text(encoding="utf-8")
    release_source_assert = RELEASE_SOURCE_ASSERT.read_text(encoding="utf-8")
    bootstrap = BOOTSTRAP.read_text(encoding="utf-8")
    release_workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    devcontainer = DEVCONTAINER.read_text(encoding="utf-8")
    codespaces = CODESPACES_BUILD.read_text(encoding="utf-8")
    publish = CODESPACES_PUBLISH.read_text(encoding="utf-8")

    # Canonical compatibility set verified against Android/Gradle primary docs.
    require(root_gradle, "id 'com.android.application' version '8.11.1' apply false", "AGP 8.11.1")
    require(app_gradle, "compileSdk 36", "compileSdk 36")
    require(app_gradle, "targetSdk 36", "targetSdk 36")
    require(app_gradle, "buildToolsVersion '36.0.0'", "Build Tools 36.0.0")
    require(app_gradle, "sourceCompatibility JavaVersion.VERSION_17", "Java source 17")
    require(app_gradle, "targetCompatibility JavaVersion.VERSION_17", "Java target 17")

    for script, label in ((build, "candidate"), (release, "release")):
        require(script, 'GRADLE_VERSION="8.13"', f"{label} Gradle 8.13")
        require(script, 'GRADLE_SHA256="20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78"', f"{label} official Gradle 8.13 binary checksum")
        require(script, 'EXPECTED_TARGET_SDK="36"', f"{label} target SDK evidence")
        require(script, 'EXPECTED_MIN_SDK="26"', f"{label} min SDK evidence")
        require(script, 'BUILD_TOOLS_VERSION="36.0.0"', f"{label} exact Build Tools 36.0.0 evidence")
        require(script, 'build-tools/$BUILD_TOOLS_VERSION/$name', f"{label} exact Build Tools executable selection")
        forbid(script, 'find "$ANDROID_HOME/build-tools"', f"{label} floating highest-installed Build Tools selection")

    # The candidate path is provider-neutral and must run on Linux and Codemagic's
    # free macOS M2 worker without relying on GNU coreutils being installed.
    require(build, "sha256_digest()", "portable candidate SHA-256 helper")
    require(build, 'python3 - "$1"', "Python hashlib SHA-256 engine")
    require(build, "hashlib.sha256()", "cryptographic SHA-256 implementation")
    require(build, 'if [ "$HOST_OS" != "Linux" ]; then', "macOS-safe Linux-only SDK bootstrap guard")
    forbid(build, "command -v sha256sum", "GNU sha256sum prerequisite in provider-neutral candidate build")
    forbid(build, "sha256sum \"$APK_OUT\"", "GNU-only candidate artifact hashing")
    forbid(build, "sha256sum \"$GRADLE_ZIP\"", "GNU-only candidate Gradle checksum")

    # 16 KB compatibility evidence is mandatory, not best-effort. A provider image
    # with a partial Build Tools install must bootstrap/fail before it can emit PASS.
    require(build, 'build-tools/$BUILD_TOOLS_VERSION/apksigner', "candidate complete Build Tools apksigner bootstrap check")
    require(build, 'build-tools/$BUILD_TOOLS_VERSION/zipalign', "candidate complete Build Tools zipalign bootstrap check")
    require(build, 'zipalign is required for mandatory 16 KB APK alignment evidence', "candidate 16 KB fail-closed check")
    require(build, '"$ZIPALIGN" -c -P 16 -v 4 "$APK_SRC"', "candidate 16 KB zipalign execution")
    require(build, "zipalign_16kb_verified=1", "candidate 16 KB PASS evidence marker")
    forbid(build, "ZIPALIGN_16KB=NOT_RUN_TOOL_MISSING", "candidate best-effort zipalign PASS path")

    # The shared artifact verifier is part of PASS evidence and must use the same
    # exact Build Tools revision as the build script. It may not float to a newer
    # installed tool or emit PASS when mandatory 16 KB verification was skipped.
    require(artifact_verifier, 'BUILD_TOOLS_VERSION = "36.0.0"', "artifact verifier exact Build Tools version")
    require(artifact_verifier, "def exact_build_tool", "artifact verifier exact tool resolver")
    require(artifact_verifier, 'root / "build-tools" / BUILD_TOOLS_VERSION', "artifact verifier version-bound tool path")
    require(artifact_verifier, 'aapt2 = exact_build_tool(android_home, "aapt2")', "artifact verifier exact aapt2")
    require(artifact_verifier, 'apksigner = exact_build_tool(android_home, "apksigner")', "artifact verifier exact apksigner")
    require(artifact_verifier, 'zipalign = exact_build_tool(android_home, "zipalign")', "artifact verifier mandatory exact zipalign")
    require(artifact_verifier, '"zipalign16k": "PASS"', "artifact verifier 16 KB PASS evidence")
    require(artifact_verifier, '"buildToolsVersion": BUILD_TOOLS_VERSION', "artifact verifier toolchain evidence")
    forbid(artifact_verifier, "find_build_tool", "artifact verifier floating tool resolver")
    forbid(artifact_verifier, "NOT_RUN_TOOL_MISSING", "artifact verifier skipped zipalign PASS path")
    forbid(artifact_verifier, "shutil.which", "artifact verifier PATH fallback")

    require(bootstrap, 'CMDLINE_REV="15859902"', "current Android command-line tools revision")
    require(bootstrap, '"platforms;android-36"', "Android 36 platform bootstrap")
    require(bootstrap, '"build-tools;36.0.0"', "Build Tools 36 bootstrap")
    require(bootstrap, 'SOS_ANDROID_SDK_LICENSES_ACCEPTED', "explicit SDK license-acceptance gate")

    # The bootstrap is sourced by the parent build. It must not replace the
    # parent's EXIT evidence trap or leave pipefail disabled.
    forbid(bootstrap, "trap '", "bootstrap EXIT trap")
    require(bootstrap, "( set +o pipefail; yes |", "license pipeline isolated in subshell")

    # Release artifacts are higher-trust than a candidate build. A failed run may
    # never leave stale signed files, and successful APK/AAB signatures must match
    # the configured release keystore certificate rather than merely be valid.
    require(release, 'rm -rf "$DIST"', "release stale-evidence cleanup")
    require(release, 'rm -rf "$ROOT/app/build/outputs/apk/release"', "release stale APK cleanup")
    require(release, 'if [ "$code" -ne 0 ]; then', "release failure cleanup")
    require(release, 'EXPECTED_CERT_SHA256=', "keystore certificate fingerprint")
    require(release, 'APK_CERT_SHA256=', "APK signer certificate fingerprint")
    require(release, 'AAB_CERT_SHA256=', "AAB signer certificate fingerprint")
    require(release, 'signing_cert_match=PASS', "APK/AAB/keystore certificate identity proof")
    require(release, 'jarsigner -verify -verbose -certs', "self-signed-safe AAB JAR verification")
    require(release, 'grep -Fq "jar verified."', "explicit AAB verified marker")
    forbid(release, 'jarsigner -verify -strict', "strict JAR verification that rejects expected self-signed Android certs")
    require(release, 'zipalign is required for 16 KB release evidence', "release 16 KB fail-closed check")

    # Signed production artifacts may only come from a frozen RC whose branch name
    # ends in the source SHA prefix. The workflow passes GitHub's exact ref+SHA into
    # the assertion both before key material is created and immediately before build.
    require(release_source_assert, 'SOS_EXPECTED_RELEASE_SHA', "release expected SHA binding")
    require(release_source_assert, 'SOS_EXPECTED_RELEASE_REF', "release expected ref binding")
    require(release_source_assert, 'build/sos-rc-*', "frozen RC-only release boundary")
    require(release_source_assert, 'RC_PREFIX=', "RC source-SHA prefix validation")
    require(release_source_assert, 'git status --porcelain=v1 --untracked-files=all', "clean release source tree")
    require(release_workflow, 'SOS_EXPECTED_RELEASE_SHA: ${{ github.sha }}', "workflow exact release SHA handoff")
    require(release_workflow, 'SOS_EXPECTED_RELEASE_REF: ${{ github.ref_name }}', "workflow exact release ref handoff")
    if release_workflow.count('bash ci/assert_release_source.sh') < 2:
        raise SystemExit("TOOLCHAIN FAIL: release source assertion must run before key material and again before signed build")
    require(release_workflow, 'fetch-depth: 0', "release checkout branch identity")

    # Release workflow third-party code is pinned to immutable commits instead of
    # floating major-version tags. Update these only through an explicit review.
    require(release_workflow, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803", "pinned actions/checkout v6")
    require(release_workflow, "actions/setup-java@b6effb05e454b25005698d916606bdc6ffcbf961", "pinned actions/setup-java v5")
    require(release_workflow, "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02", "pinned actions/upload-artifact v4")
    require(release_workflow, "environment: production-release", "protected release environment")
    require(release_workflow, "permissions:\n  contents: read", "least-privilege release token")

    # Codespaces is an optional build worker, not another source of truth. Its
    # container image is immutable and the wrapper may not mutate Git. A separate
    # tightly-scoped helper may publish only verified evidence to one artifact branch.
    require(devcontainer, '"image": "saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754"', "pinned Codespaces Android image")
    require(devcontainer, '"postCreateCommand": "bash .devcontainer/sos_build.sh"', "automatic one-click Codespaces build")
    require(codespaces, "bash ci/android_candidate_build.sh", "canonical Codespaces build delegation")
    require(codespaces, "python3 -m zipfile -c", "single Codespaces evidence bundle")
    require(codespaces, "bash ci/publish_codespaces_artifacts.sh", "isolated Codespaces artifact publisher")
    forbid(codespaces, "git push", "Codespaces wrapper source mutation")
    forbid(codespaces, "git commit", "Codespaces wrapper artifact commit")
    forbid(codespaces, "gradle :app:", "duplicated Gradle build logic in Codespaces wrapper")

    require(publish, 'ARTIFACT_BRANCH="artifacts/sos-codespaces"', "single permitted artifact branch")
    require(publish, 'grep -Fxq "result=PASS"', "publish only after build PASS")
    require(publish, '[ "$(tr -d', "exact source-SHA evidence comparison")
    require(publish, 'sha256sum -c', "Linux Codespaces artifact hash re-verification before publish")
    require(publish, 'git switch --orphan', "artifact-only branch content")
    require(publish, 'git push --force origin "HEAD:refs/heads/$ARTIFACT_BRANCH"', "artifact-only push target")
    forbid(publish, "candidate/sos-integrated-2026-09-12", "canonical source branch in artifact publisher")
    forbid(publish, "main", "default source branch in artifact publisher")

    print("TOOLCHAIN PASS: API 36 + exact Build Tools 36.0.0 build/evidence verification + mandatory 16 KB zipalign evidence + cross-platform candidate hashing + exact-SHA frozen-RC signed release + pinned Codespaces image + isolated artifact publishing locked")


if __name__ == "__main__":
    main()
