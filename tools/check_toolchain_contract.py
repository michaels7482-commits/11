#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED_IMAGE = "ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7"
OLD_IMAGE = "saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754"

FILES = {
    "root_gradle": ROOT / "build.gradle",
    "app_gradle": ROOT / "app/build.gradle",
    "build": ROOT / "ci/android_candidate_build.sh",
    "artifact_verifier": ROOT / "tools/verify_android_candidate_artifacts.py",
    "release": ROOT / "ci/android_signed_release.sh",
    "release_source": ROOT / "ci/assert_release_source.sh",
    "bootstrap": ROOT / "ci/bootstrap_android_sdk.sh",
    "release_workflow": ROOT / ".github/workflows/release-product.yml",
    "devcontainer": ROOT / ".devcontainer/devcontainer.json",
    "codespaces": ROOT / ".devcontainer/sos_build.sh",
    "codespaces_resume": ROOT / "ci/codespaces_resume_exact_rc.sh",
    "codespaces_bootstrap": ROOT / "ci/codespaces_exact_rc_bootstrap.sh",
    "publish": ROOT / "ci/publish_codespaces_artifacts.sh",
}


def fail(message: str) -> None:
    raise SystemExit("TOOLCHAIN FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"forbidden {label}: {needle}")


def main() -> None:
    for name, path in FILES.items():
        if not path.is_file():
            fail(f"missing file {name}: {path}")
    t = {name: path.read_text(encoding="utf-8") for name, path in FILES.items()}

    # Product compile contract.
    require(t["root_gradle"], "id 'com.android.application' version '8.11.1' apply false", "AGP 8.11.1")
    require(t["app_gradle"], "compileSdk 36", "compileSdk 36")
    require(t["app_gradle"], "targetSdk 36", "targetSdk 36")
    require(t["app_gradle"], "buildToolsVersion '36.0.0'", "Build Tools 36.0.0")
    require(t["app_gradle"], "sourceCompatibility JavaVersion.VERSION_17", "Java source 17")
    require(t["app_gradle"], "targetCompatibility JavaVersion.VERSION_17", "Java target 17")

    # Candidate and signed-release entrypoints use the same pinned Gradle/toolchain identity.
    for key, label in (("build", "candidate"), ("release", "release")):
        script = t[key]
        require(script, 'GRADLE_VERSION="8.13"', f"{label} Gradle 8.13")
        require(script, 'GRADLE_SHA256="20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78"', f"{label} Gradle checksum")
        require(script, 'EXPECTED_TARGET_SDK="36"', f"{label} target SDK evidence")
        require(script, 'EXPECTED_MIN_SDK="26"', f"{label} min SDK evidence")
        require(script, 'BUILD_TOOLS_VERSION="36.0.0"', f"{label} exact Build Tools version")
        require(script, 'build-tools/$BUILD_TOOLS_VERSION/$name', f"{label} exact Build Tools executable resolver")
        forbid(script, 'find "$ANDROID_HOME/build-tools"', f"{label} floating Build Tools lookup")

    # Provider-neutral hashing and Linux-only bootstrap.
    require(t["build"], "sha256_digest()", "portable SHA-256 helper")
    require(t["build"], "hashlib.sha256()", "Python SHA-256 engine")
    require(t["build"], 'if [ "$HOST_OS" != "Linux" ]; then', "Linux-only Android bootstrap guard")
    forbid(t["build"], "command -v sha256sum", "GNU sha256sum prerequisite")

    # 16 KB is mandatory, not best-effort.
    require(t["build"], 'build-tools/$BUILD_TOOLS_VERSION/apksigner', "candidate apksigner presence")
    require(t["build"], 'build-tools/$BUILD_TOOLS_VERSION/zipalign', "candidate zipalign presence")
    require(t["build"], 'zipalign is required for mandatory 16 KB APK alignment evidence', "candidate 16KB fail-closed marker")
    require(t["build"], '"$ZIPALIGN" -c -P 16 -v 4 "$APK_SRC"', "candidate 16KB execution")
    require(t["build"], "zipalign_16kb_verified=1", "candidate 16KB PASS marker")
    forbid(t["build"], "ZIPALIGN_16KB=NOT_RUN_TOOL_MISSING", "skipped 16KB PASS path")

    # Shared verifier independently binds exact Android tools and unsigned AAB bytes.
    v = t["artifact_verifier"]
    require(v, 'BUILD_TOOLS_VERSION = "36.0.0"', "verifier exact Build Tools")
    require(v, "def exact_build_tool", "verifier exact tool resolver")
    require(v, 'root / "build-tools" / BUILD_TOOLS_VERSION', "verifier version-bound path")
    require(v, 'aapt2 = exact_build_tool(android_home, "aapt2")', "verifier aapt2")
    require(v, 'apksigner = exact_build_tool(android_home, "apksigner")', "verifier apksigner")
    require(v, 'zipalign = exact_build_tool(android_home, "zipalign")', "verifier zipalign")
    require(v, '"zipalign16k": "PASS"', "verifier 16KB PASS")
    require(v, '"buildToolsVersion": BUILD_TOOLS_VERSION', "verifier toolchain evidence")
    require(v, "AAB_SIGNATURE_ENTRY", "AAB signature-entry detector")
    require(v, "candidate AAB unexpectedly contains JAR signature entries", "signed candidate AAB rejection")
    require(v, '"aabSignatureState": "UNSIGNED_VERIFIED"', "verified unsigned AAB evidence")
    require(v, '"schemaVersion": 3', "artifact schema v3")
    forbid(v, "find_build_tool", "floating verifier resolver")
    forbid(v, "NOT_RUN_TOOL_MISSING", "verifier skipped zipalign path")
    forbid(v, "shutil.which", "verifier PATH fallback")

    # Bootstrap never silently accepts licenses. It is only a fail-closed fallback;
    # the reviewed container image is expected to already provide platform/build tools.
    b = t["bootstrap"]
    require(b, 'CMDLINE_REV="15859902"', "Android command-line tools revision")
    require(b, '"platforms;android-36"', "Android 36 bootstrap")
    require(b, '"build-tools;36.0.0"', "Build Tools 36 bootstrap")
    require(b, "SOS_ANDROID_SDK_LICENSES_ACCEPTED", "explicit SDK license gate")
    require(b, "( set +o pipefail; yes |", "isolated license pipeline")

    # Signed release remains a separate protected exact-source path.
    r = t["release"]
    require(r, 'rm -rf "$DIST"', "release stale evidence cleanup")
    require(r, 'EXPECTED_CERT_SHA256=', "keystore cert fingerprint")
    require(r, 'APK_CERT_SHA256=', "APK cert fingerprint")
    require(r, 'AAB_CERT_SHA256=', "AAB cert fingerprint")
    require(r, 'signing_cert_match=PASS', "signing certificate identity proof")
    require(r, 'jarsigner -verify -verbose -certs', "AAB JAR verification")
    require(r, 'grep -Fq "jar verified."', "AAB verified marker")
    require(r, 'zipalign is required for 16 KB release evidence', "release 16KB fail-closed marker")
    forbid(r, 'jarsigner -verify -strict', "strict verification rejecting expected self-signed cert")

    rs = t["release_source"]
    require(rs, 'SOS_EXPECTED_RELEASE_SHA', "release expected SHA")
    require(rs, 'SOS_EXPECTED_RELEASE_REF', "release expected ref")
    require(rs, 'build/sos-rc-*', "frozen RC-only release boundary")
    require(rs, 'git status --porcelain=v1 --untracked-files=all', "clean release source")

    rw = t["release_workflow"]
    require(rw, 'SOS_EXPECTED_RELEASE_SHA: ${{ env.SOS_FROZEN_SOURCE_SHA }}', "workflow release SHA handoff")
    require(rw, 'SOS_EXPECTED_RELEASE_REF: ${{ env.SOS_FROZEN_SOURCE_REF }}', "workflow release ref handoff")
    if rw.count('bash ../controller/ci/assert_release_source.sh') < 2:
        fail("release source assertion must run before key material and before signed build")
    require(rw, 'fetch-depth: 0', "release branch identity")
    require(rw, "environment: production-release", "protected release environment")
    require(rw, "permissions:\n  contents: read", "least-privilege release token")

    # Codespaces uses a public, immutable image and must enter through the
    # fail-closed machine-readable RC gate, never through a direct build hook.
    d = t["devcontainer"]
    require(d, f'"image": "{PINNED_IMAGE}"', "proven pinned Codespaces image")
    forbid(d, OLD_IMAGE, "obsolete ambiguous Codespaces image")
    require(d, '"postCreateCommand": "bash ci/codespaces_resume_exact_rc.sh"', "RC-gated Codespaces postCreate")
    require(d, '"postStartCommand": "bash ci/codespaces_resume_exact_rc.sh"', "RC-gated Codespaces postStart")
    forbid(d, '"postCreateCommand": "bash .devcontainer/sos_build.sh"', "direct ungated Codespaces build")

    # Resume controller fails closed unless machine state and both truth docs
    # agree on one full-SHA FROZEN_ACCEPTED RC, then delegates to exact bootstrap.
    resume = t["codespaces_resume"]
    require(resume, 'docs/SOS_RC_STATE.json', "Codespaces machine RC state")
    require(resume, "s.get('status') != 'FROZEN_ACCEPTED_P4_OPEN'", "FROZEN_ACCEPTED state gate")
    require(resume, "s.get('promotionAllowed') is not False", "promotionAllowed state gate")
    require(resume, "currentRc", "accepted RC identity")
    require(resume, "not re.fullmatch(r'[0-9a-f]{40}', sha)", "full-SHA accepted RC validation")
    require(resume, "not ref.endswith(sha)", "RC ref/SHA binding")
    require(resume, 'docs/EXECUTION_PRIORITY.md', "primary truth doc")
    require(resume, 'docs/SOS_RELEASE_TRUTH_HE.md', "secondary truth doc")
    require(resume, 'CODESPACES_RESUME_FAIL: RC state and truth docs disagree', "state/SoT disagreement fail-closed")
    require(resume, 'exec bash "$ROOT/ci/codespaces_exact_rc_bootstrap.sh"', "exact-RC bootstrap delegation")
    forbid(resume, 'bash ci/android_candidate_build.sh', "direct build from resume controller")

    # Exact bootstrap independently re-validates the frozen RC, fetches it by
    # full SHA, builds from a detached worktree, and publishes only PASS evidence.
    cb = t["codespaces_bootstrap"]
    require(cb, 'check_sos_rc_state.py" --require-frozen', "bootstrap frozen-state assertion")
    require(cb, 'git fetch --no-tags origin "$RC_REF"', "exact RC fetch")
    require(cb, '[ "$FETCHED_SHA" = "$RC_SHA" ]', "fetched SHA equality")
    require(cb, 'git ls-remote --heads origin "refs/heads/$RC_REF"', "remote RC identity")
    require(cb, '[ "$REMOTE_SHA" = "$RC_SHA" ]', "remote SHA equality")
    require(cb, 'git worktree add --detach "$WT" "$RC_SHA"', "detached exact-RC worktree")
    require(cb, 'export SOS_VERIFY_REPRODUCIBLE=1', "Codespaces reproducibility")
    require(cb, 'export SOS_REQUIRE_FROZEN_RC=1', "frozen RC requirement handoff")
    require(cb, 'export SOS_EXPECTED_SOURCE_REF="$RC_REF"', "expected source ref handoff")
    require(cb, 'export SOS_EXPECTED_SOURCE_SHA="$RC_SHA"', "expected source SHA handoff")
    require(cb, 'bash ci/android_candidate_build.sh', "canonical exact-RC build delegation")
    require(cb, "grep -Fxq 'result=PASS'", "canonical build PASS requirement")
    require(cb, "grep -Fxq 'REPRODUCIBILITY_PASS=1'", "reproducibility PASS requirement")
    require(cb, "'schemaVersion':3", "artifact schema v3 revalidation")
    require(cb, "'buildToolsVersion':'36.0.0'", "Build Tools 36 revalidation")
    require(cb, "'zipalign16k':'PASS'", "16KB revalidation")
    require(cb, "'aabSignatureState':'UNSIGNED_VERIFIED'", "unsigned AAB revalidation")
    require(cb, 'bash ci/publish_codespaces_artifacts.sh', "immutable evidence publication")

    # Legacy manual Codespaces wrapper remains safe if invoked explicitly: it
    # delegates build/publish and itself requires a frozen RC.
    c = t["codespaces"]
    require(c, 'SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-1}"', "Codespaces reproducibility default")
    require(c, 'export SOS_REQUIRE_FROZEN_RC=1', "manual Codespaces frozen RC requirement")
    require(c, "bash ci/android_candidate_build.sh", "canonical Codespaces build delegation")
    require(c, "python3 -m zipfile -c", "Codespaces evidence bundle")
    require(c, "bash ci/publish_codespaces_artifacts.sh", "Codespaces artifact publisher")
    require(c, 'ARTIFACT_BRANCH="artifacts/sos-codespaces-$SOURCE_SHA"', "per-SHA artifact branch")
    forbid(c, "git push", "Codespaces wrapper source mutation")
    forbid(c, "git commit", "Codespaces wrapper artifact commit")
    forbid(c, "gradle :app:", "duplicated Gradle build logic")

    # Artifact publisher is exact-SHA, reproducible, complete and immutable.
    p = t["publish"]
    require(p, 'ARTIFACT_BRANCH="artifacts/sos-codespaces-$SOURCE_SHA"', "immutable per-SHA artifact branch")
    require(p, 'grep -Fxq "result=PASS"', "publish only build PASS")
    require(p, 'grep -Fxq "reproducibility_requested=1"', "publish reproducibility requested")
    require(p, 'grep -Fxq "REPRODUCIBILITY_PASS=1"', "publish reproducibility PASS")
    require(p, 'APK="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"', "canonical final APK")
    require(p, 'AAB="$DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"', "canonical final AAB")
    require(p, '"schemaVersion": 3', "publisher schema v3 revalidation")
    require(p, '"buildToolsVersion": "36.0.0"', "publisher toolchain revalidation")
    require(p, '"zipalign16k": "PASS"', "publisher 16KB revalidation")
    require(p, '"aabSignatureState": "UNSIGNED_VERIFIED"', "publisher unsigned AAB revalidation")
    require(p, 'hashlib.sha256()', "publisher portable SHA-256")
    require(p, 'git switch --orphan', "artifact-only branch")
    require(p, 'git push origin "HEAD:refs/heads/$ARTIFACT_BRANCH"', "artifact-only no-force push")
    require(p, 'immutable_per_sha=1', "immutable artifact manifest")
    require(p, 'canonical_outputs=1', "canonical outputs manifest")
    forbid(p, "git push --force", "artifact force-push")
    forbid(p, 'ARTIFACT_BRANCH="artifacts/sos-codespaces"', "shared mutable artifact branch")
    forbid(p, 'find "$DIST"', "first-match artifact selection")
    forbid(p, "sha256sum ", "host sha256sum dependency")
    forbid(p, "candidate/sos-integrated-2026-09-12", "canonical source branch mutation")

    print("TOOLCHAIN PASS: Android36/BT36/JDK17 + Gradle8.13 + mandatory16KB + unsigned-verified AAB + machine-RC-gated exact-SHA Codespaces + immutable evidence + protected signed release locked")


if __name__ == "__main__":
    main()
