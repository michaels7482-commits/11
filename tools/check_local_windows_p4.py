#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tools/local_p4_windows.ps1"
LAUNCHER = ROOT / "SOS_BUILD_LOCAL_WINDOWS.cmd"


def fail(message: str) -> None:
    raise SystemExit("LOCAL WINDOWS P4 FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"forbidden {label}: {needle}")


def main() -> None:
    for path in (RUNNER, LAUNCHER):
        if not path.is_file():
            fail(f"missing file: {path}")

    r = RUNNER.read_text(encoding="utf-8")
    l = LAUNCHER.read_text(encoding="utf-8")

    # Source-of-truth and immutable checkout: local work must never move the
    # user's currently open project or build a moving candidate branch.
    require(r, "docs\\EXECUTION_PRIORITY.md", "live execution truth read")
    require(r, "docs\\SOS_RELEASE_TRUTH_HE.md", "live release truth read")
    require(r, "Invoke-Git @('worktree'", "isolated worktree use")
    require(r, "worktree','add','--detach'", "detached exact-SHA worktree")
    require(r, "git ls-remote --heads origin", "remote RC verification")
    require(r, "build/sos-rc-[0-9-]+-([0-9a-f]{40})", "full-SHA RC extraction")

    # Candidate/failover signing remains isolated and the same canonical
    # provider assertion/build entrypoint are used locally.
    for name in (
        "RELEASE_STORE_FILE",
        "RELEASE_STORE_PASSWORD",
        "RELEASE_KEY_ALIAS",
        "RELEASE_KEY_PASSWORD",
    ):
        require(r, name, f"signing isolation check {name}")
    require(r, "$env:SOS_VERIFY_REPRODUCIBLE = '1'", "reproducibility enable")
    require(r, "$env:SOS_REQUIRE_FROZEN_RC = '1'", "frozen-RC mode")
    require(r, "$env:SOS_EXPECTED_SOURCE_SHA = $ExpectedSha", "exact SHA handoff")
    require(r, "$env:SOS_EXPECTED_SOURCE_REF = $ExpectedRef", "exact ref handoff")
    require(r, "ci/android_candidate_build.sh", "canonical build delegation")
    forbid(r, ":app:assembleDebug", "duplicated Gradle build logic")
    forbid(r, ":app:bundleRelease", "duplicated Gradle build logic")

    # Reuse already-installed Android Studio SDK without silently accepting
    # licenses or mutating the real SDK. A temporary SDK shim is removed.
    require(r, "LOCALAPPDATA 'Android\\Sdk'", "Android Studio SDK discovery")
    require(r, "platforms\\android-36\\android.jar", "Android 36 requirement")
    require(r, "build-tools\\36.0.0\\aapt2.exe", "Build Tools 36 aapt2")
    require(r, "build-tools\\36.0.0\\apksigner.bat", "Build Tools 36 apksigner")
    require(r, "build-tools\\36.0.0\\zipalign.exe", "Build Tools 36 zipalign")
    require(r, "No license is accepted automatically", "license fail-closed marker")
    forbid(r, "--licenses", "silent SDK license acceptance")
    require(r, "sos-p4-shim-", "ephemeral Windows shim")
    require(r, "Copy-Item -Recurse -Force (Join-Path $Sdk 'build-tools\\36.0.0\\*')", "copy-on-write build-tools shim")
    require(r, "Remove-Item -Recurse -Force $shimRoot", "shim cleanup")

    # JDK/toolchain and final evidence must be explicit and truth-bound.
    require(r, "Resolve-Java17Home", "Java 17 resolver")
    require(r, "Get-JavaMajor", "Java version verification")
    require(r, "setup_gradle_8_13.ps1", "verified Gradle 8.13 bootstrap")
    require(r, "result=PASS", "status PASS read-back")
    require(r, "REPRODUCIBILITY_PASS=1", "reproducibility read-back")
    require(r, "schemaVersion -ne 3", "artifact schema v3 verification")
    require(r, "zipalign16k -ne 'PASS'", "16KB read-back")
    require(r, "aabSignatureState -ne 'UNSIGNED_VERIFIED'", "unsigned AAB read-back")
    require(r, "Copy-EvidenceIfPresent", "failure/success evidence preservation")
    require(r, "LO_MEHAKIM_SOS_OUTPUT", "stable local output")

    # One-click launcher must delegate only to the guarded PowerShell runner.
    require(l, "tools\\local_p4_windows.ps1", "one-click runner delegation")
    forbid(l.lower(), "gradle ", "launcher direct Gradle")
    forbid(l.lower(), "git checkout", "launcher branch mutation")

    print("LOCAL WINDOWS P4 PASS: Android Studio SDK reuse is exact-RC, reproducible, signing-isolated, canonical-entrypoint delegated and one-click guarded")


if __name__ == "__main__":
    main()
