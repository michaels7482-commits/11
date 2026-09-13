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
        "SHA256SUMS.txt",
    )
    for name in required_evidence:
        require(name in publish, f"artifact branch does not preserve {name}")

    require('"schemaVersion": 3' in publish, "publisher does not require verification schemaVersion 3")
    require('"buildToolsVersion": "36.0.0"' in publish, "publisher does not require Build Tools 36.0.0")
    require('"zipalign16k": "PASS"' in publish, "publisher does not require mandatory 16KB zipalign PASS")
    require('"aabSignatureState": "UNSIGNED_VERIFIED"' in publish,
            "publisher does not require byte-level verified unsigned AAB state")
    require('"playUploadReady": False' in publish, "publisher does not lock candidate AAB as not Play-ready")
    require('hashlib.sha256()' in publish, "published artifact hashing must use Python hashlib")
    require('sha256sum ' not in publish, "publisher must not depend on host sha256sum")
    require('git push --force origin "HEAD:refs/heads/$ARTIFACT_BRANCH"' in publish,
            "publisher push must remain isolated to the artifact branch")
    require('ARTIFACT_BRANCH="artifacts/sos-codespaces"' in publish,
            "unexpected Codespaces artifact branch")
    require('bash ci/android_candidate_build.sh' in dev,
            "Codespaces worker must call the canonical Android build entrypoint")
    require('bash ci/publish_codespaces_artifacts.sh' in dev,
            "Codespaces worker must publish only after canonical build")

    print("CODESPACES ARTIFACT CONTRACT PASS: full evidence preserved; schema/build-tools/16KB/unsigned state revalidated; hashlib; isolated artifact branch")


if __name__ == "__main__":
    main()
