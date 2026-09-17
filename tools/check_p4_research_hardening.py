#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T1 = ROOT / "ci/gates/t1_canonical_state.sh"
PERM = ROOT / "ci/gates/permission_surface_lock.sh"
PUBLIC = ROOT / "ci/gates/public_visibility_preflight.sh"
WORKFLOW = ROOT / ".github/workflows/build-apk.yml"
CROSS_REPRO = ROOT / "ci/cross_worktree_reproducibility.sh"


def fail(message: str) -> None:
    raise SystemExit("P4 RESEARCH HARDENING FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"forbidden {label}: {needle}")


def main() -> None:
    for path in (T1, PERM, PUBLIC, WORKFLOW, CROSS_REPRO):
        if not path.is_file():
            fail(f"missing required hardening asset: {path.relative_to(ROOT)}")

    t1 = T1.read_text(encoding="utf-8")
    perm = PERM.read_text(encoding="utf-8")
    public = PUBLIC.read_text(encoding="utf-8")
    workflow = WORKFLOW.read_text(encoding="utf-8")
    cross = CROSS_REPRO.read_text(encoding="utf-8")

    require(t1, "EXPECTED_COMMIT=\"${1:?usage:", "mandatory expected commit input")
    require(t1, "EXPECTED_TREE=\"${2:?usage:", "mandatory expected tree input")
    require(t1, "git rev-parse 'HEAD^{tree}'", "actual Git tree verification")
    require(t1, "python3 tools/preflight_all.py", "canonical static preflight delegation")
    require(t1, "DIRTY_BEFORE=", "pre-preflight clean-tree check")
    require(t1, "DIRTY_AFTER=", "post-preflight clean-tree check")
    require(t1, "identity_after_preflight", "post-preflight identity check")
    require(t1, "dist/t1", "ignored evidence location")
    forbid(t1, "79fd8c085a7bdd1a5993afd16d7a0dab54731f83", "stale research commit default")
    forbid(t1, "139fc00582b71cd29418d64de6aa6e7e99f216e3", "stale research tree default")
    forbid(t1, "gradle-wrapper.properties", "non-canonical Gradle wrapper assumption")
    forbid(t1, "verification-metadata.xml", "non-canonical verification-metadata requirement")

    require(perm, "android.permission.SEND_SMS", "required emergency SMS permission")
    for permission in (
        "android.permission.READ_SMS",
        "android.permission.RECEIVE_SMS",
        "android.permission.RECEIVE_MMS",
        "android.permission.RECEIVE_WAP_PUSH",
        "android.permission.WRITE_SMS",
        "android.permission.READ_CALL_LOG",
        "android.permission.WRITE_CALL_LOG",
        "android.permission.PROCESS_OUTGOING_CALLS",
        "android.permission.USE_FULL_SCREEN_INTENT",
        "android.permission.SYSTEM_ALERT_WINDOW",
        "android.permission.SCHEDULE_EXACT_ALARM",
        "android.permission.ACCESS_BACKGROUND_LOCATION",
        "android.permission.READ_CONTACTS",
        "android.permission.INTERNET",
    ):
        require(perm, permission, f"locked permission {permission}")
    require(perm, "aapt2", "merged APK inspection")
    require(perm, "permission_surface_lock.json", "machine-readable permission receipt")
    forbid(perm, "READ_PHONE_STATE", "unapproved phone-state permission expansion")

    require(public, "git log --all --format='%ae%n%ce'", "history author metadata scan")
    require(public, "git rev-list --all", "full reachable history scan")
    require(public, "SOS_EXPLICIT_PUBLIC_VISIBILITY_APPROVAL", "explicit visibility approval token")
    require(public, "PRIVATE KEY", "private key marker scan")
    require(public, "public_visibility_preflight.json", "machine-readable public-privacy receipt")
    forbid(public, "git remote set-url", "visibility/publication mutation in privacy gate")

    # Reproducibility must cross an absolute-path/Git-worktree boundary, not only run
    # Gradle twice in the same checkout. The second build still delegates to the exact
    # canonical build entrypoint with recursion disabled.
    require(cross, "git worktree add --detach", "detached alternate worktree")
    require(cross, "SOS_VERIFY_REPRODUCIBLE=0", "recursive loop prevention")
    require(cross, "bash ci/android_candidate_build.sh", "canonical alternate build delegation")
    require(cross, "CROSS_WORKTREE_REPRODUCIBILITY_PASS=1", "cross-worktree receipt")
    require(cross, "alternate worktree path is not distinct", "absolute-path distinctness assertion")

    require(workflow, "bash ci/android_candidate_build.sh", "canonical P4 build delegation")
    require(workflow, "bash ci/cross_worktree_reproducibility.sh dist/ci", "cross-worktree reproducibility invocation")
    require(workflow, "CROSS_WORKTREE_REPRODUCIBILITY_PASS=1", "workflow cross-worktree evidence requirement")
    require(workflow, "bash ci/gates/permission_surface_lock.sh", "artifact permission gate invocation")

    # Signed GitHub attestation is an enhancement only when repository visibility supports it.
    # Private repository mode must remain usable and preserve provenance with exact SHA,
    # artifact hashes, cross-worktree reproducibility, and a fresh no-rebuild verifier.
    require(workflow, "actions/attest@", "public-mode signed provenance action")
    require(workflow, "if: ${{ !github.event.repository.private }}", "public-only attestation guard")
    require(workflow, "GITHUB_ATTESTATION=SKIPPED_PRIVATE_REPO", "private provenance marker")
    require(workflow, "PROVENANCE_MODE=EXACT_SHA+SHA256+CROSS_WORKTREE+FRESH_RUNNER", "private provenance contract")
    forbid(workflow, "Require public repository for attested P4", "private repository hard fail")
    forbid(workflow, "exit 86", "private repository attestation exit")

    require(workflow, "independent_provenance_verify:", "fresh-runner independent verification")
    independent = workflow.split("independent_provenance_verify:", 1)[1]
    require(independent, "sha256sum -c", "fresh runner hash re-verification")
    require(independent, "GITHUB_ATTESTATION=SKIPPED_PRIVATE_REPO", "fresh runner private-mode marker check")
    require(independent, "gh attestation verify", "fresh runner public-mode signed verification")
    require(independent, "INDEPENDENT_PROVENANCE_PASS=1", "fresh runner receipt")
    for forbidden in ("./gradlew", "assembleDebug", "assembleRelease", "bundleRelease", "connectedCheck"):
        forbid(independent, forbidden, f"independent verifier rebuild command {forbidden}")

    print("P4 RESEARCH HARDENING PASS: T1 identity, cross-worktree reproducibility, permission surface, privacy-preserving repository policy, private-safe provenance, optional public signed attestation, and no-rebuild independent verification are statically locked")


if __name__ == "__main__":
    main()
