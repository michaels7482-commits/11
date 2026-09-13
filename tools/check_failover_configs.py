#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FILES = {
    "circleci": ROOT / ".circleci/config.yml",
    "buildkite": ROOT / ".buildkite/pipeline.yml",
    "gitlab": ROOT / ".gitlab-ci.yml",
    "codemagic": ROOT / "codemagic.yaml",
    "appcircle": ROOT / "ci/appcircle_candidate_build.sh",
    "semaphore": ROOT / ".semaphore/semaphore.yml",
    "buddy": ROOT / "buddy.yml",
}


def fail(msg: str) -> None:
    raise SystemExit("FAILOVER CONFIG FAIL: " + msg)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"{label}: missing {needle}")


def main() -> None:
    data = {name: path.read_text(encoding="utf-8") for name, path in FILES.items()}
    checkout_assert = (ROOT / "ci/assert_provider_checkout.sh").read_text(encoding="utf-8")
    candidate_build = (ROOT / "ci/android_candidate_build.sh").read_text(encoding="utf-8")
    local_ci = (ROOT / "tools/local_ci.ps1").read_text(encoding="utf-8")
    gradle_bootstrap = (ROOT / "tools/setup_gradle_8_13.ps1").read_text(encoding="utf-8")
    self_hosted = (ROOT / ".github/workflows/verify-self-hosted.yml").read_text(encoding="utf-8")
    artifact_verifier = (ROOT / "tools/verify_android_candidate_artifacts.py").read_text(encoding="utf-8")
    gradle = (ROOT / "app/build.gradle").read_text(encoding="utf-8")
    preflight = (ROOT / "tools/preflight_all.py").read_text(encoding="utf-8")
    devcontainer = (ROOT / ".devcontainer/devcontainer.json").read_text(encoding="utf-8")

    # Every external provider must delegate to the exact same repository-owned build contract.
    for name, text in data.items():
        require(text, "ci/android_candidate_build.sh", f"{name} canonical build entrypoint")
        require(text, "ci/assert_provider_checkout.sh", f"{name} exact checkout assertion")

    # Canonical hosted/failover and zero-cost Windows local/self-hosted routes must share
    # the same static preflight and the same post-build APK/AAB verifier. A local PASS is
    # not allowed to mean less than a provider PASS.
    require(candidate_build, "tools/preflight_all.py", "canonical static preflight")
    require(local_ci, "tools/preflight_all.py", "zero-cost static preflight")
    require(candidate_build, "tools/verify_android_candidate_artifacts.py", "canonical shared artifact verifier")
    require(local_ci, "tools/verify_android_candidate_artifacts.py", "zero-cost shared artifact verifier")
    require(local_ci, "ci/assert_provider_checkout.sh", "zero-cost exact checkout assertion")
    require(local_ci, ":app:assembleDebug :app:bundleRelease", "zero-cost APK+AAB build pair")
    require(local_ci, ":app:lintDebug :app:lintRelease", "zero-cost debug+release lint")

    # Gradle is not a manual prerequisite on the zero-cost Windows runner. If 8.13 is
    # absent/wrong, local CI must invoke the repository-owned checksum-verified bootstrap.
    require(local_ci, "function Ensure-Gradle813", "zero-cost Gradle auto-bootstrap helper")
    require(local_ci, "tools\\setup_gradle_8_13.ps1", "zero-cost verified Gradle bootstrap delegation")
    require(local_ci, "Ensure-Gradle813", "zero-cost Gradle bootstrap invocation")
    require(gradle_bootstrap, "$Version = '8.13'", "Gradle bootstrap exact version")
    require(gradle_bootstrap, "$ExpectedSha256 = '20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78'", "Gradle bootstrap official checksum")
    require(gradle_bootstrap, "Gradle archive SHA-256 mismatch", "Gradle bootstrap fail-closed checksum rejection")

    for invariant in (
        "EXPECTED_APP_ID",
        "EXPECTED_VERSION_CODE",
        "EXPECTED_VERSION_NAME",
        "EXPECTED_MIN_SDK",
        "EXPECTED_TARGET_SDK",
        "REQUIRED_PERMISSION",
        "FORBIDDEN_PERMISSIONS",
        "base/manifest/AndroidManifest.xml",
        "apkSignatureVerified",
        "playUploadReady",
    ):
        require(artifact_verifier, invariant, f"shared artifact verifier invariant {invariant}")

    # Quota recovery must be autonomous: trusted candidate pushes queue on the private
    # Windows runner, not on GitHub-hosted infrastructure, and use build mode so an
    # emulator is not required just to produce verified APK/AAB evidence.
    require(self_hosted, "candidate/sos-integrated-2026-09-12", "self-hosted candidate push trigger")
    require(self_hosted, "runs-on: [self-hosted, Windows, X64, sos-ci]", "trusted self-hosted runner labels")
    require(self_hosted, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803", "self-hosted immutable checkout action")
    if "actions/checkout@v6" in self_hosted:
        fail("self-hosted workflow must pin checkout to a reviewed full commit SHA")
    require(self_hosted, "github.ref_name", "candidate mode resolution")
    require(self_hosted, "$mode = 'build'", "candidate fast build mode")
    require(self_hosted, "tools/local_ci.ps1", "self-hosted canonical local CI entrypoint")
    require(self_hosted, "app-debug.apk", "self-hosted APK evidence preservation")
    require(self_hosted, "app-release.aab", "self-hosted AAB evidence preservation")
    if "pull_request:" in self_hosted:
        fail("self-hosted workflow must never execute untrusted pull_request code automatically")

    # Candidate workers are never allowed to see production signing material.
    for secret in (
        "RELEASE_STORE_FILE",
        "RELEASE_STORE_PASSWORD",
        "RELEASE_KEY_ALIAS",
        "RELEASE_KEY_PASSWORD",
    ):
        require(checkout_assert, secret, f"candidate signing isolation for {secret}")
    require(checkout_assert, "release signing input", "candidate signing isolation failure marker")
    require(checkout_assert, "exit 78", "candidate signing isolation fail-closed exit")

    # Detached builds have no branch identity. They must be cryptographically bound
    # to an exact expected SHA supplied by a provider or explicit caller.
    require(checkout_assert, "detached checkout requires explicit expected SHA", "detached SHA binding")
    require(checkout_assert, "exit 80", "detached checkout fail-closed exit")

    # Exact-SHA evidence must also reject dirty/untracked source trees. This is
    # enforced immediately on candidate providers and again in canonical preflight
    # so protected signed releases receive the same provenance guarantee.
    require(checkout_assert, "git status --porcelain=v1 --untracked-files=all", "candidate clean-tree assertion")
    require(checkout_assert, "exit 79", "candidate clean-tree fail-closed exit")
    require(preflight, "tools/check_source_tree_clean.py", "canonical preflight clean-tree gate")

    # Gradle itself must also reject partial signing configuration so a misconfigured
    # protected release cannot silently produce an unsigned/incorrect release artifact.
    require(gradle, "releaseSigningInputCount", "partial-signing input counter")
    require(gradle, "releaseSigningInputCount > 0 && releaseSigningInputCount < 4", "partial-signing rejection condition")
    require(gradle, "RELEASE_SIGNING_FAIL: partial release signing environment", "partial-signing failure marker")
    require(gradle, "releaseSigningReady = releaseSigningInputCount == 4", "all-or-none release signing contract")

    # Providers with branch filters must accept both the moving candidate and frozen RC snapshots.
    require(data["circleci"], "candidate/sos-integrated-2026-09-12", "CircleCI candidate branch")
    require(data["circleci"], "build\\/sos-rc-", "CircleCI frozen RC regex")

    require(data["buildkite"], "candidate/sos-integrated-2026-09-12", "Buildkite candidate branch")
    require(data["buildkite"], "build/sos-rc-*", "Buildkite frozen RC pattern")

    require(data["gitlab"], 'CI_COMMIT_BRANCH == "candidate/sos-integrated-2026-09-12"', "GitLab candidate rule")
    require(data["gitlab"], "^build\\/sos-rc-", "GitLab frozen RC regex")

    require(data["codemagic"], "candidate/sos-integrated-2026-09-12", "Codemagic candidate branch")
    require(data["codemagic"], "build/sos-rc-*", "Codemagic frozen RC pattern")

    require(data["buddy"], "candidate/sos-integrated-2026-09-12", "Buddy candidate branch")
    require(data["buddy"], "build/sos-rc-*", "Buddy frozen RC pattern")
    require(data["buddy"], "36-jdk17.0.19_10", "Buddy Android 36/JDK17 image tag")

    # Appcircle uses a repository-owned wrapper because its workflow is configured in the provider UI.
    require(data["appcircle"], "AC_GIT_COMMIT", "Appcircle commit evidence")
    require(data["appcircle"], "AC_GIT_BRANCH", "Appcircle branch evidence")

    # Supply-chain hardening: every digest-capable containerized path, including
    # Codespaces (the first failover target), must use the same reviewed immutable image.
    digest = "saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754"
    require(devcontainer, digest, "codespaces pinned Android SDK image")
    for name in ("circleci", "buildkite", "gitlab", "semaphore"):
        require(data[name], digest, f"{name} pinned Android SDK image")

    # No provider may introduce a second Gradle/build implementation.
    forbidden = ("gradle assemble", "./gradlew assemble", "gradle bundle", "./gradlew bundle")
    for name, text in data.items():
        lowered = text.lower()
        for token in forbidden:
            if token in lowered:
                fail(f"{name}: duplicated build logic detected: {token}")

    print("FAILOVER CONFIG PASS: external providers share canonical build; Codespaces + digest-capable container paths pin the reviewed immutable Android image; self-hosted checkout action is pinned by full SHA; candidate auto-queues on trusted zero-cost self-hosted runner; verified Gradle 8.13 self-bootstraps; local/self-hosted shares exact-source preflight + APK/AAB verifier; detached/dirty/signing boundaries fail closed")


if __name__ == "__main__":
    main()
