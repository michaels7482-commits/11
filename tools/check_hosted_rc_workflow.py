#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/build-apk.yml"

CHECKOUT_SHA = "d23441a48e516b6c34aea4fa41551a30e30af803"
SETUP_JAVA_SHA = "b6effb05e454b25005698d916606bdc6ffcbf961"
UPLOAD_ARTIFACT_SHA = "ea165f8d65b6e75b540449e92b4886f43607fa02"
DOWNLOAD_ARTIFACT_SHA = "634f93cb2916e3fdff6788551b99b062d0335ce0"
ATTEST_SHA = "1e69f48acb82d1966a394da916b4c1698aa569d6"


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

    # Repository privacy is a hard product constraint. GitHub attestation may be unavailable
    # on a private repository, so private P4 must continue with exact-SHA/hash/reproducibility
    # evidence instead of failing or forcing a visibility change.
    forbid(text, "Require public repository for attested P4", "private repository must not be hard-failed")
    forbid(text, "exit 86", "private repository must not be forced into an attestation failure")
    require(text, "if: ${{ !github.event.repository.private }}", "signed attestation must be public-only")
    require(text, "GITHUB_ATTESTATION=SKIPPED_PRIVATE_REPO", "private provenance mode marker required")
    require(text, "PROVENANCE_MODE=EXACT_SHA+SHA256+CROSS_WORKTREE+FRESH_RUNNER", "private provenance contract required")
    require(text, "REPO_PRIVATE: ${{ github.event.repository.private }}", "fresh verifier must branch on repository privacy")

    require(text, "id-token: write", "attestation OIDC permission must remain available for public mode")
    require(text, "attestations: write", "attestation write permission required for public mode")
    require(text, "artifact-metadata: write", "attest v4 artifact metadata permission required for public mode")

    require(text, f"actions/checkout@{CHECKOUT_SHA}", "checkout action must be immutable")
    require(text, f"actions/setup-java@{SETUP_JAVA_SHA}", "setup-java action must be immutable")
    require(text, f"actions/upload-artifact@{UPLOAD_ARTIFACT_SHA}", "upload-artifact action must be immutable")
    require(text, f"actions/download-artifact@{DOWNLOAD_ARTIFACT_SHA}", "download-artifact action must be immutable")
    require(text, f"actions/attest@{ATTEST_SHA}", "attestation action must be immutable")

    require(text, "java-version: '17'", "hosted P4 must use JDK 17")
    require(text, "persist-credentials: false", "checkout token must not persist in build worktree")
    require(text, "bash ci/assert_provider_checkout.sh", "hosted P4 must verify exact frozen checkout")
    require(text, "bash ci/android_candidate_build.sh", "hosted P4 must delegate to canonical build")
    require(text, "bash ci/gates/permission_surface_lock.sh", "merged APK permission gate required")
    require(text, "REPRODUCIBILITY_PASS=1", "hosted P4 must verify reproducibility evidence")
    require(text, "SOS_ANDROID_BUILD_PASS source_sha=$GITHUB_SHA", "hosted P4 must bind build PASS to exact SHA")
    require(text, "ARTIFACT_VERIFICATION.json", "hosted P4 must preserve artifact verification evidence")
    require(text, "permission_surface_lock.json", "hosted P4 must preserve merged-permission receipt")

    # Public-mode provenance attests only canonical P4 artifacts. Private mode keeps the same
    # artifact identity and verifies hashes/reproducibility on a fresh runner without rebuilding.
    require(text, "dist/ci/LO_MEHAKIM_SOS_TEST_*.apk", "APK provenance subject must be canonical P4 artifact")
    require(text, "dist/ci/LO_MEHAKIM_SOS_UNSIGNED_TEST_*.aab", "AAB provenance subject must be canonical P4 artifact")
    require(text, "ATTESTATION_RECEIPT.json", "public attestation receipt required")
    require(text, "ATTESTATION_SIGSTORE_BUNDLE.json", "public Sigstore bundle must be preserved")

    require(text, "independent_provenance_verify:", "fresh-runner independent provenance job required")
    independent = text.split("independent_provenance_verify:", 1)[1]
    require(independent, "needs: build", "independent verification must consume completed P4")
    require(independent, "sha256sum -c", "independent verification must re-check artifact hashes")
    require(independent, "gh attestation verify", "public mode must cryptographically verify attestation")
    require(independent, "GITHUB_ATTESTATION=SKIPPED_PRIVATE_REPO", "private mode must verify provenance marker")
    require(independent, "INDEPENDENT_PROVENANCE_PASS=1", "independent receipt PASS marker required")
    for forbidden in ("gradle ", "./gradlew", "assembleDebug", "assembleRelease", "bundleRelease", "connectedCheck"):
        forbid(independent, forbidden, f"independent verifier must not rebuild artifact ({forbidden.strip()})")

    require(text, "if-no-files-found: error", "artifact uploads must fail closed")

    print("HOSTED RC WORKFLOW PASS: frozen-RC-only canonical build, reproducibility, merged-permission gate, immutable actions, private-safe provenance, optional public signed attestation, and fresh-runner no-rebuild verification")


if __name__ == "__main__":
    main()
