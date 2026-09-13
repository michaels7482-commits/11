#!/usr/bin/env python3
import sys
from pathlib import Path

PUBLISH = Path("ci/publish_codespaces_artifacts.sh")
DEV_BUILD = Path(".devcontainer/sos_build.sh")


def fail(message: str) -> None:
    print(f"CODESPACES ARTIFACT CONTRACT FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    require(PUBLISH.is_file(), f"missing {PUBLISH}")
    require(DEV_BUILD.is_file(), f"missing {DEV_BUILD}")
    publish = PUBLISH.read_text(encoding="utf-8")
    dev = DEV_BUILD.read_text(encoding="utf-8")

    required_evidence = (
        "ARTIFACT_VERIFICATION.json",
        "APK_BADGING.txt",
        "APK_SIGNATURE.txt",
        "ARTIFACT_METADATA.txt",
        "NATIVE_LIBS_16KB_GATE.txt",
        "ZIPALIGN_16KB.txt",
        "REPRODUCIBILITY.txt",
        "SOURCE_COMMIT.txt",
        "BUILD_STATUS.txt",
        "BUILD_LOG.txt",
        "SHA256SUMS.txt",
    )
    for name in required_evidence:
        require(name in publish, f"artifact branch does not preserve {name}")

    require('BUILD_LOG="$DIST/build.log"' in publish,
            "publisher must bind BUILD_LOG.txt to the canonical build.log source")
    require('cp "$BUILD_LOG" BUILD_LOG.txt' in publish,
            "publisher must copy the required build log unconditionally")
    require('cp "$DIST/build.log" BUILD_LOG.txt 2>/dev/null || true' not in publish,
            "build log must not be optional or silently omitted")
    require('build_log=BUILD_LOG.txt' in publish,
            "artifact manifest must identify the required build log")

    require('"schemaVersion": 3' in publish, "publisher does not require verification schemaVersion 3")
    require('"buildToolsVersion": "36.0.0"' in publish, "publisher does not require Build Tools 36.0.0")
    require('"zipalign16k": "PASS"' in publish, "publisher does not require mandatory 16KB zipalign PASS")
    require('"aabSignatureState": "UNSIGNED_VERIFIED"' in publish,
            "publisher does not require byte-level verified unsigned AAB state")
    require('"playUploadReady": False' in publish, "publisher does not lock candidate AAB as not Play-ready")
    require('hashlib.sha256()' in publish, "published artifact hashing must use Python hashlib")
    require('sha256sum ' not in publish, "publisher must not depend on host sha256sum")

    require('APK="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"' in publish,
            "publisher must bind to the canonical final APK filename")
    require('AAB="$DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"' in publish,
            "publisher must bind to the canonical final AAB filename")
    require('find "$DIST"' not in publish,
            "publisher must not select arbitrary first-match APK/AAB files")
    require('canonical_outputs=1' in publish,
            "artifact manifest must declare canonical final output selection")

    require('ARTIFACT_BRANCH="artifacts/sos-codespaces-$SOURCE_SHA"' in publish,
            "artifact branch must be immutable and named from the full source SHA")
    require('git push origin "HEAD:refs/heads/$ARTIFACT_BRANCH"' in publish,
            "publisher must push only to the exact per-SHA artifact branch")
    require('git push --force' not in publish and 'git push -f' not in publish,
            "artifact publication must never force-push; stale workers must not overwrite evidence")
    require('immutable_per_sha=1' in publish,
            "artifact manifest must declare immutable per-SHA publication")

    # Repeat builds for the same exact SHA must be safe. If the immutable branch
    # already exists, accept it only after proving the complete mandatory evidence
    # set is present and nonempty, then re-validating the critical evidence content
    # and the remote APK/AAB bytes against the current local outputs.
    require('git ls-remote --exit-code --heads origin "refs/heads/$ARTIFACT_BRANCH"' in publish,
            "publisher must detect an already-published immutable SHA branch")
    require('git fetch --no-tags origin "refs/heads/$ARTIFACT_BRANCH:$REMOTE_TRACKING_REF"' in publish,
            "publisher must fetch existing immutable evidence for verification")
    require('REMOTE_REQUIRED_FILES=(' in publish,
            "idempotent path must enumerate mandatory remote evidence")
    remote_start = publish.find('REMOTE_REQUIRED_FILES=(')
    remote_end = publish.find('  REMOTE_SOURCE=', remote_start)
    require(remote_start >= 0 and remote_end > remote_start,
            "could not isolate idempotent remote-evidence validation block")
    remote_block = publish[remote_start:remote_end]
    remote_required = required_evidence + (
        "ARTIFACT_MANIFEST.txt",
        "SOS_CURRENT_TEST.apk",
        "SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab",
    )
    for name in remote_required:
        require(f'"{name}"' in remote_block,
                f"idempotent path does not require nonempty remote {name}")
    require('git cat-file -s "$REMOTE_TRACKING_REF:$remote_required"' in remote_block,
            "idempotent path must verify remote evidence size from the fetched immutable branch")
    require('ARTIFACT_PUBLISH_COLLISION_FAIL: existing immutable branch is missing required nonempty evidence' in remote_block,
            "incomplete existing artifact branch must fail closed")

    require('REMOTE_APK_SHA=' in publish and 'REMOTE_AAB_SHA=' in publish,
            "publisher must hash the already-published APK/AAB bytes")
    require('[ "$REMOTE_APK_SHA" = "$LOCAL_APK_SHA" ]' in publish,
            "existing remote APK must equal the current reproducible APK bytes")
    require('[ "$REMOTE_AAB_SHA" = "$LOCAL_AAB_SHA" ]' in publish,
            "existing remote AAB must equal the current reproducible AAB bytes")
    require('grep -Fxq "source_sha=$SOURCE_SHA" <<<"$REMOTE_STATUS"' in publish,
            "existing build status must bind itself to the exact source SHA")
    require('grep -Fxq "build_log=BUILD_LOG.txt" <<<"$REMOTE_MANIFEST"' in publish,
            "existing artifact manifest must bind the mandatory build log")

    # Nonempty is not enough: the existing branch's critical evidence must be
    # internally consistent with the actual remote artifact bytes and source SHA.
    require('REMOTE_EVIDENCE_TMP="$(mktemp -d)"' in publish,
            "idempotent path must materialize critical remote evidence for re-validation")
    require('git show "$REMOTE_TRACKING_REF:ARTIFACT_VERIFICATION.json" > "$REMOTE_EVIDENCE_TMP/ARTIFACT_VERIFICATION.json"' in publish,
            "idempotent path must re-read remote verification JSON")
    require('git show "$REMOTE_TRACKING_REF:SHA256SUMS.txt" > "$REMOTE_EVIDENCE_TMP/SHA256SUMS.txt"' in publish,
            "idempotent path must re-read remote SHA256SUMS")
    require('git show "$REMOTE_TRACKING_REF:BUILD_LOG.txt" > "$REMOTE_EVIDENCE_TMP/BUILD_LOG.txt"' in publish,
            "idempotent path must re-read remote build log")
    require('verification JSON APK hash does not match remote APK bytes' in publish,
            "remote verification JSON must be bound to remote APK bytes")
    require('verification JSON AAB hash does not match remote AAB bytes' in publish,
            "remote verification JSON must be bound to remote AAB bytes")
    require('SHA256SUMS.txt does not bind remote APK' in publish,
            "remote SHA256SUMS must bind remote APK bytes")
    require('SHA256SUMS.txt does not bind remote AAB' in publish,
            "remote SHA256SUMS must bind remote AAB bytes")
    require('pass_line = f"SOS_ANDROID_BUILD_PASS source_sha={source_sha}"' in publish,
            "remote build log must contain the exact canonical PASS marker for the source SHA")
    require('REMOTE_EVIDENCE_CONTENT_PASS' in publish,
            "idempotent path must explicitly attest remote evidence content consistency")
    require('ARTIFACT_PUBLISH_COLLISION_FAIL: existing immutable branch contains inconsistent evidence' in publish,
            "inconsistent existing artifact evidence must fail closed")

    require('evidence_complete=1' in publish,
            "verified duplicate publication must explicitly attest complete evidence")
    require('evidence_consistent=1' in publish,
            "verified duplicate publication must explicitly attest internally consistent evidence")
    require('CODESPACES_ARTIFACT_ALREADY_EXISTS_VERIFIED' in publish,
            "verified duplicate publication must terminate successfully and explicitly")
    require('ARTIFACT_PUBLISH_COLLISION_FAIL' in publish,
            "mismatched existing immutable evidence must fail closed")
    require('idempotent_publication=1' in publish,
            "artifact manifest must declare idempotent publication semantics")

    require('SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-1}"' in dev,
            "Codespaces must request reproducibility in its one-click default path")
    require('reproducibility_requested=1' in publish,
            "publisher must reject non-reproducible Codespaces build status")
    require('REPRODUCIBILITY_PASS=1' in publish,
            "publisher must require explicit byte-for-byte reproducibility PASS")
    require('reproducibility=PASS' in publish,
            "published manifest/readme must declare reproducibility PASS")

    require('bash ci/android_candidate_build.sh' in dev,
            "Codespaces worker must call the canonical Android build entrypoint")
    require('bash ci/publish_codespaces_artifacts.sh' in dev,
            "Codespaces worker must publish only after canonical build")
    require('ARTIFACT_BRANCH="artifacts/sos-codespaces-$SOURCE_SHA"' in dev,
            "Codespaces worker must report the exact immutable per-SHA artifact branch")

    print("CODESPACES ARTIFACT CONTRACT PASS: one-click reproducible build; canonical final outputs; mandatory build log; complete nonempty and internally consistent evidence for new/existing immutable branches; full-SHA no-force publication; duplicate same-SHA runs are byte-verified idempotently")


if __name__ == "__main__":
    main()
