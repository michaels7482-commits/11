#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED_IMAGE = "ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7"
OLD_IMAGE = "saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754"

FILES = {
    "circleci": ROOT / ".circleci/config.yml",
    "buildkite": ROOT / ".buildkite/pipeline.yml",
    "gitlab": ROOT / ".gitlab-ci.yml",
    "codemagic": ROOT / "codemagic.yaml",
    "appcircle": ROOT / "ci/appcircle_candidate_build.sh",
    "semaphore": ROOT / ".semaphore/semaphore.yml",
    "buddy": ROOT / "buddy.yml",
}
ACTIVE_P4 = ("circleci", "buildkite", "codemagic", "appcircle", "semaphore")


def fail(msg: str) -> None:
    raise SystemExit("FAILOVER CONFIG FAIL: " + msg)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"{label}: missing {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"{label}: forbidden {needle}")


def main() -> None:
    for name, path in FILES.items():
        if not path.is_file():
            fail(f"missing provider config {name}: {path}")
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
    devbuild = (ROOT / ".devcontainer/sos_build.sh").read_text(encoding="utf-8")

    # Every external provider template must delegate to repository-owned contracts.
    for name, text in data.items():
        require(text, "ci/android_candidate_build.sh", f"{name} canonical build entrypoint")
        require(text, "ci/assert_provider_checkout.sh", f"{name} exact checkout assertion")

    # Canonical and zero-cost local/self-hosted paths must mean the same thing.
    require(candidate_build, "tools/preflight_all.py", "canonical static preflight")
    require(local_ci, "tools/preflight_all.py", "zero-cost static preflight")
    require(candidate_build, "tools/verify_android_candidate_artifacts.py", "canonical artifact verifier")
    require(local_ci, "tools/verify_android_candidate_artifacts.py", "zero-cost artifact verifier")
    require(local_ci, "ci/assert_provider_checkout.sh", "zero-cost exact checkout")
    require(local_ci, ":app:assembleDebug :app:bundleRelease", "zero-cost APK+AAB build pair")
    require(local_ci, ":app:lintDebug :app:lintRelease", "zero-cost lint pair")

    require(local_ci, "function Ensure-Gradle813", "Gradle auto-bootstrap helper")
    require(local_ci, "tools\\setup_gradle_8_13.ps1", "Gradle bootstrap delegation")
    require(gradle_bootstrap, "$Version = '8.13'", "Gradle exact version")
    require(gradle_bootstrap, "$ExpectedSha256 = '20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78'", "Gradle checksum")
    require(gradle_bootstrap, "Gradle archive SHA-256 mismatch", "Gradle checksum rejection")

    for invariant in (
        "EXPECTED_APP_ID", "EXPECTED_VERSION_CODE", "EXPECTED_VERSION_NAME",
        "EXPECTED_MIN_SDK", "EXPECTED_TARGET_SDK", "REQUIRED_PERMISSION",
        "FORBIDDEN_PERMISSIONS", "base/manifest/AndroidManifest.xml",
        "apkSignatureVerified", "playUploadReady",
    ):
        require(artifact_verifier, invariant, f"shared verifier invariant {invariant}")

    # The self-hosted workflow is a controller only: it must freshly resolve and
    # build the full-SHA RC through the canonical Windows P4 wrapper, then persist
    # immutable, retrievable PASS evidence. It may never build the moving candidate.
    # GitHub routes an array only to runners matching every label. The repository's
    # zero-cost Windows runner contract therefore uses the default platform labels
    # (self-hosted + Windows + X64) and does not require an unverified custom label
    # that can leave a valid runner queued forever. Trust remains bounded by the
    # owner-controlled trigger, no-PR policy, read-only token and exact-RC build.
    require(self_hosted, "candidate/sos-integrated-2026-09-12", "self-hosted controller trigger")
    require(self_hosted, "runs-on: [self-hosted, Windows, X64]", "self-hosted platform labels")
    forbid(self_hosted, "runs-on: [self-hosted]", "unscoped self-hosted runner selection")
    require(self_hosted, "permissions:\n  contents: read", "self-hosted read-only token")
    require(self_hosted, "persist-credentials: false", "self-hosted checkout credential isolation")
    require(self_hosted, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803", "immutable checkout action")
    require(self_hosted, "tools/local_p4_windows.ps1", "self-hosted frozen-RC P4 entrypoint")
    forbid(self_hosted, "tools/local_ci.ps1", "moving-candidate QA entrypoint in P4 workflow")
    require(self_hosted, "SOURCE_COMMIT.txt", "self-hosted source evidence")
    require(self_hosted, "result=PASS", "self-hosted PASS evidence")
    require(self_hosted, "REPRODUCIBILITY_PASS=1", "self-hosted reproducibility evidence")
    require(self_hosted, "ARTIFACT_VERIFICATION.json", "self-hosted artifact evidence")
    require(self_hosted, "build.log", "self-hosted non-empty build log")
    require(self_hosted, "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02", "immutable upload action")
    require(self_hosted, "if-no-files-found: error", "self-hosted missing-artifact rejection")
    require(self_hosted, "overwrite: false", "self-hosted immutable artifact")
    forbid(self_hosted, "pull_request:", "untrusted PR trigger")

    # Candidate workers never receive production signing inputs.
    for secret in ("RELEASE_STORE_FILE", "RELEASE_STORE_PASSWORD", "RELEASE_KEY_ALIAS", "RELEASE_KEY_PASSWORD"):
        require(checkout_assert, secret, f"candidate signing isolation {secret}")
    require(checkout_assert, "release signing input", "candidate signing isolation marker")
    require(checkout_assert, "exit 78", "candidate signing isolation exit")

    # Detached and dirty source must fail closed.
    require(checkout_assert, "detached checkout requires explicit expected SHA", "detached SHA binding")
    require(checkout_assert, "exit 80", "detached fail-closed exit")
    require(checkout_assert, "git status --porcelain=v1 --untracked-files=all", "clean-tree assertion")
    require(checkout_assert, "exit 79", "dirty-tree fail-closed exit")
    require(preflight, "tools/check_source_tree_clean.py", "preflight clean-tree gate")

    # P4 workers are RC-only even if a provider filter regresses or a manual build
    # tries to select the moving candidate branch.
    require(checkout_assert, 'REQUIRE_FROZEN_RC="${SOS_REQUIRE_FROZEN_RC:-0}"', "frozen-RC mode")
    require(checkout_assert, "frozen-RC worker refuses non-RC ref", "frozen-RC fail closed")
    require(checkout_assert, "moving candidate branch is not allowed for frozen-RC P4 workers", "candidate refusal")
    require(checkout_assert, "exit 82", "frozen-RC refusal exit")
    require(devbuild, "export SOS_REQUIRE_FROZEN_RC=1", "Codespaces frozen-RC requirement")
    for name in ACTIVE_P4:
        require(data[name], "SOS_REQUIRE_FROZEN_RC", f"{name} frozen-RC requirement")

    # Active cloud failovers preserve free minutes for immutable full-SHA RCs only.
    forbid(data["circleci"], "candidate/sos-integrated-2026-09-12", "CircleCI moving candidate trigger")
    require(data["circleci"], "build\\/sos-rc-", "CircleCI RC trigger")
    forbid(data["buildkite"], "candidate/sos-integrated-2026-09-12", "Buildkite moving candidate trigger")
    require(data["buildkite"], 'branches: "build/sos-rc-*"', "Buildkite RC-only branches")
    forbid(data["codemagic"], "candidate/sos-integrated-2026-09-12", "Codemagic moving candidate trigger")
    require(data["codemagic"], "pattern: 'build/sos-rc-*'", "Codemagic RC trigger")
    forbid(data["appcircle"], "candidate/sos-integrated-2026-09-12", "Appcircle moving candidate acceptance")
    require(data["appcircle"], "build/sos-rc-*", "Appcircle RC-only branch")
    require(data["semaphore"], "branch =~ '^build/sos-rc-.*-[0-9a-f]{40}$'", "Semaphore RC-only run condition")

    # Dormant/deferred templates may remain broader but are not active P4 failovers.
    require(data["gitlab"], "^build\\/sos-rc-", "GitLab RC template")
    require(data["buddy"], "build/sos-rc-*", "Buddy RC template")

    require(data["appcircle"], "AC_GIT_COMMIT", "Appcircle commit evidence")
    require(data["appcircle"], "AC_GIT_BRANCH", "Appcircle branch evidence")

    # Gradle signing config is all-or-none.
    require(gradle, "releaseSigningInputCount", "release signing input counter")
    require(gradle, "releaseSigningInputCount > 0 && releaseSigningInputCount < 4", "partial-signing rejection")
    require(gradle, "RELEASE_SIGNING_FAIL: partial release signing environment", "partial-signing marker")
    require(gradle, "releaseSigningReady = releaseSigningInputCount == 4", "all-or-none signing")

    # Digest-capable Linux container paths use one reviewed image whose public source
    # documents JDK17 + Android 36 + Build Tools 36.0.0. The old ambiguous image is banned.
    require(devcontainer, PINNED_IMAGE, "Codespaces proven toolchain image")
    forbid(devcontainer, OLD_IMAGE, "obsolete ambiguous Codespaces image")
    for name in ("circleci", "buildkite", "gitlab", "semaphore"):
        require(data[name], PINNED_IMAGE, f"{name} proven toolchain image")
        forbid(data[name], OLD_IMAGE, f"{name} obsolete ambiguous image")

    # Active providers produce reproducible P4 evidence in one run.
    require(data["circleci"], 'SOS_VERIFY_REPRODUCIBLE: "1"', "CircleCI reproducibility")
    require(data["buildkite"], "SOS_VERIFY_REPRODUCIBLE=1", "Buildkite reproducibility")
    require(data["codemagic"], 'SOS_VERIFY_REPRODUCIBLE: "1"', "Codemagic reproducibility")
    require(data["appcircle"], "SOS_VERIFY_REPRODUCIBLE=1", "Appcircle reproducibility")
    require(data["semaphore"], "SOS_VERIFY_REPRODUCIBLE=1", "Semaphore reproducibility")
    # Dormant GitLab template keeps reproducibility if it is ever re-evaluated.
    require(data["gitlab"], 'SOS_VERIFY_REPRODUCIBLE: "1"', "GitLab reproducibility template")

    # No provider may fork the Gradle implementation.
    for name, text in data.items():
        lowered = text.lower()
        for token in ("gradle assemble", "./gradlew assemble", "gradle bundle", "./gradlew bundle"):
            if token in lowered:
                fail(f"{name}: duplicated build logic detected: {token}")

    print("FAILOVER CONFIG PASS: active P4 providers are frozen-RC-only, canonical exact-source and reproducible; proven immutable Android36/BuildTools36/JDK17 image pinned; self-hosted routing uses verified default Windows/x64 labels with read-only/no-PR credential isolation; signing/detached/dirty boundaries fail closed")


if __name__ == "__main__":
    main()
